# Đổi tên nguyên tử, fsync tệp, fsync thư mục và công bố tệp an toàn

Trong mô-đun **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học tìm hiểu cách các thành phần của hệ thống máy tính phối hợp để bảo đảm hiệu năng, đồng bộ và độ tin cậy. Trong chương **Hệ thống tệp**, bài này tập trung vào một tình huống phổ biến: chương trình tạo hoặc cập nhật một tệp mà tiến trình khác có thể đọc cùng lúc, chẳng hạn tệp cấu hình, chỉ mục, manifest hay checkpoint.

Nếu chương trình ghi đè trực tiếp lên tệp đang được sử dụng, một tiến trình đọc có thể nhìn thấy nội dung mới chỉ được ghi một phần. Nếu chương trình chỉ đổi tên tệp tạm mà không đồng bộ dữ liệu và thư mục, tên mới có thể đã xuất hiện trong lúc hệ thống đang chạy nhưng thay đổi chưa được lưu bền vững sau sự cố mất điện. Để công bố tệp an toàn, cần kết hợp ba cơ chế: **đổi tên nguyên tử (atomic rename)**, **đồng bộ tệp bằng fsync**, và **đồng bộ thư mục bằng fsync**.

Bài viết mô tả hành vi phổ biến trên hệ thống tệp POSIX, đặc biệt là Linux. Một số chi tiết về tính bền vững phụ thuộc hệ điều hành, hệ thống tệp, thiết bị lưu trữ và cấu hình triển khai.

## 1. Vấn đề khi cập nhật trực tiếp một tệp đang được sử dụng

Giả sử một dịch vụ đọc cấu hình từ tệp settings.json. Một tiến trình triển khai phiên bản mới cần thay nội dung cấu hình. Cách đơn giản là mở tệp cũ để ghi, xóa nội dung cũ rồi ghi nội dung mới.

Cách làm này tạo ra một khoảng thời gian mà tệp có thể rỗng hoặc chỉ chứa một phần dữ liệu. Nếu một tiến trình khác đọc đúng lúc đó, nó có thể nhận được dữ liệu không hoàn chỉnh, lỗi cú pháp hoặc trạng thái cấu hình không hợp lệ. Nếu tiến trình ghi bị dừng giữa chừng, tệp cũ đã bị phá hủy trong khi tệp mới chưa hoàn thành.

Một giải pháp tốt hơn là tạo nội dung hoàn chỉnh ở một tệp tạm, sau đó thay thế tên đích bằng một thao tác đổi tên. Người đọc mở tệp trước thời điểm đổi tên có thể tiếp tục đọc phiên bản cũ; người đọc mở sau thao tác đổi tên sẽ thấy phiên bản mới. Nhờ vậy, người đọc không phải quan sát một tệp đang được ghi dở.

Tuy nhiên, để hiểu đầy đủ giải pháp, cần phân biệt hai thuộc tính:

- **Tính nguyên tử (atomicity):** một thay đổi tên tệp được quan sát như một thao tác trọn vẹn trong không gian tên. Người đọc không nhìn thấy một trạng thái trung gian do thao tác đổi tên tạo ra.
- **Tính bền vững (durability):** sau khi thao tác được xác nhận thành công, dữ liệu và thay đổi tên vẫn còn sau khi hệ thống khởi động lại do sự cố.

Đổi tên nguyên tử giúp bảo vệ cách các tiến trình đang chạy nhìn thấy tên tệp. Nó không tự bảo đảm nội dung và tên mới đã được lưu bền vững trên thiết bị.

## 2. Đổi tên nguyên tử hoạt động như thế nào?

Trên POSIX, lời gọi hệ thống **rename** thay đổi một entry trong thư mục: một tên cũ được đổi thành tên mới, hoặc tên đích được thay thế bằng entry đang được đổi tên. Khi nguồn và đích nằm trên cùng một hệ thống tệp, thao tác rename được thực hiện nguyên tử đối với các tiến trình quan sát không gian tên.

Ví dụ, một chương trình có thể tạo tệp mới tên settings.json.tmp, ghi đầy đủ nội dung, rồi đổi tên nó thành settings.json. Nếu tệp đích đã tồn tại và việc thay thế được hệ thống tệp hỗ trợ, người đọc sẽ thấy tên settings.json trỏ tới phiên bản cũ hoặc phiên bản mới. Họ không nhìn thấy nội dung được sao chép từng phần vào tên đích.

### Điều gì được bảo đảm?

Đổi tên nguyên tử có một số hệ quả quan trọng:

- Các tiến trình tra cứu tên tệp trong lúc rename không nhìn thấy một trạng thái mà thao tác rename mới thực hiện được một nửa.
- Khi thay thế một tệp đích, tên đích được chuyển sang entry mới như một thao tác nguyên tử trong phạm vi hệ thống tệp.
- Một tiến trình đã mở tệp cũ vẫn có thể tiếp tục đọc qua file descriptor của nó. File descriptor tham chiếu tới đối tượng tệp đã mở, không tự chuyển sang phiên bản mới chỉ vì tên trong thư mục đã đổi.
- Một tiến trình mở tên đích sau khi rename hoàn tất sẽ nhận được phiên bản mới.

Điểm thứ ba giải thích vì sao một số dịch vụ không thấy thay đổi ngay lập tức: chúng giữ file descriptor mở từ trước. Muốn tải lại cấu hình, dịch vụ cần mở lại tên tệp hoặc có cơ chế phát hiện thay đổi phù hợp.

### Điều kiện cùng hệ thống tệp

Tính nguyên tử của rename thông thường yêu cầu nguồn và đích nằm trên cùng một hệ thống tệp. Đặt tệp tạm trong cùng thư mục với tệp đích là cách đơn giản để đáp ứng điều kiện này.

Nếu nguồn và đích ở hai hệ thống tệp khác nhau, lời gọi rename thường thất bại với lỗi EXDEV. Chương trình có thể sao chép dữ liệu sang hệ thống tệp đích rồi xóa nguồn, nhưng quy trình sao chép và xóa không có tính nguyên tử tương đương. Người đọc có thể nhìn thấy tệp đích đang được sao chép.

Ngay cả khi hai thư mục khác nhau nhưng cùng một hệ thống tệp, cần kiểm tra các điều kiện cụ thể của hệ điều hành và loại entry. Đối với quy trình công bố tệp thông thường, dùng một thư mục cho cả tệp tạm và tên đích giúp đơn giản hóa việc đồng bộ.

### Rename không đồng nghĩa với lưu bền vững

Sau khi rename trả về thành công, các tiến trình đang chạy có thể quan sát tên mới. Nhưng nếu hệ thống mất điện ngay sau đó, thay đổi thư mục có thể chưa được ghi bền vững. Khi khởi động lại, hệ thống tệp có thể phục hồi trạng thái tên cũ hoặc một trạng thái khác tùy hệ thống tệp và thời điểm dữ liệu được đồng bộ.

Do đó, rename giải quyết vấn đề công bố nguyên tử trong lúc hệ thống hoạt động. Để xây dựng quy trình có thể chịu được sự cố, chương trình còn phải đồng bộ nội dung tệp và entry trong thư mục.

## 3. fsync tệp: làm bền vững nội dung và metadata của tệp

Khi chương trình gọi write, dữ liệu thường được chuyển vào bộ đệm của thư viện hoặc cache của hệ điều hành trước khi được ghi xuống thiết bị lưu trữ. Việc write trả về thành công thường chỉ cho biết hệ thống đã tiếp nhận số byte tương ứng; nó không tự khẳng định dữ liệu đã nằm trên phương tiện lưu trữ bền vững.

Trên POSIX, **fsync(file_descriptor)** yêu cầu đồng bộ dữ liệu đã sửa đổi và metadata cần thiết của tệp xuống thiết bị lưu trữ theo hợp đồng của hệ điều hành. Ví dụ, kích thước tệp là metadata cần thiết để đọc được phần dữ liệu mới. Lời gọi chỉ trả về thành công sau khi hệ điều hành hoàn thành yêu cầu đồng bộ theo quy tắc nền tảng.

Trong Python, đối tượng tệp có thể còn giữ dữ liệu trong bộ đệm ở tầng thư viện. Vì vậy, trước khi gọi os.fsync, cần gọi flush để chuyển dữ liệu từ bộ đệm của Python tới hệ điều hành.

~~~python
stream.write(content)
stream.flush()
os.fsync(stream.fileno())
~~~

Ba thao tác này có vai trò khác nhau:

| Thao tác | Vai trò |
|---|---|
| write | Ghi dữ liệu qua giao diện của chương trình |
| flush | Đẩy dữ liệu trong bộ đệm của thư viện xuống hệ điều hành |
| fsync | Yêu cầu hệ điều hành đồng bộ dữ liệu và metadata của tệp xuống lưu trữ bền vững |

Đóng tệp là bước quản lý vòng đời file descriptor và có thể báo lỗi ghi còn tồn đọng, nhưng không nên xem close như một cam kết thay thế cho fsync khi ứng dụng cần bảo đảm độ bền sau sự cố.

### fsync và fdatasync

Trên nhiều hệ thống POSIX có **fdatasync**, một lời gọi tập trung đồng bộ dữ liệu và metadata cần thiết để truy xuất dữ liệu, trong khi có thể bỏ qua một số metadata không ảnh hưởng đến khả năng đọc nội dung. **fsync** yêu cầu đồng bộ dữ liệu và metadata của tệp đầy đủ hơn.

Đối với quy trình công bố tệp mới, fsync là lựa chọn dễ hiểu và thường được dùng vì chương trình muốn bảo đảm nội dung cùng các metadata cần thiết của phiên bản mới đã được ghi trước khi công bố tên tệp. Nếu tối ưu bằng fdatasync, cần hiểu rõ hợp đồng của nền tảng và metadata nào được bảo đảm.

### Metadata phải được thiết lập trước khi đồng bộ

Nếu tệp mới cần quyền truy cập, chủ sở hữu, ACL hoặc extended attributes cụ thể, chương trình nên thiết lập các thuộc tính đó trước lần fsync cuối cùng của tệp. Như vậy, nội dung và metadata mà ứng dụng dự định công bố được đồng bộ cùng nhau trước khi đổi tên.

Ví dụ, tệp tạm do một API tạo ra có thể có quyền truy cập mặc định chỉ dành cho chủ sở hữu. Nếu phiên bản cuối cần quyền đọc cho một nhóm dịch vụ, chương trình phải thiết lập quyền thích hợp trước khi công bố. Việc thay đổi metadata sau rename sẽ tạo thêm một thay đổi cần đồng bộ và có thể để lộ một khoảng thời gian với quyền truy cập chưa đúng.

## 4. fsync thư mục: làm bền vững thay đổi tên tệp

Một thư mục cũng là một đối tượng của hệ thống tệp. Nội dung logic của thư mục là tập hợp các entry ánh xạ tên sang đối tượng tệp hoặc thư mục con. Khi chương trình tạo, xóa hoặc đổi tên một entry, metadata của thư mục thay đổi.

**fsync trên file descriptor của thư mục** yêu cầu hệ điều hành đồng bộ những thay đổi liên quan đến thư mục đó theo hỗ trợ của nền tảng. Trên Linux, chương trình thường mở thư mục bằng open với O_RDONLY và O_DIRECTORY, sau đó gọi fsync trên descriptor nhận được.

Ví dụ khái niệm:

~~~c
int dir_fd = open("/srv/app/config", O_RDONLY | O_DIRECTORY);
if (dir_fd == -1) {
    /* Xử lý lỗi mở thư mục */
}

/* Thực hiện rename tệp trong thư mục này. */

if (fsync(dir_fd) == -1) {
    /* Thay đổi tên chưa được xác nhận bền vững. */
}

close(dir_fd);
~~~

Đồng bộ file descriptor của tệp và đồng bộ file descriptor của thư mục bảo vệ hai loại trạng thái khác nhau:

- **fsync tệp:** bảo đảm nội dung và metadata của đối tượng tệp được đồng bộ.
- **fsync thư mục:** bảo đảm thay đổi entry, chẳng hạn tên mới sau rename, được đồng bộ.

Nếu chỉ fsync tệp mới, nội dung của inode có thể đã bền vững nhưng entry tên mới vẫn chưa được xác nhận bền vững. Nếu chỉ fsync thư mục, entry mới có thể được lưu nhưng dữ liệu tệp chưa chắc đã được đồng bộ đầy đủ. Quy trình công bố an toàn cần cả hai, theo đúng thứ tự.

### Đồng bộ một hay hai thư mục?

Nếu tệp tạm và tên đích nằm trong cùng một thư mục, sau rename chỉ cần đồng bộ descriptor của thư mục đó.

Nếu rename di chuyển entry từ một thư mục nguồn sang một thư mục đích khác nhưng vẫn trên cùng hệ thống tệp, hai thư mục đều thay đổi: entry bị xóa khỏi thư mục nguồn và được thêm vào thư mục đích. Để yêu cầu tính bền vững cho cả hai thay đổi, chương trình cần fsync cả thư mục nguồn và thư mục đích sau rename.

Việc fsync thư mục có thể không được hỗ trợ giống nhau trên mọi hệ điều hành hoặc mọi loại hệ thống tệp. Một số nền tảng có thể trả lỗi khi fsync descriptor thư mục. Chương trình cần xác định hợp đồng hỗ trợ của môi trường triển khai thay vì bỏ qua lỗi này.

## 5. Quy trình công bố tệp an toàn

Một quy trình phổ biến để thay thế một tệp là tạo tệp tạm trong cùng thư mục, ghi dữ liệu, đồng bộ tệp, đổi tên tệp tạm sang tên đích và cuối cùng đồng bộ thư mục.

1. **Tạo tệp tạm trong thư mục đích.** Dùng tên duy nhất, tạo độc quyền để tránh đụng tên với tiến trình khác. Tệp tạm nằm cùng hệ thống tệp với tên đích.
2. **Ghi toàn bộ nội dung.** Xử lý việc ghi thiếu byte hoặc lỗi giữa chừng. Thiết lập quyền, chủ sở hữu và metadata cần thiết trước khi công bố.
3. **Đồng bộ tệp tạm.** Gọi fsync trên file descriptor sau khi đẩy bộ đệm thư viện xuống hệ điều hành. Kiểm tra lỗi trả về.
4. **Đổi tên nguyên tử.** Dùng rename hoặc API tương đương để thay thế tên đích bằng tệp đã hoàn chỉnh.
5. **Đồng bộ thư mục cha.** Gọi fsync trên descriptor của thư mục chứa entry vừa thay đổi để yêu cầu lưu bền vững việc công bố tên mới.

Thứ tự là quan trọng. Nếu đổi tên trước khi fsync tệp, người đọc có thể nhìn thấy tên mới trong khi nội dung chưa được yêu cầu đồng bộ. Nếu bỏ qua fsync thư mục, tên mới có thể chưa bền vững sau khi hệ thống gặp sự cố.

### Ví dụ Python trên Linux

Ví dụ sau minh họa thay thế một tệp trong cùng thư mục. Nó dùng tempfile để tạo tệp tạm duy nhất, os.fsync để đồng bộ nội dung và metadata, os.replace để thay thế entry đích, rồi đồng bộ thư mục cha.

~~~python
import os
import tempfile

def publish_atomically(path, content, mode=0o644):
    path = os.path.abspath(path)
    directory = os.path.dirname(path)
    target_name = os.path.basename(path)

    dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    tmp_fd = None
    tmp_name = None

    try:
        tmp_fd, tmp_path = tempfile.mkstemp(
            prefix=".publish-",
            dir=directory
        )
        tmp_name = os.path.basename(tmp_path)

        stream = os.fdopen(tmp_fd, "wb")
        tmp_fd = None  # stream chịu trách nhiệm đóng descriptor

        with stream:
            stream.write(content)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())

        os.replace(
            tmp_name,
            target_name,
            src_dir_fd=dir_fd,
            dst_dir_fd=dir_fd
        )

        os.fsync(dir_fd)

    finally:
        if tmp_fd is not None:
            os.close(tmp_fd)

        if tmp_name is not None:
            try:
                os.unlink(tmp_name, dir_fd=dir_fd)
            except FileNotFoundError:
                pass

        os.close(dir_fd)
~~~

Trong ví dụ:

- **mkstemp** tạo và mở tệp tạm với tên duy nhất trong thư mục được chỉ định.
- **flush** đẩy dữ liệu từ bộ đệm của Python xuống hệ điều hành.
- **fchmod** thiết lập quyền của tệp trước khi đồng bộ và công bố.
- **fsync(stream.fileno())** yêu cầu đồng bộ nội dung và metadata của tệp tạm.
- **os.replace** thay entry đích bằng entry tệp tạm. Hai tên được thao tác tương đối với cùng directory descriptor.
- **fsync(dir_fd)** yêu cầu đồng bộ thay đổi trong thư mục sau khi đổi tên.
- Khối finally đóng descriptor và xóa tệp tạm nếu quy trình dừng trước khi rename hoàn tất. Nếu rename đã thành công, tên tạm không còn tồn tại nên thao tác xóa được bỏ qua.

Đây là ví dụ dành cho môi trường Unix/Linux có hỗ trợ directory descriptor và fsync thư mục. Trong chương trình thực tế, cần bổ sung xử lý lỗi theo nghiệp vụ, kiểm tra kiểu dữ liệu đầu vào, bảo toàn ACL/chủ sở hữu/xattr nếu cần và quyết định cách báo trạng thái khi fsync thư mục thất bại.

Một điểm cần chú ý: nếu os.replace đã thành công nhưng fsync thư mục trả lỗi, phiên bản mới có thể đang hiển thị cho các tiến trình khác. Chương trình không thể giả định rằng thao tác chưa xảy ra hoặc tự động quay lại phiên bản cũ. Kết quả về độ bền lúc này chưa được xác nhận; ứng dụng cần báo trạng thái không chắc chắn, ghi nhận lỗi và có chiến lược kiểm tra hoặc phục hồi.

## 6. Điều gì xảy ra nếu hệ thống gặp sự cố giữa quy trình?

Một quy trình an toàn cần xem xét thời điểm mất điện hoặc kernel crash có thể xảy ra. Bảng sau mô tả trạng thái có thể quan sát sau khi khởi động lại. Kết quả chính xác còn phụ thuộc hệ thống tệp và thiết bị lưu trữ, nhưng các mốc đồng bộ giúp xác định điều gì đã được yêu cầu lưu bền vững.

| Thời điểm xảy ra sự cố | Ý nghĩa đối với tệp đích |
|---|---|
| Trước khi ghi xong tệp tạm | Tệp tạm có thể thiếu dữ liệu hoặc không tồn tại; tên đích cũ chưa bị thay thế |
| Sau fsync tệp tạm, trước rename | Nội dung tệp tạm đã được yêu cầu đồng bộ; tên đích cũ vẫn được giữ. Tệp tạm có thể còn lại để dọn dẹp |
| Sau rename, trước fsync thư mục | Tiến trình đang chạy đã quan sát tên mới, nhưng thay đổi entry chưa được xác nhận bền vững; sau sự cố có thể mất hoặc quay lại trạng thái trước đó tùy hệ thống tệp |
| Sau fsync thư mục thành công | Nội dung tệp đã được đồng bộ trước rename và thay đổi entry đã được yêu cầu đồng bộ; đây là điểm công bố có cam kết bền vững theo hợp đồng của nền tảng |

Sự khác biệt giữa hai mốc cuối rất quan trọng. Sau rename, người đọc đang chạy có thể thấy phiên bản mới. Nhưng chỉ sau khi fsync thư mục thành công, chương trình mới có cơ sở để coi việc công bố tên mới đã được đồng bộ bền vững theo quy tắc của hệ điều hành và hệ thống tệp.

### Khi fsync trả lỗi

Không được bỏ qua lỗi từ fsync. Lỗi có thể cho biết dữ liệu chưa được đồng bộ như yêu cầu, thiết bị lưu trữ gặp vấn đề hoặc hệ thống tệp không hỗ trợ thao tác đó.

Cách xử lý tùy thuộc thời điểm:

- Nếu fsync tệp tạm lỗi trước rename, không công bố tệp đó. Đóng và xóa tệp tạm nếu có thể; giữ nguyên tên đích cũ.
- Nếu rename lỗi, kiểm tra nguyên nhân. Ví dụ, EXDEV cho biết nguồn và đích nằm trên các hệ thống tệp khác nhau; chương trình cần bố trí lại tệp tạm.
- Nếu fsync thư mục lỗi sau rename, tên mới có thể đã được công bố trong bộ nhớ hệ thống. Không được tuyên bố cập nhật đã bền vững. Cần ghi nhận trạng thái không chắc chắn và thực hiện quy trình phục hồi phù hợp.

Không phải mọi lỗi đều có thể khắc phục bằng cách gọi lại một cách mù quáng. Nếu thiết bị báo lỗi I/O, việc retry có thể tiếp tục thất bại; ứng dụng nên chuyển trạng thái hệ thống sang chế độ cần kiểm tra hoặc phục hồi.

## 7. Các lỗi thiết kế thường gặp

| Cách làm sai | Hệ quả | Cách xử lý |
|---|---|---|
| Ghi trực tiếp vào tệp đang được đọc | Người đọc có thể nhận nội dung rỗng hoặc một phần | Ghi tệp tạm hoàn chỉnh rồi rename |
| Tạo tệp tạm trên hệ thống tệp khác | Rename có thể lỗi EXDEV; sao chép thay thế không còn nguyên tử | Tạo tệp tạm trong thư mục đích |
| Chỉ gọi flush hoặc close | Dữ liệu có thể mới được chuyển vào cache của hệ điều hành | Gọi fsync khi cần độ bền |
| Chỉ fsync tệp mà bỏ qua thư mục | Nội dung có thể bền vững nhưng entry mới chưa được xác nhận bền vững | fsync thư mục cha sau rename |
| Chỉ fsync thư mục mà bỏ qua tệp | Tên mới có thể được lưu nhưng dữ liệu của tệp chưa được đồng bộ đầy đủ | fsync tệp trước rename |
| Gọi rename rồi mới fsync tệp | Tên mới được công bố trước khi nội dung được yêu cầu đồng bộ | fsync tệp trước rename |
| Bỏ qua lỗi fsync | Ứng dụng báo thành công dù độ bền chưa được xác nhận | Kiểm tra và xử lý mọi lỗi đồng bộ |
| Dùng tên tệp tạm cố định | Hai tiến trình ghi có thể đụng nhau hoặc xóa nhầm tệp | Dùng tên duy nhất và tạo độc quyền |
| Giả định rename giải quyết mọi cập nhật đồng thời | Hai writer vẫn có thể ghi đè kết quả của nhau | Dùng khóa, phiên bản hoặc cơ chế kiểm tra xung đột |

### Tính nguyên tử không giải quyết xung đột giữa nhiều writer

Giả sử hai tiến trình cùng đọc phiên bản cấu hình số 10, rồi mỗi tiến trình tạo một bản mới. Tiến trình A công bố phiên bản 11A; sau đó tiến trình B công bố phiên bản 11B. Mỗi lần rename đều nguyên tử, nhưng kết quả cuối cùng chỉ còn phiên bản của B. Thay đổi của A đã bị ghi đè.

Nếu cần tránh mất cập nhật, ứng dụng phải có cơ chế phối hợp writer, chẳng hạn khóa tệp, một tiến trình ghi duy nhất, số phiên bản hoặc thao tác kiểm tra phiên bản hiện tại trước khi công bố. Atomic rename chỉ bảo vệ việc chuyển đổi một entry tên tệp.

### Một lần rename không tạo giao dịch cho nhiều tệp

Nếu một phiên bản ứng dụng gồm ba tệp cần được cập nhật cùng lúc, rename từng tệp riêng lẻ không tạo ra một giao dịch nguyên tử cho cả bộ ba. Người đọc có thể thấy hai tệp mới và một tệp cũ.

Một thiết kế phổ biến là ghi mỗi phiên bản vào một thư mục riêng, đồng bộ các tệp và thư mục cần thiết, sau đó cập nhật một entry tham chiếu duy nhất như current hoặc manifest để chỉ tới phiên bản đã hoàn chỉnh. Điểm công bố cuối cùng trở thành một thay đổi tên duy nhất. Thiết kế này vẫn cần xác định chính xác thứ tự fsync cho các tệp, thư mục con và thư mục cha.

## 8. Giới hạn của bảo đảm độ bền

fsync là yêu cầu đồng bộ qua hệ điều hành, nhưng kết quả cuối cùng còn phụ thuộc toàn bộ đường đi lưu trữ:

- Hệ thống tệp phải triển khai đúng hợp đồng đồng bộ và xử lý metadata.
- Bộ điều khiển lưu trữ, ổ đĩa hoặc thiết bị flash phải thực thi các lệnh flush/barrier theo đúng cam kết.
- Lớp ảo hóa, RAID, cache ghi hoặc thiết bị mạng không được xác nhận hoàn tất trước khi dữ liệu thực sự đủ bền vững theo hợp đồng.
- Hệ thống tệp mạng có thể có ngữ nghĩa khác với hệ thống tệp cục bộ; cần kiểm tra tài liệu của giao thức và máy chủ.
- Một số nền tảng không hỗ trợ fsync thư mục hoặc có cách bảo đảm khác. Không nên mang nguyên giả định Linux sang mọi hệ điều hành.

Độ bền cũng không đồng nghĩa với khả năng chống mọi loại mất dữ liệu. fsync không thay thế sao lưu, nhân bản, kiểm tra checksum hay cơ chế phục hồi ứng dụng. Nó giúp yêu cầu hệ thống lưu dữ liệu và thay đổi namespace theo đúng thứ tự cần thiết.

## 9. Khi nào nên dùng quy trình công bố tệp an toàn?

Mẫu tệp tạm, fsync và rename hữu ích khi một phiên bản hoàn chỉnh cần xuất hiện dưới một tên ổn định:

- **Tệp cấu hình:** dịch vụ chỉ đọc cấu hình cũ hoặc mới, tránh đọc nội dung đang ghi dở.
- **Manifest triển khai:** một manifest mới chỉ được công bố sau khi tất cả tài nguyên mà nó tham chiếu đã sẵn sàng.
- **Checkpoint:** tiến trình tính toán ghi trạng thái hoàn chỉnh rồi công bố checkpoint để có thể phục hồi sau sự cố.
- **Chỉ mục hoặc metadata:** một chỉ mục mới được tạo ở nơi tạm rồi thay thế bản đang dùng.
- **Tệp kết quả xử lý:** người tiêu thụ chỉ nhìn thấy kết quả khi chương trình đã ghi xong toàn bộ nội dung.

Trong mọi trường hợp, hãy xác định rõ điều gì cần được bảo vệ: người đọc không thấy dữ liệu dở dang, dữ liệu phải tồn tại sau sự cố, nhiều writer không được ghi đè lẫn nhau, hay một nhóm nhiều tệp phải được công bố đồng bộ. Mỗi yêu cầu cần cơ chế tương ứng.

Đổi tên nguyên tử cung cấp điểm chuyển đổi rõ ràng trong không gian tên. fsync tệp bảo vệ nội dung và metadata của phiên bản mới; fsync thư mục bảo vệ entry công bố phiên bản đó. Kết hợp đúng thứ tự, ba cơ chế tạo thành nền tảng cho việc cập nhật tệp tin cậy trên các hệ thống tệp hỗ trợ ngữ nghĩa tương ứng.
