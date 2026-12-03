# Cấp phát thất bại, hạn mức bộ nhớ và phản ứng của chương trình

## 1. Khi yêu cầu bộ nhớ không được đáp ứng

Trong lúc chạy, chương trình liên tục cần bộ nhớ để giữ dữ liệu, tạo đối tượng, mở rộng bộ đệm, xử lý yêu cầu hoặc nạp module. Phần lớn thời gian, các yêu cầu này được đáp ứng mà chương trình không cần quan tâm tới cách hệ điều hành và runtime quản lý trang nhớ ở bên dưới. Nhưng bộ nhớ là tài nguyên hữu hạn. Một yêu cầu cấp phát có thể thất bại vì không còn đủ tài nguyên, vượt hạn mức, không tìm được vùng phù hợp hoặc bị chính sách của môi trường từ chối.

Nếu chương trình không có cách phản ứng rõ ràng, lỗi cấp phát có thể biến thành lỗi dây chuyền: dữ liệu bị bỏ dở, tiến trình dừng đột ngột, hàng đợi tiếp tục tăng, các yêu cầu mới làm tình trạng nặng hơn hoặc hệ thống phải kết thúc một tiến trình để bảo vệ phần còn lại.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này trình bày cách nhìn tổng quát về thất bại cấp phát, hạn mức bộ nhớ và cách chương trình phản ứng. Chi tiết về API, ngoại lệ, mã lỗi và chính sách thu hồi phụ thuộc hệ điều hành, runtime, allocator và môi trường triển khai.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt yêu cầu cấp phát thất bại ngay với tình trạng thiếu bộ nhớ chỉ lộ ra khi trang được truy cập.
2. Giải thích các loại giới hạn bộ nhớ ở cấp tiến trình, container, job hoặc môi trường thực thi.
3. Nhận diện nguyên nhân như cạn bộ nhớ, phân mảnh, giới hạn quota, giữ dữ liệu quá lâu và tải tăng đột biến.
4. Thiết kế phản ứng phù hợp: giải phóng, thử lại có kiểm soát, giảm tải, suy giảm chức năng hoặc kết thúc an toàn.
5. Phân biệt tín hiệu bộ nhớ của tiến trình với mức dùng bộ nhớ của runtime và hệ thống.
6. Kiểm thử hành vi khi cấp phát thất bại và phòng ngừa việc tiêu thụ bộ nhớ không giới hạn.

## 2. Cấp phát bộ nhớ là một chuỗi nhiều lớp

Khi chương trình yêu cầu một vùng nhớ, yêu cầu có thể đi qua allocator của ứng dụng, allocator của runtime hoặc thư viện, rồi tới cơ chế quản lý bộ nhớ của hệ điều hành. Không phải mỗi lần tạo một đối tượng đều tạo một yêu cầu trực tiếp tới hệ điều hành.

Một mô hình khái niệm:

~~~text
Chương trình / ứng dụng
        |
        | yêu cầu vùng nhớ
        v
Allocator của ứng dụng hoặc runtime
        |
        | dùng khối có sẵn?
        +---------------------> Có: trả vùng phù hợp
        |
        v
Yêu cầu thêm vùng từ hệ điều hành
        |
        v
Quản lý địa chỉ ảo, trang và hạn mức
        |
        +---- được đáp ứng ----> Cung cấp vùng nhớ
        |
        +---- bị từ chối ------> Báo lỗi / ngoại lệ / trạng thái thất bại
~~~

Allocator có thể giữ các vùng lớn rồi chia nhỏ thành nhiều khối cho ứng dụng. Khi ứng dụng giải phóng một khối, allocator có thể đưa khối đó vào danh sách tái sử dụng mà chưa trả trang cho hệ điều hành. Vì vậy, cần phân biệt:

- **Cấp phát ở cấp ứng dụng:** yêu cầu một khối có thể dùng theo hợp đồng allocator.
- **Mở rộng vùng quản lý của allocator:** lấy thêm không gian địa chỉ hoặc trang từ hệ thống.
- **Cam kết hoặc cấp trang vật lý:** hệ điều hành bảo đảm hoặc cung cấp tài nguyên theo cơ chế nền tảng.
- **Truy cập thực tế:** chương trình đọc/ghi vào các trang, có thể kích hoạt page fault hoặc cơ chế cấp phát trễ.

Một yêu cầu cấp phát thành công ở lớp ứng dụng không nhất thiết chứng minh mọi trang đã nằm sẵn trong RAM vật lý.

## 3. Thế nào là cấp phát thất bại?

**Cấp phát thất bại** là tình huống yêu cầu bộ nhớ không được đáp ứng theo hợp đồng của thao tác. Hình thức báo lỗi phụ thuộc API và runtime:

- API trả về giá trị báo thất bại hoặc tham chiếu rỗng.
- Runtime phát sinh ngoại lệ hoặc điều kiện lỗi.
- Allocator gọi một chính sách xử lý lỗi được cấu hình.
- Hệ điều hành từ chối yêu cầu mở rộng hoặc cấp trang.
- Tiến trình bị hệ thống kết thúc khi vượt giới hạn hoặc không thể tiếp tục an toàn.

Không phải mọi hệ thống đều cho phép ứng dụng nhận được một kết quả lỗi có thể xử lý. Có runtime được cấu hình để dừng tiến trình khi không thể cấp phát; có API cho phép kiểm tra và xử lý thất bại; có môi trường chỉ phát hiện tình trạng thiếu bộ nhớ ở thao tác truy cập trang sau đó.

### 3.1. Thất bại đồng bộ

Thất bại đồng bộ được báo ngay tại thao tác yêu cầu cấp phát hoặc tại một điểm kiểm tra gần đó. Chương trình có thể nhận biết thao tác vừa rồi không thành công và chọn một nhánh xử lý:

~~~text
buffer = allocateMemory(requiredSize)

if buffer is unavailable:
    reportAllocationFailure()
    return RESOURCE_EXHAUSTED

initialize(buffer)
continueWork()
~~~

Đây là mã giả. Tên trạng thái và cách biểu diễn thất bại chỉ mang tính minh họa.

### 3.2. Thất bại trễ khi truy cập bộ nhớ

Một số hệ thống dùng cơ chế cấp phát trễ hoặc overcommit. Yêu cầu dành trước một vùng địa chỉ có thể thành công, nhưng khi chương trình thực sự chạm tới các trang, hệ thống mới cần cung cấp tài nguyên tương ứng. Nếu không thể đáp ứng, lỗi có thể xảy ra ở lần truy cập sau đó.

~~~text
region = reserveLargeRegion(size)  # có thể thành công

for each page in region:
    writeTo(page)                  # có thể phát sinh lỗi khi cấp trang
~~~

Vì vậy, **cấp phát thành công không phải lúc nào cũng là bảo đảm rằng toàn bộ dung lượng đã được đưa vào RAM hoặc đã được cam kết theo cách ứng dụng mong đợi**. Cần hiểu chính sách của hệ điều hành và API đang dùng.

### 3.3. Tiến trình có thể bị kết thúc trước khi tự xử lý lỗi

Nếu hệ điều hành hoặc bộ giám sát phát hiện vượt giới hạn bộ nhớ nghiêm trọng, nó có thể chọn kết thúc một tiến trình. Trong trường hợp này, mã ứng dụng có thể không có cơ hội bắt lỗi, ghi log hoặc chạy cleanup.

Do đó, chiến lược bộ nhớ phải bao gồm cả:

- Xử lý lỗi mà ứng dụng có thể quan sát.
- Giới hạn và giám sát ở cấp môi trường.
- Thiết kế dữ liệu và công việc để có thể khôi phục khi tiến trình bị dừng đột ngột.

## 4. Hạn mức bộ nhớ đến từ đâu?

Một máy có thể còn RAM nhưng một tiến trình vẫn không được phép sử dụng thêm. Lý do là bộ nhớ thường chịu nhiều giới hạn đồng thời:

| Phạm vi giới hạn | Ví dụ | Ai hoặc thành phần nào áp dụng? |
| --- | --- | --- |
| **Không gian địa chỉ** | Tiến trình không còn vùng địa chỉ phù hợp hoặc bị giới hạn bởi kiến trúc | Kiến trúc, hệ điều hành và loader |
| **Giới hạn tiến trình** | Hạn mức commit, giới hạn working set hoặc giới hạn tài nguyên theo tiến trình | Hệ điều hành/chính sách hệ thống |
| **Giới hạn người dùng hoặc nhóm** | Tổng tài nguyên của một tài khoản hoặc nhóm tiến trình | Hệ điều hành hoặc bộ quản lý tài nguyên |
| **Container/cgroup** | Bộ nhớ tối đa cho nhóm tiến trình trong container | Runtime container và hệ điều hành |
| **Job/process group** | Hạn mức bộ nhớ hoặc chính sách cho một nhóm tiến trình | Bộ quản lý job hoặc cơ chế nền tảng |
| **Runtime/VM** | Heap tối đa, giới hạn vùng nhớ, quota đối tượng hoặc ngân sách bộ nhớ | Máy ảo hoặc runtime |
| **Ứng dụng** | Giới hạn cache, số yêu cầu đồng thời, kích thước tải lên | Logic và cấu hình ứng dụng |
| **Dịch vụ bên ngoài** | Hạn mức bộ nhớ hoặc quota tài nguyên được cấp qua API | Dịch vụ hoặc nền tảng cung cấp |

Các giới hạn có thể được áp dụng đồng thời. Ví dụ, container có giới hạn bộ nhớ tổng; bên trong container, runtime còn đặt heap tối đa; ứng dụng tiếp tục giới hạn số yêu cầu đồng thời. Một yêu cầu cấp phát có thể thất bại khi chạm bất kỳ giới hạn nào trong số đó.

### 4.1. Giới hạn địa chỉ khác giới hạn RAM

Một tiến trình 32 bit có thể bị giới hạn không gian địa chỉ ảo nhỏ hơn nhiều so với máy có RAM lớn. Ngược lại, một tiến trình 64 bit có không gian địa chỉ rất rộng nhưng vẫn có thể bị giới hạn bởi quota, commit, container hoặc chính sách runtime.

Không nên suy luận “máy còn RAM” đồng nghĩa “tiến trình có thể cấp phát thêm”. Cần xác định lớp giới hạn thực sự đang tác động.

### 4.2. Giới hạn heap của runtime

Một máy ảo có thể đặt giới hạn dung lượng heap để kiểm soát lượng bộ nhớ mà đối tượng của chương trình được phép sử dụng. Giới hạn heap không nhất thiết bằng tổng bộ nhớ tiến trình:

- Runtime và thư viện native cũng cần bộ nhớ.
- Stack của các luồng có thể nằm ngoài heap đối tượng.
- Bộ đệm I/O, mã JIT, metadata và vùng ánh xạ có thể được tính ở nơi khác.
- Một số bộ nhớ native được cấp phát ngoài bộ quản lý heap của VM.

Vì vậy, tiến trình có thể bị hệ điều hành kết thúc dù heap chưa đạt giới hạn cấu hình, hoặc heap có thể báo hết chỗ trong khi máy vẫn còn RAM.

### 4.3. Hạn mức container và nhóm tiến trình

Trong môi trường triển khai có container hoặc job, giới hạn thường áp dụng cho **tổng mức sử dụng của nhóm**, có thể bao gồm nhiều tiến trình con. Một tiến trình riêng lẻ nhìn thấy rằng nó chưa dùng nhiều bộ nhớ, nhưng tổng của các tiến trình trong nhóm đã chạm quota.

Khi điều tra, cần quan sát cả mức dùng của tiến trình chính, tiến trình con và nhóm/container. Không chỉ nhìn một PID rồi kết luận nguyên nhân.

## 5. Những nguyên nhân thường khiến cấp phát thất bại

| Nguyên nhân | Cơ chế | Dấu hiệu có thể gặp |
| --- | --- | --- |
| **Cạn bộ nhớ khả dụng** | Hệ thống hoặc runtime không thể đáp ứng thêm yêu cầu | Lỗi cấp phát, page fault không phục hồi hoặc tiến trình bị kết thúc |
| **Vượt hạn mức** | Yêu cầu hoặc tổng mức dùng vượt quota | Thất bại dù máy chủ vẫn còn tài nguyên ở nơi khác |
| **Không gian địa chỉ bị phân mảnh** | Không tìm được vùng phù hợp với yêu cầu liên tục | Yêu cầu vùng lớn thất bại dù tổng vùng trống có vẻ đủ |
| **Giữ dữ liệu quá lâu** | Đối tượng, cache hoặc tham chiếu không được giải phóng | Mức dùng tăng theo thời gian |
| **Tải tăng đột biến** | Nhiều yêu cầu cùng tạo buffer, đối tượng hoặc tác vụ | Bộ nhớ tăng nhanh theo số yêu cầu đồng thời |
| **Tính kích thước sai** | Phép cộng/nhân kích thước tràn hoặc đơn vị không thống nhất | Cấp phát quá nhỏ, quá lớn hoặc bị từ chối |
| **Đầu vào không giới hạn** | Dữ liệu lớn hơn dự kiến hoặc bị gửi lặp | Bộ nhớ bị tiêu thụ bởi một yêu cầu hoặc nhóm yêu cầu |
| **Phân mảnh allocator** | Các khối trống không phù hợp kích thước yêu cầu | Cấp phát khối lớn thất bại dù tổng dung lượng trống đáng kể |
| **Giới hạn nội bộ runtime** | Heap, pool hoặc arena đã chạm ngưỡng | Runtime báo hết tài nguyên dù hệ điều hành chưa cạn |
| **Lỗi quyền hoặc chính sách** | Môi trường không cho phép mở rộng hoặc ánh xạ vùng | Yêu cầu bị từ chối bởi hệ thống |

### 5.1. Memory leak và bộ nhớ tăng có chủ đích

**Memory leak** xảy ra khi bộ nhớ không còn cần thiết nhưng vẫn bị giữ hoặc không được thu hồi. Tuy nhiên, bộ nhớ tăng không phải lúc nào cũng là leak:

- Cache có thể tăng tới một giới hạn rồi tái sử dụng.
- Allocator có thể giữ vùng trống để phục vụ lần cấp phát sau.
- Runtime có thể tăng heap để giảm số lần thu gom.
- Hàng đợi có thể tăng vì tốc độ nhận dữ liệu cao hơn tốc độ xử lý.

Muốn xác định leak, cần theo dõi xu hướng, đối tượng còn được tham chiếu, số lượng cấp phát và mức tăng theo cùng một tải. Một ảnh chụp bộ nhớ tại một thời điểm thường không đủ.

### 5.2. Phân mảnh bộ nhớ

Phân mảnh có thể khiến yêu cầu lớn thất bại dù tổng dung lượng trống cộng lại có vẻ đủ. Điều này đặc biệt quan trọng với allocator cần một vùng liên tục hoặc cấu trúc dữ liệu có yêu cầu căn chỉnh cụ thể.

Các biện pháp như pool, arena, size class, tái sử dụng khối cùng kích thước hoặc chia nhỏ yêu cầu có thể giảm phân mảnh. Tuy nhiên, chúng không loại bỏ giới hạn tổng bộ nhớ.

### 5.3. Tải đồng thời và khuếch đại bộ nhớ

Một yêu cầu có thể cần nhiều bản sao dữ liệu tạm: byte đầu vào, biểu diễn đã giải mã, cấu trúc xử lý, kết quả trung gian và bộ đệm đầu ra. Nếu mỗi yêu cầu đồng thời tạo các bản sao này, mức dùng bộ nhớ có thể tăng theo:

\[
M_{\text{total}} \approx M_{\text{base}} +
N_{\text{active}} \times M_{\text{per-request}}
\]

Đây là mô hình ước lượng đơn giản. Nó giúp thấy rằng giới hạn số yêu cầu đang xử lý có thể quan trọng ngang với tối ưu dung lượng của từng đối tượng.

## 6. Hạn mức không chỉ là con số cấu hình

Một giới hạn bộ nhớ hữu ích cần đi cùng với cách đo và phạm vi đo. Cùng một con số có thể mang ý nghĩa khác nhau tùy công cụ:

- **Virtual size:** phạm vi địa chỉ ảo đã dùng hoặc dành trước.
- **RSS/working set:** lượng trang đang cư trú trong RAM theo định nghĩa nền tảng.
- **Committed memory:** lượng bộ nhớ hệ thống đã cam kết hoặc bảo đảm theo cơ chế cụ thể.
- **Heap used:** lượng bộ nhớ runtime/allocator xem là đang được sử dụng.
- **Heap committed/reserved:** vùng heap đã dành hoặc đã nhận từ hệ thống.
- **Native memory:** bộ nhớ ngoài heap do runtime, thư viện hoặc ứng dụng cấp phát.
- **Container/job usage:** tổng mức dùng được tính cho nhóm tiến trình theo chính sách.

Không được cộng các chỉ số có phạm vi chồng lấp rồi coi kết quả là tổng bộ nhớ thực. Ví dụ heap used thường là một phần của bộ nhớ tiến trình; cộng nó với RSS có thể đếm trùng.

### 6.1. Hạn mức mềm và hạn mức cứng

Một số môi trường có thể phân biệt:

- **Hạn mức mềm:** ngưỡng cảnh báo, khuyến nghị hoặc mức mà hệ thống bắt đầu gây áp lực thu hồi.
- **Hạn mức cứng:** ngưỡng vượt qua có thể khiến yêu cầu cấp phát bị từ chối hoặc tiến trình bị kết thúc.

Tên gọi và hành vi cụ thể phụ thuộc nền tảng. Không nên giả định mọi hệ điều hành đều có đúng hai ngưỡng hoặc cùng chính sách khi chạm ngưỡng.

### 6.2. Dành trước một phần ngân sách cho hoạt động thiết yếu

Một ứng dụng có thể đặt ngân sách nội bộ thấp hơn hạn mức hệ thống để chừa không gian cho:

- Stack và hoạt động của các luồng.
- Log và chẩn đoán.
- Cleanup và xử lý kết thúc.
- Runtime, thư viện và vùng native.
- Các yêu cầu thiết yếu cần hoàn tất khi tải tăng.

Khoảng dự phòng này cần được đo bằng tải thực tế và giới hạn triển khai. Không nên đặt một tỷ lệ tùy tiện rồi xem như bảo đảm cho mọi môi trường.

## 7. Phản ứng đầu tiên khi cấp phát thất bại

Khi một yêu cầu cấp phát thất bại, phản ứng phải phụ thuộc vào **vai trò của vùng nhớ đó** và **trạng thái công việc hiện tại**.

Một trình tự tổng quát:

~~~text
Yêu cầu cấp phát
       |
       v
Được đáp ứng?
   | Có                    | Không
   v                       v
Tiếp tục công việc     Phân loại lỗi
                           |
                           v
                   Có thể giải phóng
                   tài nguyên không cần?
                      | Có       | Không
                      v          v
                  Thu hồi      Xác định mức
                  an toàn      độ thiết yếu
                      |          |
                      v          v
                  Thử lại có   Suy giảm chức năng,
                  giới hạn     từ chối tải hoặc
                              kết thúc an toàn
~~~

Các nguyên tắc quan trọng:

1. **Không sử dụng vùng nhớ chưa được cấp phát thành công.**
2. **Không tiếp tục với trạng thái dữ liệu dở dang** nếu chương trình không thể chứng minh trạng thái đó hợp lệ.
3. **Giải phóng tài nguyên không còn cần thiết** nếu thao tác giải phóng không làm hỏng dữ liệu đang dùng.
4. **Chỉ thử lại khi có lý do hợp lý**, và phải có giới hạn.
5. **Bảo toàn khả năng báo lỗi và kết thúc có kiểm soát** nếu còn đủ tài nguyên.

## 8. Thu hồi bộ nhớ và giải phóng tài nguyên có thể tái sử dụng

Một số phản ứng có thể giúp giảm áp lực bộ nhớ:

- Giải phóng buffer tạm sau khi xử lý.
- Loại bỏ cache có thể tái tạo.
- Thu nhỏ hoặc xả hàng đợi theo chính sách.
- Đóng tài nguyên và hủy đối tượng không còn được dùng.
- Hoàn tất hoặc hủy tác vụ không còn cần thiết.
- Trả vùng nhớ về allocator hoặc runtime để tái sử dụng.

Tuy nhiên, **giải phóng ở ứng dụng không bảo đảm RSS giảm ngay**. Allocator có thể giữ trang để tái sử dụng; runtime có thể giữ heap đã cam kết; hệ điều hành có thể chưa thu hồi trang. Mục tiêu trước mắt thường là tạo khả năng tái sử dụng bộ nhớ trong tiến trình và ngăn mức dùng tiếp tục tăng.

### 8.1. Không giải phóng dữ liệu đang được tham chiếu

Khi có nhiều luồng hoặc tác vụ, vùng nhớ có thể đang được sử dụng ở một nơi khác. Thu hồi thiếu đồng bộ có thể tạo use-after-free, race condition hoặc lỗi dữ liệu nghiêm trọng hơn lỗi cấp phát ban đầu.

Cần biết ai sở hữu vùng nhớ, ai còn tham chiếu và thời điểm an toàn để giải phóng. Có thể dùng ownership, reference counting, khóa, cơ chế epoch hoặc garbage collection tùy mô hình runtime.

### 8.2. Cleanup cũng cần bộ nhớ

Một sai lầm là giả định khi thiếu bộ nhớ, chương trình vẫn có thể cấp phát thêm để tạo thông báo lỗi, dựng stack trace hoặc xây dựng đối tượng cleanup. Trong tình huống cạn bộ nhớ nghiêm trọng, chính đường xử lý lỗi có thể thất bại.

Với thành phần quan trọng, có thể chuẩn bị trước một vùng dự phòng nhỏ hoặc dùng đường xử lý lỗi ít cấp phát. Dự phòng này cần được giữ có chủ đích và giải phóng đúng lúc để chương trình có thể thực hiện thao tác tối thiểu như ghi mã lỗi, đóng tài nguyên và dừng nhận công việc.

## 9. Khi nào nên thử lại?

Thử lại có thể hữu ích nếu thất bại là tạm thời và có khả năng điều kiện sẽ thay đổi. Nhưng **thiếu bộ nhớ thường không tự biến mất chỉ vì đợi một khoảng thời gian ngắn**.

| Trường hợp | Thử lại có phù hợp không? | Điều kiện |
| --- | --- | --- |
| Allocator vừa giải phóng được khối đủ lớn | Có thể | Xác nhận vùng đã được trả về danh sách có thể tái sử dụng. |
| Runtime vừa hoàn tất một chu kỳ thu gom | Có thể | Chỉ thử lại có giới hạn và đánh giá áp lực còn lại. |
| Một tác vụ khác sắp giải phóng tài nguyên | Có thể | Có cơ chế chờ sự kiện hoặc deadline rõ ràng. |
| Đầu vào vượt giới hạn cho phép | Không | Cần từ chối hoặc xử lý theo cách chia nhỏ hợp lệ. |
| Container đã chạm hạn mức cứng | Thường không | Cần giảm mức dùng hoặc thay đổi cấu hình/quy mô ở lớp vận hành. |
| Tính toán kích thước bị tràn | Không | Sửa lỗi tính toán và kiểm tra miền trước cấp phát. |
| Phân mảnh không thể khắc phục bằng allocator hiện tại | Không nên lặp vô hạn | Thay đổi chiến lược cấp phát hoặc kích thước yêu cầu. |

### 9.1. Thử lại có giới hạn

Nếu có cơ sở để thử lại, hãy xác định:

- Số lần thử tối đa.
- Tổng thời gian chờ.
- Điều kiện nào cho phép thử lại.
- Tài nguyên nào được giải phóng trước lần thử kế tiếp.
- Điều gì xảy ra khi mọi lần thử đều thất bại.

Không nên dùng vòng lặp vô hạn để gọi lại cùng một yêu cầu cấp phát. Cách đó có thể khiến tiến trình tiêu tốn CPU và làm hệ thống khó phục hồi hơn.

### 9.2. Thu gom rác không phải nút cứu hộ chung

Trong runtime có garbage collector, một chu kỳ thu gom có thể giải phóng đối tượng không còn được tham chiếu. Tuy nhiên:

- Đối tượng còn được tham chiếu sẽ không được thu hồi chỉ vì chương trình thiếu bộ nhớ.
- GC có thể cần thêm thời gian và tài nguyên để chạy.
- Bộ nhớ native ngoài heap có thể không được GC quản lý trực tiếp.
- GC không tự giải phóng tài nguyên ngoài bộ nhớ nếu ứng dụng không quản lý đúng.

Vì vậy, yêu cầu GC rồi thử lại chỉ có ý nghĩa khi runtime hỗ trợ và có lý do tin rằng đối tượng không còn cần thiết sẽ được thu hồi.

## 10. Từ chối tải và backpressure

Khi bộ nhớ gần chạm ngưỡng, chương trình cần tránh nhận thêm công việc làm mức dùng tăng nhanh hơn khả năng xử lý. Cơ chế **backpressure** điều chỉnh tốc độ nhận theo khả năng tiêu thụ.

Một số cách áp dụng:

- Giới hạn số yêu cầu đồng thời.
- Giới hạn kích thước đầu vào và đầu ra.
- Dùng hàng đợi có dung lượng tối đa thay vì hàng đợi không giới hạn.
- Tạm ngừng nhận yêu cầu mới khi hàng đợi đầy.
- Trả trạng thái bận hoặc yêu cầu thử lại sau.
- Xử lý dữ liệu theo luồng thay vì tải toàn bộ vào RAM.
- Chuyển một phần công việc sang lưu trữ tạm khi phù hợp và có giới hạn.

Ví dụ:

~~~text
function acceptRequest(request):
    if request.size > MAX_REQUEST_SIZE:
        return REJECT_TOO_LARGE

    if activeRequests >= MAX_CONCURRENCY:
        return RETRY_LATER

    if memoryPressureIsHigh():
        return SERVICE_BUSY

    enqueueWithinBound(request)
    return ACCEPTED
~~~

Đây là mã giả minh họa. Hàm kiểm tra áp lực bộ nhớ phải dựa trên chỉ số và ngưỡng phù hợp với hệ thống; không nên giả định một phép đo duy nhất luôn phản ánh chính xác khả năng cấp phát tiếp theo.

### 10.1. Hàng đợi không giới hạn có thể biến chậm xử lý thành cạn bộ nhớ

Nếu tốc độ nhận yêu cầu lớn hơn tốc độ xử lý, hàng đợi sẽ tăng. Mỗi phần tử trong hàng đợi có thể giữ payload, metadata, tham chiếu tới buffer hoặc đối tượng liên quan. Dù mỗi phần tử nhỏ, tổng lượng giữ lại có thể tăng không giới hạn.

Hàng đợi có giới hạn tạo ra điểm kiểm soát rõ ràng: khi đầy, hệ thống phải chặn, từ chối, giảm tải hoặc lưu bền vững theo một chính sách đã thiết kế.

### 10.2. Streaming và xử lý theo khối

Với dữ liệu lớn, thay vì đọc toàn bộ vào bộ nhớ, chương trình có thể:

1. Đọc một khối nhỏ.
2. Xử lý khối đó.
3. Ghi kết quả hoặc chuyển cho bước tiếp theo.
4. Tái sử dụng buffer cho khối tiếp theo.

Cách này làm giảm bộ nhớ đỉnh, nhưng cần xử lý lỗi giữa chừng và đảm bảo đầu ra có thể nhận biết hoàn tất hay một phần.

## 11. Suy giảm chức năng và ưu tiên công việc thiết yếu

Không phải mọi vùng nhớ đều có mức quan trọng như nhau. Khi bộ nhớ hạn chế, chương trình có thể tiếp tục chức năng cốt lõi bằng cách tạm ngừng hoặc thu hẹp chức năng tùy chọn.

Ví dụ:

- Giảm kích thước cache.
- Tạm tắt thống kê chi tiết hoặc lấy mẫu log.
- Giảm số yêu cầu xử lý song song.
- Từ chối tác vụ tạo báo cáo lớn nhưng vẫn phục vụ thao tác nhỏ.
- Giữ một phần dữ liệu quan trọng và bỏ các bản sao có thể tạo lại.
- Chuyển sang chế độ chỉ đọc nếu cập nhật cần thêm bộ nhớ không còn khả thi.

Một chính sách suy giảm phải được thiết kế trước. Không nên tự ý bỏ dữ liệu hoặc bỏ qua lỗi cấp phát nếu điều đó làm sai kết quả nghiệp vụ hoặc vi phạm tính toàn vẹn.

### 11.1. Phân loại tài nguyên

| Mức | Vai trò | Phản ứng có thể cân nhắc |
| --- | --- | --- |
| **Thiết yếu** | Cần để duy trì tính đúng đắn hoặc hoàn tất thao tác đã cam kết | Bảo vệ ngân sách; nếu không thể cấp phát thì từ chối thao tác hoặc kết thúc an toàn |
| **Quan trọng nhưng có thể trì hoãn** | Cần cho công việc nhưng có thể xử lý sau | Đưa vào hàng đợi có giới hạn hoặc chờ có thời hạn |
| **Tùy chọn** | Tăng trải nghiệm hoặc hiệu năng nhưng không cần cho kết quả cốt lõi | Tắt, giảm chất lượng hoặc bỏ qua có thông báo |
| **Có thể tái tạo** | Cache, chỉ mục tạm hoặc dữ liệu suy ra | Loại bỏ và xây dựng lại khi có tài nguyên |

### 11.2. Không tạo lỗi thứ cấp khi suy giảm

Nếu hệ thống đang thiếu bộ nhớ, việc chuyển mọi yêu cầu sang một đường xử lý thay thế có thể tạo thêm buffer, bản sao dữ liệu hoặc hàng đợi mới. Cần kiểm tra rằng chính sách suy giảm thực sự giảm mức dùng, không chỉ chuyển áp lực sang một cấu trúc khác.

## 12. Khi nào phải kết thúc tiến trình?

Có những tình huống chương trình không thể tiếp tục mà vẫn bảo đảm tính đúng đắn:

- Không cấp phát được bộ nhớ thiết yếu để duy trì trạng thái nhất quán.
- Cấu trúc dữ liệu quan trọng đã bị hỏng hoặc không thể xác minh.
- Runtime báo trạng thái không thể phục hồi.
- Tiến trình vượt hạn mức và hệ điều hành sẽ kết thúc nó.
- Chương trình không thể giải phóng hoặc từ chối đủ tải để trở lại trạng thái an toàn.

Trong các trường hợp này, **dừng có kiểm soát** có thể an toàn hơn tiếp tục với trạng thái không xác định.

Một đường kết thúc nên cố gắng:

1. Ngừng nhận công việc mới.
2. Giữ hoặc hoàn tất trạng thái bền vững cần thiết nếu còn khả năng.
3. Ghi chẩn đoán tối thiểu bằng cơ chế ít cấp phát.
4. Đóng tài nguyên có thể đóng an toàn.
5. Trả mã kết thúc phù hợp hoặc để bộ quản lý bên ngoài xử lý.

Tuy nhiên, nếu hệ thống đã kết thúc tiến trình do OOM hoặc lỗi nghiêm trọng, cleanup trong ứng dụng có thể không chạy. Những bảo đảm về dữ liệu phải dựa trên giao dịch, checkpoint, ghi tạm và cơ chế phục hồi bên ngoài.

## 13. Phòng ngừa tiêu thụ bộ nhớ không kiểm soát

Phòng ngừa thường hiệu quả hơn việc chỉ xử lý khi cấp phát thất bại.

### 13.1. Đặt giới hạn cho dữ liệu đến từ bên ngoài

Mọi kích thước do người dùng, tệp, mạng hoặc dịch vụ ngoài cung cấp đều cần được kiểm tra:

- Kích thước tệp tối đa.
- Số lượng phần tử hoặc bản ghi.
- Độ sâu cấu trúc lồng nhau.
- Kích thước sau giải nén.
- Số lượng tác vụ hoặc kết nối đồng thời.
- Độ dài chuỗi và số byte sau khi giải mã.

Không nên cấp phát trực tiếp theo một con số chưa được kiểm tra từ đầu vào.

### 13.2. Kiểm tra tràn khi tính kích thước

Một lỗi nguy hiểm là tính kích thước bằng phép nhân hoặc cộng có thể tràn:

~~~text
totalBytes = itemCount * bytesPerItem
buffer = allocateMemory(totalBytes)
~~~

Nếu phép nhân tràn, totalBytes có thể nhỏ hơn nhiều so với yêu cầu thật. Chương trình có thể cấp phát một vùng quá nhỏ rồi ghi vượt giới hạn.

Trước khi cấp phát, cần kiểm tra:

\[
itemCount \leq \left\lfloor
\frac{MAX\_SIZE}{bytesPerItem}
\right\rfloor
\]

với điều kiện bytesPerItem lớn hơn 0 và MAX_SIZE là giới hạn hợp lệ của hệ thống hoặc ứng dụng.

### 13.3. Tránh sao chép dữ liệu không cần thiết

Một thao tác có thể tạo nhiều bản sao của cùng payload. Khi xử lý dữ liệu lớn, hãy cân nhắc:

- Truyền tham chiếu hoặc view khi vòng đời cho phép.
- Dùng buffer tái sử dụng.
- Xử lý theo khối hoặc streaming.
- Chuyển quyền sở hữu thay vì sao chép.
- Giới hạn số bản sao đồng thời.

Các kỹ thuật này cần cân nhắc quyền sở hữu và đồng bộ. Tránh sao chép không có nghĩa là chia sẻ tham chiếu không kiểm soát.

### 13.4. Giới hạn cache và pool

Cache có thể cải thiện tốc độ nhưng cần giới hạn dung lượng, số phần tử, thời gian sống hoặc chính sách loại bỏ. Pool có thể giảm chi phí cấp phát nhưng cũng có thể giữ vùng nhớ lâu hơn dự kiến.

Nên theo dõi cả:

- Dung lượng đang được ứng dụng sử dụng.
- Dung lượng đã dành nhưng chưa dùng.
- Số phần tử trong cache/pool.
- Tỷ lệ tái sử dụng và tỷ lệ loại bỏ.

## 14. Quan sát và chẩn đoán áp lực bộ nhớ

Khi cấp phát thất bại, cần tìm được **lớp giới hạn** và **thành phần đang tiêu thụ bộ nhớ**. Một số chỉ số hữu ích:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| RSS/working set | Tiến trình đang có bao nhiêu trang cư trú trong RAM? |
| Virtual size | Không gian địa chỉ đã dùng hoặc dành trước lớn đến đâu? |
| Committed memory | Hệ thống đã cam kết bao nhiêu tài nguyên theo định nghĩa nền tảng? |
| Heap used | Runtime/allocator đang ghi nhận bao nhiêu bộ nhớ được dùng? |
| Heap reserved/committed | Heap đã dành hoặc nhận từ hệ thống bao nhiêu? |
| Native memory | Có bộ nhớ ngoài heap do thư viện hoặc runtime sử dụng không? |
| Số luồng và stack | Stack của các luồng có đóng góp đáng kể không? |
| Mapped regions | Có nhiều tệp, thư viện hoặc vùng ánh xạ lớn không? |
| Container/job usage | Nhóm tiến trình đã chạm quota chưa? |
| Allocation rate | Tốc độ cấp phát có tăng đột biến không? |

Không phải runtime nào cũng cung cấp tất cả chỉ số. Cần dùng công cụ phù hợp với hệ điều hành và môi trường triển khai.

### 14.1. Ghi nhận ngữ cảnh của lỗi

Khi ứng dụng quan sát được lỗi cấp phát, thông tin hữu ích gồm:

- Kích thước yêu cầu và loại tài nguyên, nếu biết.
- Thành phần hoặc thao tác đang cấp phát.
- Số yêu cầu đồng thời và tải tại thời điểm lỗi.
- Heap/allocator usage và giới hạn cấu hình.
- Trạng thái cache, hàng đợi và buffer lớn.
- Mã lỗi hoặc loại ngoại lệ do runtime cung cấp.
- Tiến trình/container/job có sự kiện OOM hay không.

Tránh log dữ liệu nhạy cảm hoặc toàn bộ payload chỉ để chẩn đoán. Nếu hệ thống có thể bị OOM kill trước khi log được ghi, hãy dựa thêm vào giám sát ngoài tiến trình và log của nền tảng.

### 14.2. Không nhầm bộ nhớ đã dành với bộ nhớ đang dùng

Allocator có thể giữ lại các trang để tái sử dụng; runtime có thể giữ heap đã mở rộng; hệ điều hành có thể tính vùng ánh xạ theo cách riêng. Một chỉ số cao không nhất thiết có nghĩa tất cả vùng đó chứa dữ liệu hữu ích hiện tại.

Ngược lại, mức heap used thấp không bảo đảm tiến trình không sắp bị kết thúc: stack, native allocation, mapping hoặc tiến trình con có thể làm tổng mức dùng vượt hạn mức.

## 15. Kiểm thử phản ứng khi bộ nhớ bị giới hạn

Không nên chỉ kiểm tra đường chạy thành công. Cần chủ động kiểm tra cách chương trình xử lý thiếu bộ nhớ và tải cao.

Một bộ kiểm thử có thể gồm:

1. Cấp phát thành công ở mức tải bình thường.
2. Đầu vào lớn hơn giới hạn được phép.
3. Nhiều yêu cầu đồng thời cùng cần buffer lớn.
4. Hàng đợi đạt dung lượng tối đa.
5. Allocator từ chối một yêu cầu cụ thể bằng cơ chế fault injection.
6. Runtime có GC phải thu gom nhưng vẫn không đủ bộ nhớ.
7. Container/job chạm giới hạn tổng.
8. Bộ nhớ native tăng trong khi heap runtime còn thấp.
9. Phép tính kích thước gần giới hạn và có nguy cơ overflow.
10. Một tiến trình con tiêu thụ bộ nhớ làm cả nhóm chạm quota.
11. Cleanup cần chạy sau khi một bước cấp phát thất bại.
12. Tiến trình bị kết thúc đột ngột và quy trình phục hồi được chạy lại.

### 15.1. Fault injection

**Fault injection** là kỹ thuật chủ động làm một thao tác thất bại theo kịch bản để kiểm tra đường xử lý lỗi. Với cấp phát bộ nhớ, có thể mô phỏng:

- Thất bại ở lần cấp phát thứ N.
- Thất bại với yêu cầu vượt một kích thước nhất định.
- Giới hạn tổng dung lượng cấp phát trong một bài kiểm thử.
- Không cho một allocator/pool mở rộng thêm.

Việc tiêm lỗi cần được giới hạn trong môi trường kiểm thử để không làm hỏng dữ liệu thật hoặc ảnh hưởng dịch vụ đang chạy.

### 15.2. Tiêu chí kiểm thử

Một phản ứng tốt không chỉ là “không crash”. Cần xác minh:

- Không truy cập vùng nhớ chưa được cấp phát.
- Không để trạng thái dữ liệu dở dang bị công bố như kết quả hoàn chỉnh.
- Không thử lại vô hạn.
- Không tiếp tục nhận tải vượt khả năng.
- Tài nguyên đã mở được giải phóng theo quy tắc.
- Lỗi được phân loại và quan sát được.
- Mã kết thúc hoặc trạng thái dịch vụ phản ánh đúng kết quả.
- Công việc có thể phục hồi hoặc chạy lại an toàn nếu tiến trình bị dừng.

## 16. Ví dụ tổng hợp: dịch vụ xử lý tệp lớn

Giả sử dịch vụ nhận yêu cầu xử lý một tệp lớn, giải mã nội dung, tạo kết quả và gửi về cho người gọi. Một thiết kế thiếu giới hạn có thể đọc toàn bộ tệp vào RAM, tạo thêm bản sao đã giải mã và giữ mọi kết quả trong hàng đợi. Khi nhiều yêu cầu đến cùng lúc, mức dùng bộ nhớ tăng rất nhanh.

### 16.1. Thiết kế có giới hạn

| Thành phần | Chính sách |
| --- | --- |
| Kích thước tệp đầu vào | Từ chối nếu vượt giới hạn đã công bố |
| Giải mã | Xử lý theo khối và giới hạn kích thước sau giải nén |
| Buffer | Tái sử dụng buffer có kích thước giới hạn |
| Số tác vụ đồng thời | Có giới hạn theo ngân sách bộ nhớ |
| Hàng đợi chờ | Dung lượng hữu hạn; khi đầy trả trạng thái bận |
| Kết quả | Ghi tạm hoặc stream; chỉ công bố khi hoàn tất theo hợp đồng |
| Áp lực bộ nhớ | Giảm nhận tải, loại cache có thể tái tạo, chuyển sang chế độ suy giảm |

### 16.2. Mã giả xử lý có kiểm soát

~~~text
function handleFileRequest(request):
    if request.declaredSize > MAX_INPUT_SIZE:
        return REJECT_TOO_LARGE

    if not acquireBoundedWorkSlot():
        return SERVICE_BUSY

    temporaryOutput = null

    try:
        temporaryOutput = createBoundedTemporaryOutput()
        buffer = acquireReusableBuffer(BLOCK_SIZE)

        while data = readNextBlock(request):
            if decodedSizeWouldExceedLimit(data):
                return REJECT_EXPANDED_SIZE

            processBlock(data, buffer, temporaryOutput)

        finalizeOutput(temporaryOutput)
        publishCompletedResult(temporaryOutput)
        temporaryOutput = null
        return SUCCESS

    catch allocationFailure:
        releaseOptionalCachesIfSafe()
        recordLowAllocationDiagnostic()
        return RESOURCE_EXHAUSTED

    finally:
        releaseBufferIfAcquired()
        discardTemporaryOutputIfUnpublished(temporaryOutput)
        releaseWorkSlot()
~~~

Đây là mã giả, không phải API của một ngôn ngữ cụ thể. Trong triển khai thực tế, cần bảo đảm cleanup an toàn khi mỗi bước chỉ khởi tạo được một phần; cần tránh cấp phát thêm trong đường báo lỗi; và cần xác định liệu kết quả tạm có thể xóa hoặc phải giữ để phục hồi.

### 16.3. Khi tải tăng vượt khả năng

Nếu số yêu cầu đang xử lý đạt giới hạn, dịch vụ từ chối hoặc trì hoãn yêu cầu mới. Nếu áp lực bộ nhớ tăng, dịch vụ có thể giảm cache, giảm số tác vụ đồng thời hoặc tạm tắt chức năng tùy chọn. Nếu vùng nhớ thiết yếu vẫn không thể cấp phát, dịch vụ từ chối công việc hiện tại và báo trạng thái phù hợp.

Thiết kế này giúp một yêu cầu quá lớn hoặc một đợt tải đột biến không dễ dàng làm toàn bộ dịch vụ cạn bộ nhớ.

## 17. Các nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Máy còn RAM thì cấp phát chắc chắn thành công.”**  
Tiến trình có thể bị giới hạn bởi không gian địa chỉ, quota, commit, container hoặc heap limit của runtime.

**Nhầm lẫn 2 — “Cấp phát thành công nghĩa là mọi trang đã có trong RAM.”**  
Một số hệ thống cấp phát trễ hoặc overcommit; lỗi có thể chỉ xuất hiện khi truy cập trang.

**Nhầm lẫn 3 — “Cấp phát thất bại luôn trả về một giá trị rỗng.”**  
Runtime có thể phát ngoại lệ, dừng tiến trình hoặc hệ điều hành kết thúc tiến trình trước khi ứng dụng xử lý.

**Nhầm lẫn 4 — “Gọi garbage collection chắc chắn giải phóng đủ bộ nhớ.”**  
Đối tượng còn được tham chiếu không được thu hồi; bộ nhớ native và tài nguyên ngoài heap có thể nằm ngoài GC.

**Nhầm lẫn 5 — “Giải phóng bộ nhớ thì RSS phải giảm ngay.”**  
Allocator hoặc runtime có thể giữ vùng đã nhận để tái sử dụng.

**Nhầm lẫn 6 — “Thử lại liên tục sẽ giải quyết lỗi tạm thời.”**  
Thử lại vô hạn có thể làm cạn tài nguyên và không giải quyết được lỗi do quota hoặc đầu vào vượt giới hạn.

**Nhầm lẫn 7 — “Chỉ heap mới làm tiến trình hết bộ nhớ.”**  
Stack, native allocation, thư viện, vùng ánh xạ, buffer và tiến trình con đều có thể góp phần vào tổng mức dùng.

**Nhầm lẫn 8 — “Từ chối yêu cầu là lỗi của dịch vụ.”**  
Từ chối có kiểm soát khi đạt giới hạn có thể là hành vi cần thiết để bảo vệ tính ổn định và chất lượng dịch vụ.

**Nhầm lẫn 9 — “Cleanup luôn chạy khi thiếu bộ nhớ.”**  
Nếu hệ điều hành kết thúc tiến trình hoặc runtime gặp lỗi nghiêm trọng, cleanup trong ứng dụng có thể không được thực hiện.

**Nhầm lẫn 10 — “Giới hạn bộ nhớ chỉ cần đặt ở máy chủ.”**  
Ứng dụng vẫn cần giới hạn đầu vào, cache, hàng đợi và số tác vụ đồng thời để kiểm soát mức dùng ở bên trong.

## 18. Tự kiểm tra kiến thức

### Tình huống A: máy còn RAM nhưng cấp phát thất bại

Một tiến trình báo lỗi cấp phát trong khi máy chủ vẫn còn nhiều RAM trống. Những giới hạn nào cần được kiểm tra?

**Gợi ý:** kiểm tra không gian địa chỉ, commit, quota tiến trình, container/job, heap limit của runtime, phân mảnh và bộ nhớ native. RAM trống toàn máy không phải điều kiện duy nhất.

### Tình huống B: cấp phát thành công nhưng lỗi khi ghi

Ứng dụng dành trước một vùng lớn thành công, nhưng khi ghi vào các trang thì bị hệ thống kết thúc. Vì sao hai sự kiện này có thể xảy ra?

**Gợi ý:** hệ thống có thể dùng overcommit hoặc cấp trang trễ. Thao tác dành vùng địa chỉ thành công nhưng việc cung cấp tài nguyên khi trang được truy cập thất bại.

### Tình huống C: thử lại sau GC

Runtime thu gom rác nhưng yêu cầu cấp phát vẫn thất bại. Có thể kết luận GC bị lỗi không?

**Gợi ý:** không. Có thể dữ liệu còn được tham chiếu, heap đã chạm giới hạn, bộ nhớ native mới là phần gây áp lực hoặc tổng ngân sách vẫn không đủ.

### Tình huống D: hàng đợi tăng liên tục

Một dịch vụ không có memory leak rõ ràng nhưng mức dùng bộ nhớ tăng theo thời gian khi tải cao. Hàng đợi yêu cầu không có giới hạn. Đây có thể là nguyên nhân không?

**Gợi ý:** có. Hàng đợi giữ payload và tham chiếu; nếu tốc độ nhận vượt tốc độ xử lý, mức dùng tăng. Cần giới hạn hàng đợi và áp dụng backpressure.

### Tình huống E: cleanup sau OOM

Một tiến trình bị OOM killer kết thúc. Có thể dựa vào khối cleanup trong ứng dụng để bảo đảm tệp tạm luôn được xóa không?

**Gợi ý:** không. Tiến trình có thể không chạy cleanup. Cần thiết kế tên tệp tạm, trạng thái giao dịch và quy trình dọn dẹp/khôi phục từ một thành phần bên ngoài.

### Tình huống F: tính kích thước

Ứng dụng tính số byte cần cấp phát bằng số phần tử nhân kích thước mỗi phần tử. Vì sao phải kiểm tra tràn trước phép nhân?

**Gợi ý:** nếu phép nhân tràn, chương trình có thể cấp phát nhỏ hơn yêu cầu rồi ghi vượt vùng. Kiểm tra miền trước khi nhân hoặc dùng phép toán checked.

## 19. Ghi nhớ cốt lõi

**Cấp phát thất bại là một điều kiện vận hành bình thường mà chương trình cần có chiến lược xử lý**, bởi bộ nhớ hữu hạn và có thể chịu nhiều lớp giới hạn.

- Thất bại có thể xuất hiện ngay tại yêu cầu cấp phát hoặc trễ khi chương trình truy cập trang.
- Hạn mức có thể đến từ tiến trình, hệ điều hành, container/job, runtime hoặc chính ứng dụng.
- Nguyên nhân gồm cạn tài nguyên, phân mảnh, leak, tải đồng thời, kích thước tính sai và đầu vào không giới hạn.
- Giải phóng an toàn, thử lại có giới hạn, backpressure, từ chối tải và suy giảm chức năng là các phản ứng có thể kết hợp.
- Nếu không thể duy trì trạng thái đúng, chương trình cần dừng hoặc từ chối công việc theo cách có thể quan sát và phục hồi.
- Hàng đợi, cache, buffer, stack, native memory và tiến trình con đều phải nằm trong ngân sách bộ nhớ.
- Kiểm thử cần bao gồm fault injection, hạn mức thấp, tải cao và tình huống tiến trình bị dừng đột ngột.

Thiết kế tốt không giả định bộ nhớ luôn sẵn có. Nó xác định ngân sách, giới hạn đầu vào, kiểm soát tải và chuẩn bị đường xử lý khi yêu cầu cấp phát không được đáp ứng. Đây là nguyên tắc nền tảng của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
