# Tệp tạm, đường dẫn tài nguyên và dọn dẹp khi chương trình kết thúc

Trong lúc chạy, chương trình có thể cần lưu dữ liệu trung gian, tạo bản nháp, giải nén nội dung, ghi log tạm hoặc chuẩn bị một tệp trước khi thay thế tệp chính. Những dữ liệu này thường không phải dữ liệu lâu dài của người dùng. Runtime và hệ điều hành cung cấp các cơ chế để tạo **tệp tạm** (temporary file), chọn thư mục phù hợp, xác định đường dẫn đến tài nguyên và thu hồi dữ liệu khi công việc kết thúc.

Các lỗi thường gặp gồm tạo tệp tạm ở một vị trí không có quyền ghi, ghép đường dẫn dựa trên thư mục làm việc hiện tại mà không biết nó là gì, giả định tài nguyên đóng gói luôn là một tệp vật lý, hoặc chỉ dựa vào hàm cleanup khi chương trình thoát bình thường. Một thiết kế tốt phải xác định rõ nơi lưu, ai sở hữu tệp, thời gian sống, quyền truy cập và cách xử lý khi chương trình kết thúc bất thường.

Trong module **RUNTIME_FUNDAMENTALS**, bài này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các khái niệm áp dụng cho ứng dụng desktop, dịch vụ, công cụ dòng lệnh, worker, ứng dụng đóng gói và chương trình chạy trong môi trường giới hạn; API cụ thể phụ thuộc hệ điều hành và runtime.

## 1. Tệp tạm là gì?

### 1.1. Mục đích của tệp tạm

**Tệp tạm** là tệp được tạo để phục vụ một thao tác hoặc một khoảng thời gian sử dụng có giới hạn. Ví dụ:

- Buffer lớn cần ghi ra đĩa thay vì giữ toàn bộ trong RAM.
- Nội dung tải về trước khi xác minh rồi mới đưa vào vị trí chính thức.
- Tệp trung gian khi chuyển đổi định dạng, nén hoặc giải nén.
- Bản nháp khi cập nhật cấu hình hoặc dữ liệu.
- Tệp trao đổi giữa các tiến trình.
- Dữ liệu cache có thể tạo lại khi cần.
- Báo cáo hoặc artifact chỉ tồn tại trong một phiên làm việc.

Tệp tạm có thể nằm trong thư mục tạm của hệ điều hành, một thư mục tạm riêng của ứng dụng hoặc một thư mục làm việc được quản lý theo phiên.

### 1.2. Tạm thời là thuộc tính về vòng đời

Một tệp không tự trở thành “tạm” chỉ vì tên có chữ tmp. Tính tạm thời đến từ quy tắc sở hữu và thời hạn sử dụng:

- Thành phần nào tạo tệp?
- Thành phần nào được phép đọc/ghi?
- Tệp được giữ đến khi nào?
- Điều kiện nào khiến tệp cần được xóa?
- Nếu chương trình dừng bất thường, ai xử lý phần còn sót?

Nếu không xác định các quy tắc này, tệp tạm có thể tồn tại mãi và trở thành dữ liệu rác hoặc rò rỉ dung lượng đĩa.

### 1.3. Phân biệt temporary, cache và dữ liệu lâu dài

| Loại dữ liệu | Mục đích | Có thể xóa và tạo lại? | Vị trí thường dùng |
|---|---|---|---|
| Tệp tạm | Trung gian cho một thao tác/phiên | Thường có, sau khi hết sử dụng | Thư mục temp hoặc workspace riêng |
| Cache | Tăng tốc bằng cách giữ kết quả có thể tái tạo | Thường có, nhưng cần chấp nhận cache miss | Thư mục cache của ứng dụng/người dùng |
| Dữ liệu người dùng | Lưu nội dung người dùng tạo hoặc cần giữ | Không được tự ý xóa | Thư mục dữ liệu người dùng |
| Cấu hình | Điều khiển hành vi ứng dụng | Không được coi là dữ liệu tạm | Thư mục cấu hình phù hợp |
| Resource đóng gói | Nội dung ứng dụng cần để hoạt động | Thường thuộc phiên bản cài đặt | Bundle, package hoặc thư mục tài nguyên |

Không nên đặt dữ liệu duy nhất của người dùng vào thư mục tạm hoặc cache. Việc hệ thống dọn temp/cache có thể khiến dữ liệu đó mất.

## 2. Chọn thư mục tạm

### 2.1. Dùng thư mục tạm do môi trường cung cấp

Hệ điều hành hoặc runtime thường cung cấp API để tìm thư mục tạm phù hợp. Nguồn này có thể được cấu hình theo môi trường, tài khoản người dùng, container hoặc chính sách quản trị.

Nên dùng API tìm thư mục tạm của runtime/hệ điều hành thay vì tự đoán một đường dẫn cố định. Những vị trí như /tmp, C:\Temp hoặc thư mục hiện tại có thể không tồn tại, không có quyền ghi hoặc không phù hợp với môi trường triển khai.

### 2.2. Các tiêu chí chọn nơi lưu

- **Quyền truy cập:** tiến trình hiện tại có thể tạo, đọc, ghi và xóa tệp không?
- **Phạm vi người dùng:** tệp chỉ thuộc một người dùng hay được nhiều tài khoản chia sẻ?
- **Dung lượng:** phân vùng còn đủ chỗ và có quota không?
- **Quyền riêng tư:** người dùng khác có thể đọc tệp không?
- **Vòng đời:** hệ thống có thể tự dọn thư mục này khi reboot hoặc logout không?
- **Tính chất lưu trữ:** dữ liệu có cần tồn tại qua lần khởi động lại không?
- **Khả năng thực thi:** thư mục có bị cấm chạy chương trình hoặc script không?

Thư mục temp phù hợp cho dữ liệu trung gian có thể tạo lại. Dữ liệu cần tồn tại lâu hơn nên dùng thư mục dữ liệu hoặc cache phù hợp với chính sách của ứng dụng.

### 2.3. Tạo thư mục riêng cho ứng dụng hoặc phiên

Thay vì đặt hàng trăm tệp rời vào thư mục temp chung, ứng dụng có thể tạo một thư mục con riêng:

~~~text
<system-temp>/
  my-application/
    session-<unique-id>/
      input.part
      decoded.data
      output.tmp
~~~

Lợi ích:

- Dễ xác định tệp thuộc phiên nào.
- Có thể dọn toàn bộ dữ liệu của một phiên sau khi hoàn tất.
- Giảm nguy cơ xóa nhầm tệp của tiến trình khác.
- Dễ đặt quyền truy cập và quota theo nhóm dữ liệu.
- Có thể ghi metadata về owner, thời điểm tạo và mục đích.

Tên thư mục phiên cần đủ duy nhất để nhiều instance của ứng dụng không đụng nhau.

### 2.4. Không giả định thư mục temp là riêng tư

Thư mục temp chung có thể được nhiều tiến trình hoặc người dùng sử dụng. Tệp chứa dữ liệu nhạy cảm cần quyền truy cập hạn chế theo khả năng của hệ thống. Không nên dựa vào tên khó đoán như biện pháp bảo vệ duy nhất.

Nếu cần lưu dữ liệu nhạy cảm, hãy đánh giá quyền thư mục/tệp, chính sách mã hóa, thời gian lưu và việc dữ liệu có xuất hiện trong backup, snapshot hoặc journal hay không.

## 3. Tạo tệp tạm an toàn

### 3.1. Tránh tạo tên trước rồi mới mở

Một lỗi thiết kế là tự ghép tên tệp từ thời gian hoặc số ngẫu nhiên, kiểm tra tên chưa tồn tại rồi mới mở:

~~~text
name = temp_directory + random_name()

nếu file_exists(name) == false:
    open(name)
~~~

Giữa bước kiểm tra và bước mở, một tiến trình khác có thể tạo tệp cùng tên hoặc thay đường dẫn bằng symbolic link. Đây là race condition kiểu time-of-check to time-of-use (TOCTOU).

### 3.2. Dùng thao tác tạo độc quyền

Ưu tiên API tạo tệp tạm thực hiện việc chọn tên và mở/tạo tệp trong một thao tác an toàn, thường có chế độ tạo độc quyền (exclusive create). Hệ thống sẽ thất bại nếu tên đã tồn tại thay vì vô tình mở hoặc ghi đè tệp của tiến trình khác.

Nguyên tắc:

1. Chọn thư mục temp phù hợp.
2. Dùng API tạo tệp tạm có tên duy nhất và tạo độc quyền.
3. Giữ handle đã mở để đọc/ghi.
4. Không đóng rồi mở lại chỉ bằng tên nếu không cần thiết.
5. Đóng và xóa tệp khi hết vòng đời.

Một số API tạo tệp tạm có thể tự xóa khi handle cuối cùng đóng hoặc khi tiến trình kết thúc; không nên giả định hành vi này nếu chưa kiểm tra hợp đồng.

### 3.3. Quyền truy cập tối thiểu

Tệp tạm nên được tạo với quyền phù hợp, thường chỉ cho owner hoặc nhóm cần thiết truy cập. Tránh tạo tệp chứa dữ liệu riêng tư với quyền đọc/ghi quá rộng.

Quyền của thư mục cha cũng quan trọng. Nếu người dùng khác có thể thay thế entry trong thư mục, chương trình cần dùng API an toàn chống symlink/race theo nền tảng.

### 3.4. Tên tệp và nội dung không phải cùng một vấn đề

Tên ngẫu nhiên khó đoán giúp giảm va chạm và một số rủi ro đoán tên, nhưng không thay thế:

- Tạo độc quyền.
- Quyền truy cập hạn chế.
- Xác thực đường dẫn và handle.
- Kiểm soát quyền sở hữu.
- Mã hóa dữ liệu khi yêu cầu bảo mật.

Không đưa mật khẩu, token hoặc dữ liệu nhạy cảm vào tên tệp vì tên có thể xuất hiện trong log, danh sách tiến trình, telemetry hoặc công cụ chẩn đoán.

## 4. Đường dẫn tài nguyên trong chương trình

### 4.1. Path là gì?

**Đường dẫn** (path) là cách định danh vị trí của một đối tượng trong không gian tên của hệ thống tệp hoặc một hệ thống tài nguyên. Nó có thể biểu diễn:

- Tệp hoặc thư mục trên hệ thống tệp.
- Tài nguyên nằm trong gói cài đặt.
- Tài nguyên được nhúng trong binary.
- Tài nguyên ảo do runtime hoặc framework cung cấp.
- Một đối tượng trong hệ thống lưu trữ từ xa nếu API biểu diễn nó như URI hoặc resource identifier.

Không phải mọi resource path đều là đường dẫn tệp vật lý có thể truyền cho API mở tệp của hệ điều hành.

### 4.2. Đường dẫn tuyệt đối và tương đối

- **Absolute path:** định danh vị trí bắt đầu từ gốc của hệ thống tên đường dẫn.
- **Relative path:** định danh vị trí tương đối với một thư mục gốc được chọn.

~~~text
Ví dụ minh họa:

Absolute:
  /srv/app/config/settings.json

Relative:
  config/settings.json
~~~

Relative path chỉ có ý nghĩa khi biết base directory dùng để phân giải nó. Nếu base không rõ, cùng một chuỗi có thể trỏ đến các tệp khác nhau.

### 4.3. Current working directory (CWD)

**Current working directory** là thư mục làm việc hiện tại của tiến trình. Nhiều API phân giải relative path dựa trên CWD.

Ví dụ:

~~~text
CWD = /home/user
relative path = data/input.bin
resolved path = /home/user/data/input.bin
~~~

Nếu ứng dụng được khởi chạy từ terminal, shortcut, service manager hoặc test runner khác nhau, CWD có thể khác nhau. Vì vậy, không nên giả định relative path luôn tính từ thư mục chứa mã nguồn hoặc executable.

### 4.4. Các base directory khác nhau

Một ứng dụng có thể cần nhiều gốc đường dẫn:

| Base directory | Mục đích |
|---|---|
| Current working directory | Tài nguyên do người gọi chỉ định tương đối với thư mục làm việc |
| Executable/application directory | Tệp đi kèm binary hoặc thư mục triển khai |
| Resource/package root | Nội dung đóng gói, bundle hoặc resource archive |
| User data directory | Dữ liệu người dùng hoặc trạng thái lâu dài của ứng dụng |
| User cache directory | Dữ liệu có thể tái tạo để tăng tốc |
| Temporary directory | Dữ liệu trung gian có thời gian sống ngắn |
| Configuration directory | Cấu hình do người dùng hoặc quản trị viên cung cấp |

Không nên dùng một base duy nhất cho mọi mục đích. Tệp cấu hình, resource chỉ đọc, cache và tệp tạm có chính sách vòng đời khác nhau.

## 5. Đường dẫn tài nguyên và tài nguyên đóng gói

### 5.1. Resource không nhất thiết là file bên ngoài

Ứng dụng có thể đóng gói ảnh, font, mẫu, schema, chứng thư hoặc dữ liệu mặc định bên trong package, archive hoặc binary. Runtime cung cấp API truy cập các tài nguyên này theo tên hoặc ID.

~~~text
Application package
  ├── executable
  ├── resources/
  │     ├── templates/
  │     ├── images/
  │     └── schemas/
  └── metadata

Resource API ──► đọc nội dung theo resource ID/path
~~~

Resource trong package có thể chỉ đọc và không có một path vật lý độc lập. API có thể trả stream, buffer hoặc resource handle thay vì tên tệp.

### 5.2. Không ghi vào thư mục cài đặt để lưu trạng thái runtime

Thư mục cài đặt có thể chỉ đọc, được quản trị viên bảo vệ hoặc được thay thế khi cập nhật ứng dụng. Dữ liệu do người dùng tạo, cache và tệp tạm nên đặt vào thư mục dữ liệu/cache/temp phù hợp.

Nếu cần biến resource đóng gói thành tệp vật lý cho một thư viện bên ngoài, có thể trích xuất vào cache hoặc temp bằng tên có phiên bản/hash, kiểm tra nội dung và quản lý cleanup theo vòng đời.

### 5.3. Resource path, filesystem path và URI

Ba khái niệm có thể trông giống nhau nhưng khác hợp đồng:

- Filesystem path được hệ thống tệp hiểu.
- Resource path được package manager hoặc runtime resource loader hiểu.
- URI định danh tài nguyên theo scheme, ví dụ https:, file: hoặc scheme riêng.

Không nên chuyển đổi tùy tiện giữa chúng bằng cách nối chuỗi. Dùng API tương ứng để mở hoặc chuyển đổi khi runtime hỗ trợ.

### 5.4. Tài nguyên theo phiên bản

Resource có thể thay đổi giữa các phiên bản ứng dụng. Nếu cache lưu bản đã trích xuất, cần gắn version, hash hoặc revision để tránh dùng nội dung cũ sau khi ứng dụng cập nhật.

Một chiến lược phổ biến:

1. Xác định resource ID và phiên bản.
2. Kiểm tra cache tương ứng.
3. Nếu thiếu hoặc sai hash, trích xuất bản mới vào tệp tạm.
4. Xác minh nội dung.
5. Đưa bản mới vào vị trí cache chính thức.
6. Dọn các phiên bản cũ khi không còn được sử dụng.

## 6. Ghép và chuẩn hóa đường dẫn

### 6.1. Dùng path API thay vì nối chuỗi tùy tiện

Đường dẫn có quy tắc separator, root, drive, encoding và normalization riêng. Không nên ghép chuỗi bằng cách tự thêm dấu phân cách ở mọi nơi.

~~~text
Sai về ý tưởng:
  full = base + "/" + child

Tốt hơn:
  full = path_join(base, child)
~~~

Path API có thể xử lý separator và các trường hợp base đã kết thúc bằng dấu phân cách. Tuy nhiên, path join không tự xác minh child có nằm bên trong base hay không.

### 6.2. Normalize không đồng nghĩa kiểm tra an toàn

Chuẩn hóa đường dẫn có thể loại bỏ thành phần dấu chấm hoặc giải quyết một số thành phần đi lên thư mục cha, nhưng không tự giải quyết mọi vấn đề:

- Symbolic link có thể trỏ ra ngoài thư mục dự kiến.
- Mount point có thể làm thay đổi nơi đường dẫn đi tới.
- File có thể bị thay thế sau bước kiểm tra.
- Case sensitivity và Unicode normalization khác nhau giữa filesystem.
- Relative path có thể được phân giải dựa trên CWD thay đổi.

Nếu ứng dụng cần giới hạn truy cập trong một thư mục gốc, cần kiểm tra theo cơ chế an toàn của hệ điều hành, tốt nhất dựa trên handle và thao tác mở có ràng buộc thư mục gốc thay vì chỉ so sánh chuỗi.

### 6.3. Path traversal

**Path traversal** xảy ra khi dữ liệu đầu vào chứa thành phần đường dẫn khiến chương trình truy cập ra ngoài thư mục dự kiến, ví dụ thành phần hai dấu chấm hoặc biến thể được hệ thống phân giải tương đương.

Nếu tên tệp do người dùng cung cấp, không nên nối trực tiếp vào thư mục lưu trữ. Cần:

- Dùng ID hoặc tên đã ánh xạ thay vì nhận path tùy ý.
- Giới hạn ký tự và thành phần được phép.
- Dùng API resolve/open an toàn theo root directory.
- Kiểm tra symlink và race theo nền tảng.
- Không dựa riêng vào kiểm tra chuỗi trước khi mở.

### 6.4. Case sensitivity, separator và Unicode

Một số filesystem phân biệt chữ hoa/chữ thường, một số không. Separator đường dẫn cũng khác giữa môi trường. Tên có ký tự Unicode có thể có nhiều biểu diễn tương đương về mặt hiển thị nhưng khác chuỗi byte.

Ứng dụng đa nền tảng nên dùng API path và không giả định so sánh chuỗi đơn giản luôn phản ánh identity của file.

## 7. Cleanup khi chương trình kết thúc bình thường

### 7.1. Cleanup là gì?

**Cleanup** là quá trình đóng handle, flush dữ liệu cần thiết, xóa tệp trung gian, bỏ đăng ký sự kiện và giải phóng tài nguyên khi công việc hoặc chương trình kết thúc.

Một thứ tự khái niệm:

~~~text
Ngừng nhận công việc mới
        │
        ▼
Chờ hoặc hủy công việc đang chạy
        │
        ▼
Hoàn tất/flush dữ liệu cần giữ
        │
        ▼
Đóng stream và handle
        │
        ▼
Xóa tệp/thư mục tạm do phiên sở hữu
        │
        ▼
Ghi nhận trạng thái kết thúc
~~~

Trình tự thực tế phụ thuộc quan hệ giữa các tài nguyên. Ví dụ, phải đóng file handle trước khi xóa tệp trên một số hệ thống; hoặc cần chờ worker kết thúc trước khi dọn thư mục mà worker đang sử dụng.

### 7.2. Cleanup theo phạm vi

Không nên dồn mọi thao tác cleanup vào một hàm chạy khi tiến trình thoát. Tài nguyên nên được thu hồi ngay khi hết vòng đời gần nhất:

- Buffer tạm: sau khi xử lý xong dữ liệu.
- Tệp trung gian: sau khi kết quả cuối đã được tạo và xác minh.
- Thư mục phiên: khi mọi task con đã kết thúc.
- Kết nối: khi không còn công việc cần dùng.
- Tệp cache: theo chính sách eviction, không nhất thiết theo lúc chương trình thoát.

Cleanup theo phạm vi giúp giảm dung lượng tài nguyên đang giữ và dễ xác định owner.

### 7.3. Scope guard, finally và defer

Runtime hoặc ngôn ngữ có thể cung cấp cơ chế bảo đảm cleanup khi rời phạm vi:

~~~text
tạo_tệp_tạm()
đăng_ký_cleanup(xóa_tệp_tạm)

thực_hiện_công_việc()

khi rời phạm vi:
  đóng_handle()
  xóa_tệp_tạm()
~~~

Các tên cơ chế có thể là RAII, destructor, finally, defer hoặc cleanup guard. Ý tưởng chung là gắn tài nguyên với một phạm vi sở hữu để cleanup chạy trên đường thành công và lỗi.

### 7.4. Thứ tự cleanup phụ thuộc dependency

Nếu một worker đang ghi vào tệp, không thể dọn tệp trước khi worker dừng hoặc hoàn tất. Nếu một stream wrapper phụ thuộc handle nền, cần đóng wrapper theo thứ tự được API quy định. Nếu nhiều tài nguyên phụ thuộc nhau, cleanup thường diễn ra theo thứ tự ngược với quá trình tạo.

## 8. Cleanup khi chương trình kết thúc bất thường

### 8.1. Exit hook không phải bảo đảm tuyệt đối

Hàm cleanup khi thoát bình thường có thể không chạy khi:

- Tiến trình bị kill cưỡng bức.
- Máy mất điện hoặc hệ điều hành dừng đột ngột.
- Runtime gặp lỗi nghiêm trọng.
- Tiến trình bị crash hoặc bị kết thúc bởi container supervisor.
- Người dùng tắt nguồn hoặc hệ thống reboot.

Vì vậy, không được dựa vào exit hook như cơ chế duy nhất để xóa tệp tạm hoặc giữ dữ liệu nhất quán.

### 8.2. Thiết kế để chịu được tệp sót

Một hệ thống tốt chấp nhận rằng tệp tạm có thể còn lại sau crash:

- Tạo thư mục riêng cho mỗi phiên/process.
- Ghi owner ID, timestamp, loại dữ liệu và version trong metadata khi cần.
- Dùng tên có namespace riêng của ứng dụng.
- Có chính sách dọn tệp cũ ở lần khởi động sau.
- Không xóa tệp chỉ vì tên trông giống tệp tạm.
- Bảo đảm việc dọn không ảnh hưởng phiên đang hoạt động.

### 8.3. Dọn stale files khi khởi động

Ứng dụng có thể kiểm tra thư mục tạm riêng của mình khi khởi động:

1. Tìm các thư mục phiên thuộc namespace ứng dụng.
2. Kiểm tra tuổi, owner marker và trạng thái phiên.
3. Xác minh không còn process/session hợp lệ sử dụng.
4. Chỉ dọn các phiên đã được xác định là stale.
5. Ghi log số lượng và kết quả cleanup.

Chỉ dựa vào PID trong tên tệp có thể không đủ vì PID có thể được tái sử dụng. Có thể cần process start time, lock file, lease, session ID ngẫu nhiên hoặc metadata khác để xác minh ownership.

### 8.4. Không xóa thư mục đang được dùng

Nếu nhiều instance chạy đồng thời, một instance có thể đang dùng tệp mà instance khác coi là cũ. Cleanup phải có cơ chế phân biệt owner và trạng thái hoạt động.

Một cách đơn giản là mỗi lần chạy tạo thư mục riêng với ID duy nhất và chỉ xóa thư mục của chính phiên đó khi kết thúc. Cleanup nền chỉ xử lý thư mục cũ khi có đủ bằng chứng phiên đã kết thúc.

## 9. Xóa tệp và thư mục tạm đúng cách

### 9.1. Xóa tệp không phải lúc nào cũng thành công

Thao tác xóa có thể thất bại vì:

- Handle còn mở hoặc file đang được sử dụng theo chính sách hệ điều hành.
- Thiếu quyền xóa trên tệp hoặc thư mục cha.
- Tệp đã bị xóa bởi thành phần khác.
- Đường dẫn không còn tồn tại hoặc đã bị thay thế.
- Thiết bị lưu trữ lỗi hoặc đang offline.

Cleanup nên có kết quả rõ ràng và log đủ ngữ cảnh để có thể điều tra.

### 9.2. Xóa thư mục đệ quy cần giới hạn phạm vi

Khi xóa toàn bộ thư mục phiên, chỉ xóa root đã được tạo và sở hữu bởi phiên đó. Không ghép một đường dẫn do bên ngoài kiểm soát vào lệnh xóa đệ quy mà không xác minh.

Nếu cây thư mục có symbolic link, cần biết API xóa link hay đi theo link. Một cleanup an toàn thường không đi theo symlink ra ngoài cây thư mục sở hữu.

### 9.3. Retry có giới hạn

Một số hệ thống có thể tạm thời từ chối xóa tệp vì handle còn mở hoặc antivirus/indexer đang truy cập. Retry có backoff và giới hạn số lần có thể hữu ích, nhưng không nên lặp vô hạn hoặc che giấu lỗi quyền truy cập vĩnh viễn.

### 9.4. Secure deletion không được bảo đảm bằng unlink

Xóa entry tệp thường chỉ loại bỏ tên khỏi filesystem hoặc đánh dấu block có thể tái sử dụng. Dữ liệu có thể còn trong journal, snapshot, backup, copy-on-write layer, SSD remapping hoặc bản sao khác.

Nếu cần bảo vệ dữ liệu nhạy cảm, nên giảm dữ liệu nhạy cảm được ghi ra đĩa, dùng mã hóa với quản lý khóa phù hợp và có chính sách retention. Không nên hứa rằng ghi đè hoặc xóa tệp một lần sẽ xóa vật lý mọi bản sao.

## 10. Ghi tệp tạm rồi thay thế tệp chính

### 10.1. Vì sao không ghi trực tiếp tệp chính?

Nếu chương trình ghi đè tệp cấu hình hoặc dữ liệu chính rồi crash giữa chừng, tệp có thể bị cắt cụt hoặc chứa nội dung chỉ mới ghi một phần.

Một mẫu an toàn hơn là ghi vào tệp tạm, xác minh, sau đó thay thế tệp chính bằng thao tác rename/replace phù hợp:

~~~text
Tạo temp file cạnh tệp đích
          │
          ▼
Ghi toàn bộ nội dung mới
          │
          ▼
Flush / đồng bộ theo yêu cầu
          │
          ▼
Đóng và xác minh tệp tạm
          │
          ▼
Rename/replace temp thành tệp chính
          │
          ▼
Dọn phần còn lại nếu thất bại
~~~

### 10.2. Vì sao nên đặt temp cùng filesystem?

Rename có tính nguyên tử trong một số điều kiện khi nguồn và đích nằm trên cùng filesystem và dùng API hỗ trợ. Nếu tệp tạm nằm ở volume khác, thao tác có thể không thực hiện được bằng rename nguyên tử; hệ thống có thể phải copy rồi xóa.

Vì vậy, khi cần thay thế nguyên tử, thường tạo tệp tạm trong cùng thư mục hoặc cùng filesystem với tệp đích.

### 10.3. Atomicity và durability là hai bảo đảm khác nhau

- **Atomicity:** người đọc quan sát tên tệp trỏ đến bản cũ hoặc bản mới, không thấy trạng thái thay thế dở dang theo hợp đồng rename.
- **Durability:** dữ liệu và thay đổi tên tệp vẫn tồn tại sau crash/mất điện theo mức bảo đảm của hệ thống lưu trữ.

Rename nguyên tử không tự đảm bảo dữ liệu đã bền vững. Nếu cần durability cao, có thể phải đồng bộ nội dung tệp và metadata thư mục theo API của hệ điều hành/filesystem.

### 10.4. Nhiều writer cùng cập nhật

Nếu hai tiến trình cùng tạo bản mới rồi thay thế cùng một tệp, tiến trình ghi sau có thể ghi đè kết quả của tiến trình trước. Atomic replace tránh trạng thái tệp dở dang nhưng không giải quyết xung đột nghiệp vụ.

Nếu cần tránh lost update, hãy dùng lock, version check, compare-and-swap theo metadata, transaction hoặc giao thức ghi có kiểm soát.

## 11. Đường dẫn và môi trường triển khai

### 11.1. Chạy từ terminal, service, container và test runner

Ứng dụng có thể được khởi chạy từ nhiều môi trường:

- Terminal có CWD do người dùng chọn.
- Service manager có working directory riêng.
- Container có filesystem namespace và mount riêng.
- Test runner có thể dùng thư mục tạm riêng.
- Ứng dụng desktop có thể được mở từ shortcut.

Vì vậy, đường dẫn tương đối dựa trên CWD có thể thay đổi giữa các môi trường. Tài nguyên đi kèm ứng dụng nên được tìm từ application/resource root theo API, còn dữ liệu do người dùng tạo nên đặt ở user data/cache/temp directory phù hợp.

### 11.2. Environment variables

Một số môi trường dùng biến môi trường để chỉ thư mục temp, home hoặc vị trí dữ liệu. Chúng hữu ích khi cấu hình, nhưng cần xem API runtime có quy tắc ưu tiên và kiểm tra hợp lệ riêng hay không.

Không nên tin tuyệt đối giá trị đường dẫn từ environment nếu ứng dụng chạy trong môi trường có đầu vào không đáng tin. Kiểm tra quyền, loại đường dẫn và phạm vi trước khi sử dụng.

### 11.3. Container và sandbox

Trong container hoặc sandbox:

- Thư mục temp có thể nằm trên filesystem tạm hoặc mount riêng.
- Dung lượng có thể bị quota giới hạn.
- Dữ liệu có thể biến mất khi container bị thay thế.
- Một số đường dẫn host không nhìn thấy từ bên trong.
- Quyền truy cập có thể bị giới hạn theo namespace hoặc policy.

Ứng dụng nên coi các thư mục đã được runtime/container cấp là hợp đồng, không giả định có thể ghi ở mọi nơi.

## 12. Tệp tạm và bảo vệ dữ liệu nhạy cảm

### 12.1. Giảm dữ liệu nhạy cảm trên đĩa

Nếu chỉ cần xử lý trong thời gian ngắn, cân nhắc dùng memory buffer hoặc stream thay vì tạo tệp. Tuy nhiên, dữ liệu trong RAM cũng có thể được swap, dump hoặc ghi vào crash report tùy môi trường.

Nếu phải ghi ra đĩa:

- Giới hạn quyền đọc.
- Chỉ lưu phần dữ liệu cần thiết.
- Xóa sớm khi không còn dùng.
- Tránh ghi secret vào tên tệp hoặc log.
- Cân nhắc mã hóa trước khi lưu.
- Quản lý khóa mã hóa tách biệt với tệp dữ liệu.

### 12.2. Temporary file có thể bị backup hoặc snapshot

Không nên giả định thư mục temp không được backup, snapshot hoặc thu thập. Chính sách của hệ thống, container platform hoặc công cụ quản trị có thể khác nhau.

Nếu dữ liệu nhạy cảm có yêu cầu retention, cần xem toàn bộ đường đi của dữ liệu: temp, cache, log, backup, snapshot, crash dump và bản sao trong hệ thống khác.

### 12.3. Cleanup và quyền riêng tư

Cleanup nhanh làm giảm thời gian dữ liệu tồn tại nhưng không bảo đảm mọi bản sao đã biến mất. Với yêu cầu xóa dữ liệu theo chính sách, cần một thiết kế lưu trữ và mã hóa phù hợp thay vì chỉ gọi delete.

## 13. Ví dụ tổng hợp: tải và cài đặt một resource

Giả sử ứng dụng tải một gói resource, kiểm tra tính toàn vẹn rồi thay thế phiên bản cache hiện tại:

~~~text
cache_root = lấy_user_cache_directory()
temp_root = lấy_temp_directory()

session_dir = tạo_thư_mục_phiên_riêng(temp_root)
download_file = tạo_tệp_tạm_độc_quyền(session_dir)

thử:
    tải_dữ_liệu(download_file)
    flush_và_đóng(download_file)

    nếu hash(download_file) không khớp:
        báo_lỗi

    staged_file = tạo_tệp_tạm_cạnh(cache_root)
    sao_chép_và_xác_minh(download_file, staged_file)

    đồng_bộ_nếu_cần(staged_file)
    atomic_replace(staged_file, cache_file)

cuối_cùng:
    đóng_handle_còn_mở()
    xóa_thư_mục_phiên(session_dir)
~~~

Đây là mã giả mô tả quy trình. Trong triển khai thực tế, cần kiểm tra lỗi của từng bước, bảo đảm tệp tạm cạnh cache nằm trên cùng filesystem với đích nếu yêu cầu atomic replace, và dùng API bảo vệ đường dẫn theo nền tảng.

### 13.1. Nếu chương trình crash giữa lúc tải?

Thư mục phiên có thể còn lại. Lần chạy sau có thể nhận diện nó là stale theo owner marker và tuổi, sau đó dọn nếu chắc chắn không có phiên đang hoạt động.

### 13.2. Nếu hash không khớp?

Không đưa tệp vào cache chính thức. Xóa hoặc cách ly tệp tạm, ghi nhận lỗi và có thể thử tải lại theo chính sách giới hạn.

### 13.3. Nếu atomic replace thất bại?

Giữ bản cache cũ nếu có thể, ghi log lỗi, dọn staged file khi an toàn và không báo cập nhật thành công. Không xóa bản cũ trước khi bản mới đã được xác minh và thay thế thành công.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Hardcode thư mục temp | Không có quyền hoặc không tồn tại trên môi trường khác | Dùng API lấy temp directory |
| Tự chọn tên rồi kiểm tra trước khi tạo | Race condition/TOCTOU | Dùng API tạo độc quyền |
| Đặt dữ liệu người dùng trong temp | Dữ liệu có thể bị hệ thống dọn | Dùng user data directory |
| Dùng relative path mà không xác định base | Tìm nhầm tệp khi CWD thay đổi | Chọn base directory rõ ràng |
| Giả định resource đóng gói là file vật lý | API mở file không truy cập được resource | Dùng resource loader/stream API |
| Ghi vào thư mục cài đặt | Lỗi quyền hoặc mất dữ liệu khi cập nhật | Dùng data/cache/temp directory |
| Chỉ cleanup ở exit hook | Tệp sót sau crash hoặc kill | Startup cleanup có ownership/age check |
| Xóa toàn bộ thư mục temp chung | Xóa nhầm dữ liệu của tiến trình khác | Chỉ dọn namespace/thư mục phiên sở hữu |
| Dựa vào PID duy nhất để nhận diện phiên cũ | PID có thể được tái sử dụng | Dùng session ID và metadata bổ sung |
| Ghép path từ input không tin cậy | Path traversal hoặc truy cập ngoài root | Path API và open an toàn theo root |
| Rename qua filesystem khác nhưng kỳ vọng atomic | Copy/delete hoặc thất bại | Tạo temp cùng filesystem với đích |
| Nhầm atomic replace với durability | Mất dữ liệu sau crash/power loss | Đồng bộ dữ liệu và metadata theo yêu cầu |
| Bỏ qua lỗi flush/close | Không phát hiện lỗi ghi muộn | Kiểm tra mọi bước hoàn tất |
| Cho nhiều instance ghi cùng cache mà không phối hợp | Lost update hoặc bản cũ ghi đè bản mới | Lock/version check/transaction |
| Cho rằng delete là secure erase | Dữ liệu có thể còn trong snapshot/backup/SSD | Giảm lưu, mã hóa và quản lý retention |

## 15. Quy trình quản lý tệp tạm và resource path

1. **Phân loại dữ liệu.** Tạm, cache, dữ liệu người dùng, cấu hình hay resource đóng gói?
2. **Chọn base directory.** Temp, user data, cache, application/resource root hay CWD?
3. **Xác định owner.** Thành phần nào tạo, dùng, đóng và xóa tệp?
4. **Tạo an toàn.** Dùng API tạo độc quyền, quyền truy cập tối thiểu và tên duy nhất.
5. **Giới hạn phạm vi.** Mỗi phiên có thư mục riêng; không dọn dữ liệu ngoài phạm vi sở hữu.
6. **Dùng path API.** Không nối chuỗi tùy tiện hoặc tin path đầu vào.
7. **Quản lý trạng thái.** Xử lý partial write, flush, close và lỗi.
8. **Dọn theo phạm vi.** Thu hồi tệp ngay khi hết dùng, không chờ toàn bộ tiến trình thoát.
9. **Chịu được crash.** Có thể nhận diện và dọn stale files ở lần khởi động sau.
10. **Kiểm soát nhiều instance.** Không xóa hoặc ghi đè tệp của phiên khác.
11. **Đáp ứng yêu cầu bảo mật.** Hạn chế dữ liệu nhạy cảm, quyền truy cập, retention và backup.
12. **Phân biệt atomicity với durability.** Dùng cơ chế đồng bộ phù hợp nếu dữ liệu phải sống qua sự cố.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Tệp tạm khác cache ở điểm nào?

**Trả lời:** Tệp tạm thường phục vụ một thao tác hoặc phiên ngắn; cache giữ dữ liệu có thể tái tạo để tăng tốc và có thể tồn tại lâu hơn theo chính sách eviction.

**Câu 2.** Vì sao nên dùng API lấy thư mục temp của runtime/hệ điều hành?

**Trả lời:** Vì vị trí phù hợp phụ thuộc môi trường, tài khoản, quyền, container và chính sách quản trị; hardcode một đường dẫn có thể không tồn tại hoặc không ghi được.

**Câu 3.** Vì sao không nên kiểm tra tên chưa tồn tại rồi mới tạo tệp?

**Trả lời:** Một tiến trình khác có thể tạo hoặc thay thế entry giữa hai bước. Tạo độc quyền trong một thao tác giúp tránh race condition kiểu TOCTOU.

**Câu 4.** Relative path thường được phân giải dựa trên đâu?

**Trả lời:** Thường là current working directory, trừ khi API hoặc ứng dụng chọn một base directory khác một cách rõ ràng.

**Câu 5.** Resource đóng gói có nhất thiết là một filesystem path không?

**Trả lời:** Không. Resource có thể nằm trong archive hoặc binary và chỉ truy cập qua resource ID, stream hoặc API của package/runtime.

**Câu 6.** Vì sao cleanup hook không đủ để bảo đảm tệp tạm luôn được xóa?

**Trả lời:** Hook có thể không chạy khi tiến trình bị kill, crash, hệ điều hành dừng hoặc mất điện. Cần thiết kế nhận diện và dọn tệp sót ở lần chạy sau.

**Câu 7.** Vì sao mỗi phiên nên có thư mục tạm riêng?

**Trả lời:** Để xác định ownership, tránh va chạm tên, dọn đúng phạm vi và không xóa nhầm dữ liệu của tiến trình khác.

**Câu 8.** Rename tệp tạm sang tệp chính có luôn bảo đảm durability không?

**Trả lời:** Không. Atomicity của rename và durability sau crash/mất điện là hai bảo đảm khác nhau; có thể cần đồng bộ nội dung và metadata theo nền tảng.

**Câu 9.** Vì sao PID không đủ để xác định tệp thuộc một tiến trình còn sống?

**Trả lời:** PID có thể được hệ điều hành tái sử dụng sau khi tiến trình kết thúc. Cần thêm session ID, thời điểm khởi chạy, lease hoặc metadata xác minh khác.

**Câu 10.** Xóa tệp có bảo đảm dữ liệu nhạy cảm biến mất vật lý không?

**Trả lời:** Không. Dữ liệu có thể còn trong journal, snapshot, backup, copy-on-write layer hoặc vùng lưu trữ do SSD quản lý. Cần thiết kế giảm lưu, mã hóa và retention phù hợp.

## 17. Tóm lược tư duy

Tệp tạm phục vụ dữ liệu trung gian có vòng đời giới hạn; cache giữ dữ liệu có thể tái tạo; dữ liệu người dùng và resource đóng gói cần vị trí và chính sách riêng. Hãy chọn thư mục bằng API phù hợp với môi trường, tạo tệp bằng thao tác độc quyền, giới hạn quyền truy cập và gắn mỗi tệp với một owner/phiên rõ ràng.

Đường dẫn tương đối cần một base directory xác định; CWD có thể thay đổi theo cách khởi chạy. Resource path có thể là ID hoặc stream trong package chứ không nhất thiết là tệp vật lý. Dùng path/resource API thay vì nối chuỗi và kiểm tra chuỗi đơn thuần.

Cleanup nên diễn ra ngay khi tài nguyên hết vòng đời và được bảo đảm trên các đường thoát bình thường bằng cơ chế quản lý phạm vi. Vì crash hoặc kill có thể bỏ qua cleanup hook, ứng dụng cần chính sách dọn stale files an toàn khi khởi động. Khi ghi thay thế tệp chính, phân biệt atomicity với durability; khi lưu dữ liệu nhạy cảm, không coi thao tác delete là bảo đảm secure erase. Đây là nền tảng để quản lý tệp tạm, resource path và cleanup trong runtime của chương trình và phần mềm nói chung.
