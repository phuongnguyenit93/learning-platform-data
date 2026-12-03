# Phân biệt chương trình, phần mềm, tiến trình và môi trường thực thi

Khi nói “ứng dụng đang chạy”, ta thường gộp nhiều thứ khác nhau: **mã lệnh cần chạy**, **sản phẩm được cài đặt**, **lần chạy cụ thể** và **những điều kiện cho phép lần chạy ấy hoạt động**. Phân biệt chúng là nền tảng để hiểu runtime của chương trình và phần mềm nói chung, không phụ thuộc vào ngôn ngữ lập trình hay một bộ runtime cụ thể.

## 1. Bốn khái niệm cần tách bạch

### Chương trình (program): logic và chỉ dẫn có thể được thực thi

**Chương trình** là tập hợp các chỉ dẫn hoặc logic được biểu diễn dưới dạng mà một hệ thống tính toán có thể xử lý để thực hiện công việc. Chương trình có thể tồn tại dưới dạng mã nguồn, mã máy, mã trung gian hoặc nội dung được một chương trình khác đọc và thực thi. Vì vậy, không phải chương trình nào cũng là một tệp thực thi độc lập.

Ví dụ: mã xử lý đơn hàng, một công cụ chuyển đổi ảnh, một tập lệnh tự động hóa hoặc chương trình điều khiển thiết bị. Khi mới nằm trên đĩa và chưa được chạy, chúng vẫn là chương trình.

### Phần mềm (software): sản phẩm hoặc hệ thống được cung cấp để sử dụng

**Phần mềm** là tập hợp có tổ chức của một hoặc nhiều chương trình cùng những thành phần phục vụ chức năng và việc sử dụng, như thư viện, tài nguyên giao diện, cấu hình, dữ liệu đi kèm hoặc tài liệu vận hành. Tùy quy mô, phần mềm có thể là một tiện ích rất nhỏ hoặc cả hệ thống gồm nhiều dịch vụ.

Chương trình nhấn mạnh **logic được thực thi**; phần mềm nhấn mạnh **sản phẩm hoặc hệ thống cung cấp chức năng**. Hai khái niệm có thể gần như trùng nhau trong một tiện ích đơn giản, nhưng không đồng nhất trong một hệ thống lớn. Cài đặt phần mềm chỉ có nghĩa là các thành phần cần thiết đã được đưa tới môi trường sử dụng; việc cài đặt tự nó không chứng minh phần mềm đang chạy.

### Tiến trình (process): một lần thực thi do hệ điều hành quản lý

Trên hệ thống có hệ điều hành hỗ trợ tiến trình, **tiến trình** là thực thể được hệ điều hành tạo và quản lý để thực thi chương trình. Nó mang trạng thái thay đổi theo thời gian, ví dụ không gian địa chỉ bộ nhớ, tài nguyên đang mở, quyền truy cập, thông tin lập lịch và một hay nhiều luồng thực thi.

Một chương trình có thể được khởi chạy nhiều lần để tạo **nhiều tiến trình khác nhau**. Các tiến trình có thể dùng chung mã chương trình trên đĩa nhưng có bộ nhớ, trạng thái và tài nguyên riêng theo cơ chế cô lập của hệ điều hành. Tiến trình thường có mã định danh như PID; PID chỉ nhận diện một tiến trình trong phạm vi và khoảng thời gian nhất định, và có thể được tái sử dụng sau khi tiến trình kết thúc.

**Luồng (thread)** là đơn vị thực thi bên trong tiến trình trên nhiều hệ điều hành hiện đại. Một tiến trình có thể có nhiều luồng chia sẻ phần lớn không gian địa chỉ của tiến trình. Nói chính xác hơn, CPU thực hiện các chỉ dẫn do các luồng hoặc đơn vị thực thi tương đương cung cấp; tiến trình là ranh giới quản lý tài nguyên, chứ không phải tệp chương trình hay chính CPU.

### Môi trường thực thi (execution environment): những điều kiện và dịch vụ lúc chạy

**Môi trường thực thi** là tập hợp các điều kiện, tài nguyên và dịch vụ mà chương trình dựa vào khi hoạt động. Tùy hệ thống, môi trường có thể bao gồm:

- **Nền tảng:** phần cứng hoặc CPU, hệ điều hành, các giao diện và cơ chế truy cập tài nguyên.
- **Thành phần hỗ trợ thực thi:** bộ nạp chương trình, thư viện dùng chung, dịch vụ hệ thống, và máy ảo hoặc bộ thông dịch nếu cách chạy chương trình cần đến chúng.
- **Cấu hình và đầu vào:** tham số khởi chạy, biến môi trường, tệp cấu hình, đường dẫn, dữ liệu được cung cấp và các dịch vụ phụ thuộc.
- **Điều kiện vận hành:** quyền người dùng, giới hạn bộ nhớ/CPU, khả năng truy cập tệp và mạng, cổng mạng, thời gian và trạng thái các tài nguyên bên ngoài.

Môi trường thực thi không nhất thiết là một chương trình riêng hay một sản phẩm mang tên “Runtime”. Nó là **bối cảnh thực tế trong đó các chỉ dẫn được thực hiện**. Một phần môi trường thuộc về máy chủ hoặc hệ điều hành; một phần thuộc về cách triển khai hoặc cấu hình riêng cho từng lần chạy.

## 2. So sánh theo bản chất và vòng đời

| Góc nhìn | Chương trình | Phần mềm | Tiến trình | Môi trường thực thi |
| --- | --- | --- | --- | --- |
| Câu hỏi nhận diện | **Chạy logic gì?** | **Cung cấp chức năng gì?** | **Lần chạy nào đang tồn tại?** | **Lần chạy hoạt động trong điều kiện nào?** |
| Bản chất | Chỉ dẫn/logic có thể thực thi | Sản phẩm/hệ thống gồm các thành phần | Thực thể thực thi có trạng thái trên hệ điều hành | Tập hợp nền tảng, dịch vụ và điều kiện khi chạy |
| Cách tồn tại | Có thể được lưu mà không chạy | Có thể được cài/triển khai mà không chạy | Được tạo, hoạt động rồi kết thúc | Có sẵn hoặc được chuẩn bị, thay đổi theo máy và lần chạy |
| Đơn vị thường dùng để nhận diện | Mã nguồn, tệp hoặc phiên bản chương trình | Gói cài đặt, bản phát hành, dịch vụ/hệ thống | PID, trạng thái, thời điểm bắt đầu, tài nguyên | Hệ điều hành, kiến trúc, thư viện, cấu hình, quyền, giới hạn |
| Khi dừng chạy | Mã chương trình vẫn có thể còn | Phần mềm vẫn có thể được cài | Tiến trình kết thúc, bộ nhớ/tài nguyên thường được thu hồi | Nhiều điều kiện vẫn còn, một số chỉ tồn tại trong lần chạy |

Đặc biệt, quan hệ giữa chúng **không phải một–một**:

- Một phần mềm có thể chứa nhiều chương trình; một chương trình cũng có thể gần như là toàn bộ một phần mềm đơn giản.
- Một chương trình có thể tạo ra nhiều tiến trình khi được khởi chạy nhiều lần. Một phần mềm lớn còn có thể vận hành bằng nhiều tiến trình thuộc nhiều chương trình khác nhau.
- Một tiến trình có thể nạp và thực thi mã từ nhiều thành phần, chẳng hạn thư viện hoặc plugin; điều đó không làm mỗi thành phần trở thành một tiến trình riêng.
- Nhiều tiến trình có thể sử dụng cùng một môi trường nền tảng nhưng nhận cấu hình, quyền hoặc giới hạn tài nguyên khác nhau.

## 3. Từ chương trình được lưu trữ đến lần chạy thực tế

Sơ đồ sau mô tả trường hợp thông dụng khi phần mềm chạy trên hệ điều hành có quản lý tiến trình. Đây là mô hình khái niệm; chi tiết tạo tiến trình, nạp mã và khởi tạo có thể khác nhau giữa các hệ thống.

```mermaid
flowchart TD
    A["Chương trình: mã và logic"] --> B["Đóng gói / cung cấp phần mềm"]
    B --> C["Cài đặt hoặc triển khai"]
    C --> D{"Có yêu cầu khởi chạy?"}
    D -->|"Chưa"| E["Phần mềm tồn tại nhưng chưa có lần chạy này"]
    D -->|"Có"| F["Hệ thống tạo và chuẩn bị lần chạy"]
    G["Môi trường: nền tảng, thư viện, cấu hình, quyền, tài nguyên"] --> F
    F --> H["Tiến trình A: trạng thái và tài nguyên riêng"]
    F --> I["Tiến trình B: nếu khởi chạy thêm"]
    H --> J["Kết thúc: giải phóng tài nguyên tiến trình"]
    I --> J
```

Trong một lần khởi chạy điển hình, hệ thống thực thi làm những công việc sau (thứ tự chi tiết tùy nền tảng):

1. **Nhận yêu cầu chạy:** người dùng, bộ lập lịch hoặc một dịch vụ khác yêu cầu khởi động chương trình.
2. **Thiết lập ngữ cảnh thực thi:** hệ điều hành hoặc hệ thống chủ quản chuẩn bị không gian bộ nhớ, quyền, tài nguyên và thông tin cần thiết cho lần chạy.
3. **Nạp và khởi tạo:** mã cùng các thành phần phụ thuộc cần thiết được chuẩn bị; các tham số và cấu hình được áp dụng.
4. **Thực thi:** các chỉ dẫn được thực hiện, chương trình tương tác với bộ nhớ, tệp, mạng, người dùng hoặc dịch vụ khác; trạng thái có thể thay đổi liên tục.
5. **Kết thúc:** tiến trình có thể hoàn thành bình thường, bị dừng hoặc gặp lỗi; hệ thống thu hồi tài nguyên thuộc tiến trình theo cơ chế của nó.

Mã hoặc gói phần mềm thường **không biến mất** khi tiến trình kết thúc. Ngược lại, dữ liệu chỉ nằm trong bộ nhớ của tiến trình thường mất đi khi tiến trình dừng, trừ khi đã được lưu vào nơi bền vững như tệp hoặc cơ sở dữ liệu. Đây là lý do **khởi động lại tiến trình** khác với **cài đặt lại phần mềm**, và **trạng thái trong RAM** khác với **dữ liệu lưu trữ lâu dài**.

## 4. “Runtime” liên hệ với bốn khái niệm như thế nào?

Từ *runtime* được dùng theo một vài nghĩa có liên quan. Để hiểu runtime của chương trình và phần mềm nói chung, cần nhìn theo ngữ cảnh:

| Cách dùng | Nghĩa trong ngữ cảnh tổng quát | Ví dụ |
| --- | --- | --- |
| **Thời điểm chạy** (*at runtime*) | Giai đoạn các chỉ dẫn đang được thực hiện, khác với thời điểm viết, xây dựng hoặc triển khai | Lỗi chỉ xuất hiện khi chương trình xử lý dữ liệu đầu vào thực tế |
| **Môi trường chạy** (*runtime/execution environment*) | Các điều kiện và dịch vụ cần thiết cho lần thực thi | Hệ điều hành, thư viện, cấu hình, quyền và tài nguyên khả dụng |
| **Thành phần hỗ trợ chạy** (*runtime system*) | Phần mềm cơ sở cung cấp cơ chế thực thi trong những kiến trúc cần nó | Bộ nạp, thư viện chạy, máy ảo hoặc bộ thông dịch tùy nền tảng |

Vì thế, không nên mặc định “runtime” luôn là tên một bộ cài hoặc một phiên bản gắn với một ngôn ngữ lập trình. Phần mềm được biên dịch thành mã máy vẫn cần những điều kiện thực thi phù hợp; chương trình được thông dịch có thể chạy bên trong tiến trình của một chương trình chủ; và chương trình nhúng có thể thực thi trực tiếp trên thiết bị mà không có khái niệm tiến trình hệ điều hành như trên máy tính thông thường.

Đặc biệt, **container** hoặc **máy ảo** có thể là một phần của cách tổ chức môi trường thực thi, nhưng chúng không đồng nghĩa với tiến trình. Container thường cô lập và giới hạn các tiến trình trên nền kernel của máy chủ; máy ảo có thể cung cấp một hệ điều hành khách riêng. Cần xác định lớp nào đang được nói đến trước khi kết luận một chương trình “đang chạy ở đâu”.

## 5. Ví dụ xuyên suốt: dịch vụ xử lý đơn hàng

Giả sử một nhóm phát triển cung cấp phần mềm quản lý đơn hàng. Một thành phần của phần mềm là chương trình `order-service`, thực hiện logic nhận yêu cầu, kiểm tra dữ liệu và ghi đơn hàng.

**Trước khi chạy:** gói phần mềm đã được triển khai trên một máy chủ. Chương trình `order-service`, tệp cấu hình và các thành phần cần thiết nằm trên hệ thống lưu trữ. Lúc này **phần mềm đã có mặt**, dù chưa nhất thiết có tiến trình phục vụ yêu cầu.

**Khi chạy lần thứ nhất:** hệ thống khởi động `order-service` với cấu hình lắng nghe cổng `8101`. Giả sử hệ điều hành cấp PID `4201`; ta có một tiến trình mang trạng thái xử lý và các kết nối riêng.

**Khi chạy lần thứ hai:** cùng chương trình được khởi động thêm với cấu hình cổng `8102` và nhận PID `4202`. Hai tiến trình đều sử dụng logic của `order-service`, nhưng chúng có PID, bộ nhớ và các kết nối khác nhau. Số PID và cổng ở đây chỉ là ví dụ minh họa.

| Thành phần trong ví dụ | Thuộc khái niệm nào? | Vì sao? |
| --- | --- | --- |
| Logic kiểm tra và ghi đơn hàng trong `order-service` | **Chương trình** | Quy định các chỉ dẫn và thao tác sẽ thực thi |
| Gói quản lý đơn hàng cùng cấu hình, thư viện và tài nguyên | **Phần mềm** | Tập hợp các thành phần để cung cấp chức năng |
| Lần chạy có PID `4201` | **Tiến trình 1** | Một thực thể đang chạy, có trạng thái riêng |
| Lần chạy có PID `4202` | **Tiến trình 2** | Lần thực thi khác của cùng chương trình |
| Hệ điều hành, thư viện, quyền đọc dữ liệu, cổng mạng khả dụng và cấu hình khởi chạy | **Môi trường thực thi** | Quyết định những khả năng và điều kiện của từng lần chạy |

Nếu cổng `8102` đang bị chiếm, lần chạy thứ hai có thể không khởi động được hoặc khởi động rồi báo lỗi khi mở cổng, tùy cách chương trình được thiết kế. Điều này **không tự động có nghĩa mã chương trình hoặc gói phần mềm bị hỏng**: vấn đề có thể nằm ở điều kiện thực thi. Tương tự, một tiến trình vẫn hiện diện trong danh sách của hệ điều hành nhưng dịch vụ có thể không trả lời yêu cầu do kẹt xử lý hoặc mất kết nối đến cơ sở dữ liệu. **Tiến trình tồn tại** và **chức năng phần mềm hoạt động đúng** là hai nhận định khác nhau.

## 6. Khi mô hình “một chương trình tạo một tiến trình” không áp dụng trực tiếp

Mô hình tiến trình ở trên rất hữu ích, nhưng không được mở rộng máy móc sang mọi nền tảng:

- **Chương trình chạy bên trong chương trình chủ:** một tập lệnh được trình duyệt, bộ thông dịch hoặc ứng dụng chủ xử lý có thể dùng tiến trình đã tồn tại của chương trình chủ. Bản thân tập lệnh không bắt buộc tạo tiến trình hệ điều hành mới. Cấu trúc tiến trình cụ thể phụ thuộc thiết kế chương trình chủ.
- **Ứng dụng nhiều thành phần:** một ứng dụng đồ họa có thể dùng một hoặc nhiều tiến trình, cùng nhiều luồng; số cửa sổ hoặc số tác vụ không suy ra trực tiếp số tiến trình.
- **Thiết bị nhúng hoặc hệ thống không có hệ điều hành:** mã có thể chạy trực tiếp trên phần cứng, hoặc được một bộ lập lịch tác vụ quản lý mà không có tiến trình theo nghĩa PID và không gian địa chỉ riêng của hệ điều hành phổ thông. Vẫn có chương trình, lần thực thi và các điều kiện runtime.
- **Thư viện:** mã thư viện thường được gọi trong ngữ cảnh thực thi của chương trình khác. Có thêm một thư viện không đồng nghĩa có thêm một tiến trình.

Điểm chung của tất cả trường hợp là: **logic chương trình cần được thực thi trong một bối cảnh cụ thể**. “Tiến trình” chỉ là một cách tổ chức và quản lý lần thực thi khi nền tảng có cung cấp cơ chế đó.

## 7. Áp dụng khi quan sát và xử lý sự cố

Khi một phần mềm “không chạy”, hãy kiểm tra đúng lớp vấn đề thay vì dùng các khái niệm thay thế nhau:

1. **Phần mềm đã được triển khai chưa?** Có đủ thành phần, phiên bản, cấu hình và tài nguyên cần thiết không? Việc không thấy tiến trình chưa chứng minh phần mềm chưa được cài.
2. **Chương trình có thể được hệ thống thực thi không?** Tệp/mã có phù hợp kiến trúc và cách chạy không, có thiếu thành phần nạp hoặc phụ thuộc cần thiết không?
3. **Có lần thực thi nào được khởi tạo không?** Trên hệ có tiến trình, kiểm tra PID và trạng thái khởi động; nếu tiến trình thoát ngay, tìm nguyên nhân kết thúc.
4. **Môi trường có đáp ứng yêu cầu không?** Xem quyền truy cập, cấu hình, biến môi trường, đường dẫn, bộ nhớ, cổng mạng và dịch vụ phụ thuộc.
5. **Chức năng có hoạt động đúng trong lúc chạy không?** Theo dõi thông điệp lỗi, log, khả năng phục vụ yêu cầu, kết nối và trạng thái ứng dụng; có tiến trình không đồng nghĩa hệ thống khỏe mạnh.

Ví dụ, cùng một phiên bản chương trình chạy tốt trên máy A nhưng lỗi trên máy B có thể do thư viện, quyền truy cập hoặc cổng mạng khác nhau. Để tái hiện và xử lý lỗi, cần biết **chương trình/phiên bản nào**, **lần chạy nào** và **điều kiện runtime nào** đã tạo ra lỗi.

## 8. Tự kiểm tra cách phân biệt

**Tình huống 1:** Một ứng dụng đã cài đặt trên máy nhưng người dùng chưa mở và không có tiến trình nền liên quan. Có phần mềm và chương trình không? Có tiến trình ứng dụng đang chạy không?

**Trả lời:** Có phần mềm đã cài và có thể có các chương trình trong gói đó; chưa có tiến trình ứng dụng tương ứng với lần mở chưa xảy ra.

**Tình huống 2:** Hai tiến trình được tạo từ cùng một tệp chương trình nhưng chạy với cấu hình khác nhau. Đây là hai chương trình hay hai lần chạy?

**Trả lời:** Đây là hai tiến trình/lần thực thi của cùng chương trình; mỗi lần có trạng thái và điều kiện runtime có thể khác nhau.

**Tình huống 3:** Một tập lệnh được thực thi bên trong ứng dụng chủ. Có chắc phải xuất hiện một PID mới cho tập lệnh không?

**Trả lời:** Không. Tập lệnh có thể chạy trong tiến trình của ứng dụng chủ; cơ chế thực thi phụ thuộc nền tảng.

**Tình huống 4:** Chương trình được biên dịch trực tiếp thành mã máy có còn phụ thuộc runtime không?

**Trả lời:** Có, theo nghĩa tổng quát. Nó vẫn cần môi trường thực thi tương thích: phần cứng, cơ chế nạp, các dịch vụ hệ thống hoặc tài nguyên mà chương trình sử dụng. Nó không nhất thiết cần một máy ảo hay bộ runtime dành riêng cho ngôn ngữ.

**Ghi nhớ:** *Chương trình* trả lời “chỉ dẫn nào”; *phần mềm* trả lời “sản phẩm/hệ thống nào”; *tiến trình* trả lời “lần chạy nào trên hệ điều hành”; *môi trường thực thi* trả lời “chạy dưới những điều kiện nào”. Tách bốn câu hỏi này giúp hiểu đúng runtime, quan sát hoạt động và tìm nguyên nhân sự cố trên nhiều loại hệ thống.
