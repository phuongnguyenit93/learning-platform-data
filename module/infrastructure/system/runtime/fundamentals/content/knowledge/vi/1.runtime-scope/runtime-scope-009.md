# Hợp đồng thực thi, giả định môi trường và hành vi có thể quan sát

Một chương trình có thể chạy đúng trong môi trường thử nghiệm nhưng thất bại khi đưa lên máy khác, dù mã chương trình và dữ liệu đầu vào không đổi. Nguyên nhân đôi khi là quyền truy cập tệp, múi giờ, thư viện hệ thống, giới hạn bộ nhớ hoặc cách tiến trình bị dừng. Để phân tích những trường hợp đó, cần phân biệt **hợp đồng thực thi** (những điều kiện và cam kết tại ranh giới chạy chương trình), **giả định môi trường** (những điều chương trình trông đợi ở nơi nó chạy) và **hành vi có thể quan sát** (những gì bên ngoài có thể kiểm chứng).

Bài học thuộc phạm vi **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Các khái niệm bên dưới áp dụng cho chương trình dòng lệnh, dịch vụ nền, ứng dụng giao diện, công việc xử lý theo lô và các thành phần phần mềm khác; cơ chế cụ thể tùy nền tảng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích hợp đồng thực thi và phân biệt *điều kiện tiên quyết*, *cam kết* và *chi tiết triển khai*.
- Nhận diện các giả định về hệ điều hành, tài nguyên, cấu hình, thời gian, dữ liệu và hệ thống bên ngoài.
- Mô tả hành vi chương trình bằng các tín hiệu có thể quan sát ở ranh giới đã xác định.
- Phân tích tác động của lỗi, cạnh tranh tài nguyên, bất định thời gian và khác biệt môi trường đến kết quả thực thi.
- Viết và kiểm chứng một hợp đồng thực thi tối thiểu cho một chương trình cụ thể.

## 1. Ba khái niệm và mối quan hệ

### 1.1. Hợp đồng thực thi là gì?

**Hợp đồng thực thi** (*execution contract*) là tập hợp các điều kiện mà một thành phần yêu cầu để chạy, cùng những hành vi mà nó cam kết cung cấp khi các điều kiện ấy được đáp ứng. Đây là một cách mô tả và kiểm chứng hành vi ở ranh giới giữa chương trình, cơ chế runtime và môi trường xung quanh; không nhất thiết là một tài liệu được máy thực thi tự động kiểm tra.

Một hợp đồng hữu ích trả lời được bốn câu hỏi:

1. **Được phép giả định điều gì?** Ví dụ: đường dẫn đầu vào tồn tại, tiến trình có quyền đọc, giao thức mà bên gọi sử dụng được hỗ trợ.
2. **Phải thực hiện điều gì?** Ví dụ: với dữ liệu hợp lệ, chương trình tạo kết quả đúng định dạng; khi dữ liệu sai, chương trình báo lỗi xác định.
3. **Bên ngoài quan sát ở đâu?** Ví dụ: tệp kết quả, phản hồi mạng, trạng thái thoát tiến trình, thông điệp sự kiện hoặc thay đổi được ghi nhận trong kho dữ liệu.
4. **Điều gì không được cam kết?** Ví dụ: thứ tự xử lý hai công việc độc lập, địa chỉ bộ nhớ, hoặc hoàn tất chính xác trong một số mili giây nếu không có bảo đảm thời gian.

Về ý tưởng, có thể viết:

> **Nếu** đầu vào hợp lệ và các giả định môi trường được thỏa mãn, **thì** mọi diễn tiến thực thi được phép phải tuân thủ những cam kết quan sát được đã công bố.

Điều này gần với tư duy *điều kiện trước – bất biến – điều kiện sau*, nhưng hợp đồng thực thi còn bao gồm khởi động, tài nguyên, tương tác với môi trường, lỗi và kết thúc chương trình.

### 1.2. Giả định môi trường là gì?

**Giả định môi trường** (*environment assumption*) là một tiền đề mà chương trình dựa vào để hoạt động như kỳ vọng. Giả định có thể được ghi rõ trong tài liệu hoặc tồn tại ngầm trong cách viết, cấu hình và vận hành chương trình.

Ví dụ, câu “chương trình luôn đọc được `/data/input`” là giả định ngầm về đường dẫn, hệ thống tệp và quyền truy cập. Khi chuyển chương trình sang một máy không có đường dẫn này, thất bại không nhất thiết đến từ thuật toán xử lý dữ liệu: tiền đề của việc thực thi đã thay đổi.

Một giả định **không tự trở thành sự thật** chỉ vì chương trình cần nó. Có thể kiểm tra trước khi chạy, thiết lập bằng công cụ triển khai, hoặc xử lý an toàn khi giả định không còn đúng.

### 1.3. Hành vi có thể quan sát là gì?

**Hành vi có thể quan sát** (*observable behavior*) là những dấu hiệu, kết quả hoặc tác động mà một bên quan sát cụ thể có thể nhận biết tại ranh giới đang xét. Chẳng hạn:

- Người gọi thấy phản hồi thành công hoặc thất bại.
- Người dùng thấy giao diện thay đổi.
- Hệ thống khác nhận thông điệp, yêu cầu mạng hoặc tệp đầu ra.
- Người vận hành thấy trạng thái tiến trình, log, chỉ số vận hành hoặc tình trạng tiêu thụ tài nguyên.

“Có thể quan sát” luôn phụ thuộc **ai quan sát và tại ranh giới nào**. Người dùng ứng dụng có thể chỉ thấy nội dung hiển thị, còn người vận hành có thể thấy log và mã thoát. Một chi tiết nội bộ như thứ tự cấp phát vùng nhớ thường không nằm trong hợp đồng với người dùng, dù công cụ gỡ lỗi chuyên dụng vẫn có thể nhìn thấy nó.

### 1.4. Runtime nằm ở đâu trong bức tranh này?

**Runtime** là bối cảnh và các cơ chế giúp một chương trình thực sự được nạp, khởi tạo, thực thi, tương tác với tài nguyên và kết thúc. Tùy loại phần mềm, runtime có thể gồm các thành phần như bộ nạp, cơ chế quản lý tiến trình hoặc tác vụ, thư viện hỗ trợ khi chạy, máy ảo hay bộ thực thi, và các dịch vụ của hệ điều hành.

Sơ đồ khái niệm sau minh họa những nơi phát sinh hợp đồng; đây không phải cấu trúc bắt buộc của mọi nền tảng:

```mermaid
flowchart TB
    U["Người dùng / chương trình gọi"] -->|"Yêu cầu, dữ liệu"| P["Chương trình đang chạy"]
    P -->|"Sử dụng"| R["Cơ chế runtime"]
    R -->|"Yêu cầu tài nguyên"| E["Môi trường thực thi: hệ điều hành, cấu hình, thiết bị, dịch vụ"]
    E -->|"Trạng thái và phản hồi"| R
    R -->|"Sự kiện, lỗi, tài nguyên"| P
    P -->|"Kết quả, lỗi, tác động"| O["Bên quan sát"]
    E -->|"Tác động bên ngoài"| O
```

Một chương trình có thể đồng thời tham gia nhiều hợp đồng: với bên gọi của nó, với thư viện hoặc cơ chế runtime mà nó sử dụng, và với các dịch vụ bên ngoài. Hợp đồng của một lớp **không tự bảo đảm** hợp đồng của lớp khác. Ví dụ, việc lời gọi ghi dữ liệu trả về thành công không mặc nhiên đồng nghĩa dữ liệu đã được lưu bền vững qua sự cố mất điện.

## 2. Những thành phần cần ghi rõ trong hợp đồng thực thi

| Thành phần | Câu hỏi cần trả lời | Ví dụ hợp đồng |
| --- | --- | --- |
| Điểm bắt đầu | Điều gì kích hoạt việc chạy? | Nhận một yêu cầu, một sự kiện, hoặc một lệnh có tham số xác định. |
| Đầu vào | Kiểu, định dạng, giới hạn, điều kiện hợp lệ là gì? | Chỉ chấp nhận tài liệu UTF-8 không vượt quá kích thước đã công bố. |
| Tiền điều kiện | Bên gọi và môi trường phải cung cấp gì? | Có quyền đọc thư mục đầu vào; dịch vụ phụ thuộc có thể truy cập. |
| Bất biến | Điều gì phải giữ đúng trong khi chạy? | Không có hai tác vụ đồng thời sửa cùng một tài nguyên nếu không có phối hợp. |
| Kết quả thành công | Thành công được định nghĩa và nhận biết như thế nào? | Trả mã thành công kèm định danh kết quả, hoặc tạo tệp đúng lược đồ. |
| Kết quả lỗi | Lỗi nào được phân biệt, trạng thái còn lại ra sao? | Dữ liệu sai định dạng được từ chối; tài nguyên đã mở được giải phóng trong phạm vi có thể. |
| Tác động phụ | Hệ thống tệp, mạng hay trạng thái bên ngoài thay đổi gì? | Ghi một bản ghi kết quả sau khi bước xác thực hoàn tất. |
| Thời gian và thứ tự | Cam kết về hạn chót, thứ tự, song song có tồn tại không? | Trong một luồng công việc, bước xác thực hoàn tất trước khi công bố kết quả. |
| Tài nguyên | Giới hạn hoặc điều kiện về bộ nhớ, CPU, đĩa, kết nối là gì? | Công việc được thiết kế cho mức bộ nhớ tối thiểu đã quy định; hết bộ nhớ là trường hợp lỗi. |
| Vòng đời | Cách khởi động, sẵn sàng, dừng và khôi phục được xử lý ra sao? | Chỉ nhận công việc sau khi khởi tạo thành công; hỗ trợ yêu cầu dừng có kiểm soát. |
| Phiên bản và tương thích | Đầu vào hoặc môi trường thay đổi đến mức nào vẫn được hỗ trợ? | Chấp nhận phiên bản 1 của định dạng thông điệp. |

Không phải mọi ứng dụng đều cần tài liệu chi tiết cho tất cả các hàng. Điều quan trọng là những điểm ảnh hưởng đến **tính đúng đắn, tính tương thích và khả năng xử lý sự cố** phải được phát biểu đủ rõ để kiểm thử.

### Phân biệt cam kết với chi tiết triển khai

Giả sử hợp đồng nói: “Với một yêu cầu hợp lệ, trả về danh sách kết quả được sắp theo thời điểm tạo tăng dần.” Bên gọi được quyền dựa vào thứ tự đó. Việc chương trình chọn thuật toán sắp xếp nào, chia thành bao nhiêu tác vụ hay giữ dữ liệu trong cấu trúc nội bộ nào là chi tiết triển khai, trừ khi hợp đồng công bố thêm.

Không nên suy ra “luôn nhanh”, “luôn chỉ có một luồng”, “không bao giờ lỗi” từ một lần thử thành công. Tính chất chỉ trở thành cam kết khi được định nghĩa đủ chính xác và được một bên có trách nhiệm bảo đảm.

## 3. Nhận diện và quản lý giả định môi trường

Một môi trường thực thi không chỉ là tên hệ điều hành. Nó bao gồm các phiên bản và khả năng của nền tảng, cấu hình, tài nguyên, chính sách truy cập và trạng thái dịch vụ mà chương trình cần dùng.

| Nhóm giả định | Ví dụ dễ bị bỏ sót | Hậu quả khi không đúng |
| --- | --- | --- |
| Nền tảng và khả năng hệ thống | Kiến trúc xử lý, API được hỗ trợ, đặc tính hệ thống tệp, bộ nạp hay thư viện hệ thống. | Không khởi động được, lỗi chức năng hoặc khác biệt về hành vi. |
| Tệp và đường dẫn | Đường dẫn tồn tại, có quyền truy cập, phân biệt chữ hoa/chữ thường, ký tự đường dẫn, thao tác đổi tên có tính nguyên tử. | Không tìm thấy dữ liệu, sai đích ghi, kết quả dang dở. |
| Cấu hình | Biến môi trường, tham số khởi động, tệp cấu hình, giá trị mặc định. | Kết nối sai đích, dùng nhầm chế độ hoặc tham số. |
| Định dạng dữ liệu | Bộ mã ký tự, dấu phân cách, quy tắc số thập phân, lược đồ và phiên bản. | Đọc sai hoặc từ chối dữ liệu hợp lệ trên môi trường khác. |
| Thời gian | Múi giờ, đồng hồ hệ thống, độ chính xác đo thời gian, đồng bộ thời gian. | Tính sai thời hạn, thứ tự sự kiện hoặc thời lượng. |
| Tài nguyên | Bộ nhớ khả dụng, dung lượng đĩa, hạn mức tiến trình, số kết nối, tải máy. | Chậm, tắc nghẽn, bị chấm dứt hoặc ghi thất bại. |
| Mạng và phụ thuộc | Phân giải tên, độ trễ, kết nối, xác thực, giới hạn tốc độ, phiên bản giao thức. | Hết thời gian chờ, lỗi kết nối, yêu cầu trùng lặp khi thử lại. |
| Quyền và bảo mật | Danh tính thực thi, quyền đọc/ghi, chứng chỉ, khả năng truy cập bí mật. | Bị từ chối truy cập hoặc lộ dữ liệu nếu quyền cấp quá rộng. |
| Điều phối và vòng đời | Có thể bị khởi động lại, tạm dừng, hủy hoặc chạy nhiều bản sao. | Mất công việc đang xử lý, tranh chấp trạng thái, chạy lặp. |

### 3.1. Phân loại giả định theo mức độ kiểm soát

Có thể chia thành ba lớp thực dụng:

- **Điều kiện bắt buộc, có thể kiểm tra sớm:** cấu hình cần thiết, phiên bản giao thức, quyền ghi thử, định dạng đầu vào. Nên xác thực khi khởi động hoặc trước khi nhận công việc và báo lỗi rõ ràng nếu không đạt.
- **Điều kiện có thể thay đổi khi đang chạy:** dung lượng đĩa, kết nối mạng, quyền truy cập bị thay đổi, dịch vụ phụ thuộc ngừng hoạt động. Kiểm tra ở thời điểm sử dụng và có đường xử lý lỗi; một lần kiểm tra thành công không đủ để bảo đảm lần sử dụng sau cũng thành công.
- **Điều kiện không thể kiểm soát hoàn toàn:** lịch cấp CPU, thời điểm đến của yêu cầu, lỗi phần cứng hay thời điểm mất điện. Thiết kế chương trình chịu được các khả năng phù hợp với yêu cầu, ghi rõ giới hạn và phương án phục hồi.

Một ví dụ điển hình là kiểm tra tệp tồn tại rồi mới mở tệp. Giữa hai thao tác, tệp có thể bị xóa hoặc thay quyền. Vì vậy, **kiểm tra ban đầu không thay cho việc xử lý lỗi của chính thao tác sử dụng**.

### 3.2. Biến giả định ngầm thành điều kiện kiểm chứng được

Hãy thay câu “môi trường phải ổn định” bằng các điều kiện cụ thể hơn, chẳng hạn:

> “Ứng dụng cần ít nhất 512 MiB bộ nhớ khả dụng khi khởi động; đường dẫn đầu ra được chỉ định và có quyền ghi. Nếu mất kết nối dịch vụ phụ thuộc, ứng dụng trả về trạng thái lỗi tạm thời và không công bố công việc là thành công.”

Con số là ví dụ minh họa, không phải yêu cầu chung cho mọi runtime. Một hợp đồng chỉ có ích khi biết điều kiện đó được ai cung cấp, kiểm tra bằng cách nào và chương trình làm gì nếu nó bị vi phạm.

## 4. Xác định hành vi có thể quan sát

### 4.1. Quan sát theo ranh giới

Xét một tác vụ tạo báo cáo:

| Bên quan sát | Có thể kiểm tra | Không nên tự suy ra |
| --- | --- | --- |
| Người yêu cầu | Trạng thái nhận yêu cầu, báo cáo được tạo, thông báo lỗi. | Số luồng xử lý hoặc cấu trúc bộ nhớ bên trong. |
| Chương trình gọi | Phản hồi, thông điệp, mã lỗi, thời điểm nhận kết quả. | Phương thức nội bộ dùng để xử lý dữ liệu. |
| Hệ thống tệp / dịch vụ phụ thuộc | Tệp được tạo, dữ liệu được ghi, yêu cầu đã đến. | Bản ghi đã bền vững qua mọi sự cố nếu chưa có cam kết tương ứng. |
| Người vận hành | Tình trạng tiến trình, sự kiện log, chỉ số độ trễ và lỗi. | Kết quả nghiệp vụ đúng chỉ vì không có thông báo lỗi trong log. |

**Log và chỉ số đo lường là công cụ quan sát**, nhưng tự chúng không phải toàn bộ hành vi chương trình. Có thể có lỗi không được ghi log; cũng có thể có log cảnh báo mà kết quả nghiệp vụ vẫn đúng. Nên xác định tín hiệu nào là nguồn xác nhận chính cho từng cam kết.

### 4.2. Mô tả hành vi bằng chuỗi sự kiện

Thay vì chỉ nhìn giá trị trả về cuối cùng, có thể mô tả một lần chạy bằng *vết quan sát* (*observable trace*): chuỗi những sự kiện bên ngoài nhìn thấy trong quá trình thực thi.

Ví dụ, một tác vụ nhập dữ liệu thành công có vết:

```text
nhận yêu cầu
→ xác nhận đầu vào hợp lệ
→ ghi kết quả
→ công bố thành công
```

Một lần chạy thất bại có thể có vết:

```text
nhận yêu cầu
→ phát hiện đầu vào không hợp lệ
→ công bố lỗi xác thực
```

Hợp đồng có thể yêu cầu “không công bố thành công trước khi dữ liệu đã được ghi theo mức bảo đảm đã chọn”. Nó không cần yêu cầu mọi sự kiện nội bộ phải xuất hiện theo đúng một chuỗi duy nhất.

Ký hiệu trừu tượng:

```text
Trace = Observe(Program, Runtime, Environment, Input, Scheduling)
```

Ở đây, `Scheduling` đại diện cho những lựa chọn thực thi có thể thay đổi như lịch chạy tác vụ hoặc thời điểm nhận sự kiện. **Nhiều vết khác nhau vẫn có thể cùng thỏa mãn một hợp đồng**, miễn là các cam kết về kết quả, thứ tự và lỗi không bị vi phạm.

### 4.3. Tất định và bất định

Không phải cứ cùng đầu vào thì hai lần chạy luôn cho toàn bộ diễn tiến giống nhau. Kết quả còn có thể phụ thuộc thời gian, trạng thái lưu trữ, dịch vụ bên ngoài, sinh số ngẫu nhiên, thứ tự sự kiện và lịch thực thi.

Phân biệt ba mức:

1. **Kết quả cần tất định:** với cùng đầu vào và cùng những điều kiện đã quy định, giá trị kết quả phải giống nhau, chẳng hạn phép tổng hợp dữ liệu có quy tắc rõ ràng.
2. **Kết quả được phép biến thiên trong giới hạn:** các yêu cầu độc lập được xử lý theo thứ tự bất kỳ, nhưng mỗi yêu cầu hợp lệ vẫn nhận kết quả đúng.
3. **Không có cam kết:** thứ tự các thông điệp chẩn đoán hoặc thời điểm chính xác một tác vụ được cấp CPU, nếu hợp đồng không nhắc đến.

Khi các tác vụ chạy đồng thời, cần nói rõ thứ tự nào bắt buộc. “A hoàn tất trước khi B đọc kết quả của A” là điều kiện có thể kiểm chứng; “A luôn chạy trước B vì thử nghiệm thấy thế” không phải bảo đảm.

## 5. Hợp đồng trong các giai đoạn của vòng đời thực thi

| Giai đoạn | Các điểm cần làm rõ | Ví dụ hành vi quan sát |
| --- | --- | --- |
| Nạp và khởi động | Khả năng tương thích, cấu hình, tài nguyên tối thiểu, xử lý lỗi khởi động. | Không báo sẵn sàng khi chưa tải được cấu hình bắt buộc. |
| Khởi tạo | Mở tài nguyên, kết nối phụ thuộc, kiểm tra dữ liệu đầu vào. | Phát thông báo sẵn sàng sau khi các bước bắt buộc hoàn tất. |
| Đang chạy | Nhận công việc, xử lý, giới hạn tài nguyên, thứ tự và cạnh tranh. | Mỗi công việc được xác nhận bằng kết quả hoặc trạng thái lỗi đã định nghĩa. |
| Suy giảm hoặc gặp lỗi | Quá hạn, phụ thuộc mất kết nối, thiếu tài nguyên, đầu vào sai. | Trả lỗi tương ứng; tránh báo thành công sai hoặc để lại trạng thái gây hiểu nhầm. |
| Dừng có kiểm soát | Ngừng nhận việc, hoàn tất hay hủy việc đang chạy, giải phóng tài nguyên. | Công bố đã dừng khi những điều kiện dừng đã thỏa mãn. |
| Dừng đột ngột / khởi động lại | Trạng thái dở dang, dữ liệu có thể khôi phục, hành vi thử lại. | Phát hiện công việc chưa hoàn tất và xử lý theo chính sách khôi phục. |

### 5.1. Phân biệt các loại kết thúc

Kết thúc có kiểm soát có thể cho chương trình cơ hội đóng kết nối và lưu trạng thái; chấm dứt đột ngột có thể không cho cơ hội đó. Hợp đồng không nên hứa rằng mã dọn dẹp **luôn** chạy trong mọi tình huống, vì mất nguồn hoặc cơ chế chấm dứt cưỡng bức có thể ngăn điều đó.

Tương tự, “ghi thành công” cần xác định mức bảo đảm:

- **Chấp nhận yêu cầu ghi:** thành phần nhận được thao tác và trả phản hồi.
- **Hiển thị được kết quả:** bên đọc có thể thấy dữ liệu theo quy tắc nhất quán đã công bố.
- **Bền vững qua sự cố:** dữ liệu được duy trì sau loại sự cố được hợp đồng nêu rõ.

Ba mức này không đồng nghĩa. Tính nguyên tử của việc đổi tên tệp, nếu hệ thống tệp hỗ trợ trong điều kiện cụ thể, cũng không tự động bảo đảm độ bền dữ liệu qua mất điện.

### 5.2. Lỗi cũng là một phần của hợp đồng

Không chỉ nêu “trả lỗi khi thất bại”; cần trả lời: lỗi gì, dấu hiệu nào, thao tác nào có thể đã xảy ra và bên gọi cần phản ứng ra sao.

| Tình huống | Cam kết nên xác định | Rủi ro khi mơ hồ |
| --- | --- | --- |
| Đầu vào không hợp lệ | Báo lỗi xác thực; có hay không thay đổi trạng thái. | Bên gọi tưởng yêu cầu đã được nhận. |
| Hết thời gian chờ | Không xác định được kết quả, hay chắc chắn chưa xử lý? | Thử lại gây nhân đôi thao tác. |
| Hết dung lượng lưu trữ | Phần dữ liệu nào đã ghi, có thể dọn dẹp hoặc tiếp tục không? | Coi tệp dở dang là tệp hoàn chỉnh. |
| Tiến trình bị dừng | Công việc đang chạy bị đánh dấu ra sao, có khôi phục không? | Công việc bị mất hoặc thực hiện lặp. |
| Phụ thuộc trả lỗi | Thử lại, chuyển lỗi, hay giảm chức năng? | Lỗi bị che giấu và báo thành công sai. |

Đặc biệt, **hết thời gian chờ không chứng minh thao tác chưa thực hiện**. Yêu cầu có thể đã đến phía nhận và hoàn tất, nhưng phản hồi đến trễ hoặc mất. Khi có thử lại, hợp đồng cần quy tắc tránh tác động lặp, chẳng hạn định danh yêu cầu và xử lý lặp an toàn (*idempotency*) nếu bài toán yêu cầu.

## 6. Ví dụ xuyên suốt: chương trình nhập tệp dữ liệu

Giả sử một chương trình chạy theo lô nhận đường dẫn tệp dữ liệu, kiểm tra từng bản ghi, rồi tạo tệp kết quả. Một mô tả thiếu chặt chẽ thường là: “Đọc tệp, xử lý và ghi ra kết quả.” Mô tả này chưa nói chương trình chạy ở đâu, xử lý lỗi thế nào, khi nào dữ liệu đầu ra được coi là hoàn tất.

### 6.1. Phác thảo hợp đồng thực thi

| Hạng mục | Quy ước cho chương trình ví dụ |
| --- | --- |
| Kích hoạt | Bên gọi cung cấp đường dẫn tệp đầu vào và thư mục đầu ra. |
| Dữ liệu hợp lệ | Đầu vào theo lược đồ phiên bản 1, mã hóa UTF-8, kích thước trong giới hạn cấu hình. |
| Môi trường bắt buộc | Đọc được đầu vào, ghi được thư mục đầu ra, đủ dung lượng để lưu tệp kết quả; cơ chế ghi cần có những đặc tính được sử dụng. |
| Thành công | Mọi bản ghi hợp lệ đã được xử lý; tệp đầu ra hoàn chỉnh được công bố; trả trạng thái thành công. |
| Sai dữ liệu | Trả lỗi xác thực kèm vị trí hoặc định danh bản ghi nếu có thể; không công bố tệp dở dang là kết quả hợp lệ. |
| Lỗi tài nguyên | Báo lỗi tài nguyên; loại bỏ hoặc cô lập tệp tạm trong phạm vi thực hiện được. |
| Thứ tự | Giữ thứ tự bản ghi đầu ra theo đầu vào nếu đó là yêu cầu nghiệp vụ. |
| Chạy lại | Quy định rõ ghi đè, từ chối, tạo phiên bản mới hay kiểm tra định danh công việc. |
| Dừng đột ngột | Lần chạy sau có thể phát hiện đầu ra chưa hoàn tất và xử lý theo chính sách khôi phục. |

Các quy ước trên là **thiết kế của chương trình ví dụ**, không phải thuộc tính mặc định của mọi runtime.

### 6.2. Mô tả luồng thực thi

```mermaid
flowchart TD
    A(["Bắt đầu"]) --> B["Đọc cấu hình và kiểm tra điều kiện bắt buộc"]
    B --> C{"Điều kiện đạt?"}
    C -->|"Không"| E["Thông báo lỗi môi trường"]
    C -->|"Có"| D["Đọc và xác thực dữ liệu"]
    D --> F{"Dữ liệu hợp lệ?"}
    F -->|"Không"| G["Thông báo lỗi dữ liệu"]
    F -->|"Có"| H["Xử lý và ghi vào vùng kết quả tạm"]
    H --> I{"Ghi hoàn tất?"}
    I -->|"Không"| J["Báo lỗi, cô lập phần dở dang"]
    I -->|"Có"| K["Công bố kết quả bằng cơ chế đã xác nhận"]
    K --> L{"Công bố thành công?"}
    L -->|"Không"| J
    L -->|"Có"| M["Phát tín hiệu thành công"]
    E --> N(["Kết thúc với lỗi"])
    G --> N
    J --> N
    M --> O(["Kết thúc thành công"])
```

Giả mã trung lập với ngôn ngữ:

```text
start(request):
    config = load_configuration()
    ensure_required_environment(config)

    input = open_input(request.path)
    validate_format_and_limits(input)

    work = create_temporary_output(request.id)
    for each record in input:
        validate(record)
        append_result(work, transform(record))

    finish_output(work)
    publish_complete_output(work, request.id)
    report_success(request.id)

on failure:
    report_failure(category, request.id)
    isolate_or_cleanup_incomplete_output_when_possible()
```

Trong thiết kế thật, `publish_complete_output` phải được hiện thực bằng cơ chế có bảo đảm phù hợp trên hệ thống lưu trữ đang sử dụng. Nếu chọn đổi tên tệp tạm sang tên chính thức, cần kiểm tra điều kiện mà thao tác đổi tên có tính nguyên tử, và có thêm biện pháp nếu cần tính bền vững sau sự cố. Không thể suy ra những đặc tính này chỉ từ tên thao tác.

### 6.3. Cùng một chương trình, các môi trường khác nhau

| Thay đổi môi trường | Hành vi có thể xảy ra | Điều cần đưa vào hợp đồng hoặc xử lý |
| --- | --- | --- |
| Thư mục đầu ra không có quyền ghi. | Không tạo được kết quả. | Xác thực quyền và báo lỗi có thể hành động. |
| Đĩa đầy giữa lúc ghi. | Tệp tạm chỉ chứa một phần dữ liệu. | Không công bố hoàn tất; cô lập hoặc dọn dẹp an toàn. |
| Hệ thống tệp có đặc tính đổi tên khác dự kiến. | Công bố kết quả có thể không nguyên tử. | Ràng buộc môi trường được hỗ trợ hoặc thay cơ chế công bố. |
| Múi giờ mặc định thay đổi. | Dấu thời gian trong kết quả lệch cách hiểu. | Quy định chuẩn thời gian, ví dụ UTC, và quy tắc chuyển đổi. |
| Có hai bản chạy cùng định danh công việc. | Cùng ghi một đích, kết quả xung đột. | Khóa, định danh duy nhất, hoặc chính sách từ chối/chạy lặp. |
| Tiến trình bị chấm dứt giữa công việc. | Còn tệp tạm và không có trạng thái kết thúc. | Quy định phát hiện công việc dang dở và cách khôi phục. |

Ví dụ này cho thấy lỗi vận hành không thể được giải thích chỉ bằng “thuật toán đúng hay sai”. Một chương trình đúng theo giả định của nó vẫn có thể không đáp ứng mục tiêu triển khai nếu giả định không được công bố hoặc kiểm soát.

## 7. Từ hợp đồng đến kiểm chứng

### 7.1. Viết tiêu chí có thể kiểm tra

Thay vì “chương trình xử lý tốt lỗi”, hãy viết các trường hợp có thể thử và xác nhận:

```text
Given: tệp đầu vào hợp lệ, thư mục đầu ra có thể ghi
When:  chạy xử lý đến khi hoàn tất
Then:  tồn tại kết quả đúng lược đồ, trạng thái là thành công

Given: tệp đầu vào sai lược đồ
When:  bắt đầu xử lý
Then:  nhận lỗi xác thực, không công bố kết quả hợp lệ

Given: không thể ghi thêm dữ liệu do hết dung lượng
When:  đang tạo kết quả
Then:  nhận lỗi tài nguyên, kết quả dở dang không được coi là thành công
```

Mẫu *Given – When – Then* mô tả tiền điều kiện, sự kiện và kết quả quan sát, giúp tách mục tiêu nghiệp vụ khỏi cách hiện thực trong runtime.

### 7.2. Kiểm thử từ bên ngoài ranh giới

Một bộ kiểm chứng hợp đồng thường gồm:

1. **Đường thành công:** đầu vào hợp lệ, môi trường thỏa điều kiện, kết quả đúng định dạng và đúng tác động.
2. **Đường lỗi có chủ đích:** đầu vào sai, cấu hình thiếu, quyền không đủ, phụ thuộc không phản hồi, tài nguyên cạn.
3. **Trường hợp biên:** đầu vào rỗng, kích thước sát giới hạn, ký tự đặc biệt, dữ liệu trùng lặp, số lượng tác vụ cao.
4. **Tương tác và cạnh tranh:** nhiều tác vụ, nhiều bản chạy, thử lại sau khi chưa nhận được phản hồi.
5. **Vòng đời:** lỗi lúc khởi động, yêu cầu dừng, dừng đột ngột và khởi động lại.
6. **Tương thích:** phiên bản giao thức, hệ thống tệp hoặc môi trường thuộc phạm vi đã tuyên bố hỗ trợ.

Các phép kiểm thử nên đối chiếu **đầu vào, điều kiện môi trường và hành vi có thể quan sát**. Không nên buộc kiểm thử phụ thuộc vào số lần gọi hàm nội bộ hoặc thứ tự thực thi không thuộc hợp đồng, vì thay đổi triển khai hợp lệ có thể làm bài kiểm thử sai giả.

### 7.3. Quan sát trong vận hành

Thiết kế quan sát cần bám vào cam kết:

- **Trạng thái:** công việc nào đang chờ, đang chạy, đã hoàn tất, đã lỗi?
- **Lý do lỗi:** lỗi đầu vào, cấu hình, tài nguyên hay phụ thuộc?
- **Liên hệ sự kiện:** mỗi yêu cầu có định danh để nối phản hồi, log và thao tác liên quan.
- **Tiến độ và thời lượng:** khi nào bắt đầu, khi nào kết thúc, thời lượng được đo bằng nguồn thời gian phù hợp.
- **Tính riêng tư:** log chỉ chứa dữ liệu cần cho chẩn đoán; không vô tình ghi bí mật, thông tin xác thực hoặc toàn bộ dữ liệu nhạy cảm.

Nếu hợp đồng cam kết một thời hạn, phải ghi rõ thời hạn đo từ mốc nào đến mốc nào, phương pháp đo và cách xử lý khi quá hạn. Nếu không có cam kết thời gian cứng, có thể dùng độ trễ đo được như **chỉ số vận hành**, tránh biến một mức quan sát trong thử nghiệm thành bảo đảm phổ quát.

## 8. Các ranh giới cần phân biệt

### 8.1. Hợp đồng API và hợp đồng thực thi

Hợp đồng API mô tả cách một thành phần được gọi, dữ liệu và kết quả trả về. Hợp đồng thực thi bao quát rộng hơn: còn phải trả lời chương trình khởi động thế nào, phụ thuộc môi trường nào, có thể bị dừng hay chạy đồng thời ra sao, lỗi tài nguyên biểu hiện thế nào.

Một API có định dạng phản hồi hợp lệ vẫn có thể hoạt động sai mong đợi nếu runtime không nạp được thành phần, hết bộ nhớ, hoặc không truy cập được dịch vụ cần thiết.

### 8.2. Hợp đồng thực thi và mục tiêu vận hành

**Cam kết chức năng** nói kết quả nào đúng. **Cam kết vận hành** có thể nói thời gian đáp ứng, mức sẵn sàng hay năng lực tải trong các điều kiện xác định. Các chỉ tiêu vận hành thường cần thông số về tải, môi trường, cách đo và khoảng thời gian. Không nên xem một tốc độ đạt được trong phòng thử nghiệm là lời hứa áp dụng cho mọi máy.

### 8.3. Thực thi đúng và môi trường được hỗ trợ

Có hai câu hỏi độc lập:

- **Chương trình có tuân thủ hợp đồng khi các điều kiện được đáp ứng không?** Đây là câu hỏi về tính đúng đắn trong phạm vi đã xác định.
- **Môi trường triển khai hiện tại có đáp ứng những điều kiện ấy không?** Đây là câu hỏi về tương thích và vận hành.

Một chương trình có thể đúng trong phạm vi môi trường được công bố nhưng chưa hỗ trợ môi trường mới. Ngược lại, môi trường đáp ứng đủ yêu cầu cũng không bảo đảm chương trình không có lỗi logic.

## 9. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Chạy được một lần nghĩa là mọi tiền điều kiện đã ổn.” | Một lần chạy chỉ kiểm tra được những điều kiện đã xuất hiện trong lần đó. |
| “Cùng đầu vào thì mọi lần thực thi phải giống hệt.” | Chỉ những kết quả và thứ tự được hợp đồng cam kết mới bắt buộc giữ nguyên trong điều kiện đã quy định. |
| “Có log thành công tức là dữ liệu chắc chắn bền vững.” | Cần xác định log biểu thị bước nào và cam kết lưu trữ là gì. |
| “Timeout nghĩa là bên kia chưa thực hiện.” | Bên kia có thể đã thực hiện nhưng phản hồi bị trễ hoặc thất lạc. |
| “Đã kiểm tra quyền trước thì lần ghi chắc chắn thành công.” | Quyền, dung lượng và trạng thái tài nguyên có thể thay đổi giữa các bước. |
| “Chương trình thoát bình thường thì không còn tác động phụ.” | Tác động đã ghi ra ngoài có thể tồn tại lâu hơn tiến trình; tác vụ bên ngoài có thể vẫn đang xử lý. |
| “Runtime là một thư viện của một ngôn ngữ cụ thể.” | Runtime là khái niệm rộng về bối cảnh và cơ chế thực thi chương trình; một số nền tảng dùng runtime gắn với ngôn ngữ, nhưng khái niệm không giới hạn ở đó. |

## 10. Bài tập tự kiểm tra

**Tình huống:** Một dịch vụ nhận yêu cầu thanh toán. Bên gọi gửi yêu cầu, chờ đến khi quá hạn rồi gửi lại. Có lần khách hàng bị ghi nhận hai lần thanh toán. Dịch vụ này chạy đúng trong thử nghiệm nhưng xảy ra lỗi khi đường truyền chập chờn.

Hãy trả lời:

1. Giả định môi trường nào có thể đã bị vi phạm?
2. “Hết thời gian chờ” có phải bằng chứng giao dịch đầu tiên thất bại không?
3. Hợp đồng giữa bên gọi và dịch vụ cần thêm quy tắc gì?
4. Có thể quan sát những gì để phân biệt “chưa nhận yêu cầu”, “đã xử lý nhưng chưa trả lời” và “đã xử lý xong”?

**Gợi ý đối chiếu:** Việc phản hồi luôn đến trước thời hạn là giả định không an toàn; timeout không cho biết chắc trạng thái xử lý phía nhận. Cần định danh yêu cầu, quy tắc xử lý thử lại/trùng lặp và khả năng tra cứu trạng thái theo định danh. Bên quan sát cần sự kiện nhận yêu cầu, quyết định xử lý, kết quả nghiệp vụ và tín hiệu phản hồi có thể đối chiếu với nhau. Mức bảo đảm cụ thể phải được thiết kế phù hợp với hệ thống lưu trạng thái và các phụ thuộc liên quan.

## Ghi nhớ

- **Hợp đồng thực thi** nối các điều kiện chạy với cam kết kết quả, lỗi, tác động phụ và vòng đời.
- **Giả định môi trường** phải được nêu rõ, xác thực khi có thể và xử lý khi điều kiện thay đổi.
- **Hành vi có thể quan sát** được định nghĩa theo người quan sát và ranh giới; không đồng nhất với mọi chi tiết nội bộ.
- **Một hợp đồng tốt mô tả cả thành công và thất bại**, nhất là trạng thái dở dang, xử lý thử lại và giới hạn bảo đảm.
- Khi chẩn đoán một chương trình, hãy kiểm tra đồng thời **đầu vào, hợp đồng, runtime và môi trường thực tế** trước khi kết luận nguyên nhân.
