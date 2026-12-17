# Thiết kế các lớp nguồn, thu thập, xử lý, lưu trữ và phục vụ

Kiến trúc dữ liệu mô tả cách các trách nhiệm được tổ chức để dữ liệu đi từ nơi phát sinh đến nơi sử dụng. Một sơ đồ chỉ có tên công cụ chưa trả lời được ai chịu trách nhiệm về dữ liệu, lúc nào được phép công bố, dữ liệu nào dùng để chạy lại và hệ thống phản ứng ra sao khi một mắt xích thất bại.

Thiết kế theo các lớp **nguồn, thu thập, xử lý, lưu trữ và phục vụ** giúp làm rõ những ranh giới này. Các lớp là cách phân chia trách nhiệm logic; không bắt buộc phải triển khai thành năm dịch vụ hoặc năm cụm máy riêng. Một kho dữ liệu có thể vừa lưu bảng, thực thi xử lý SQL và phục vụ BI. Một nền tảng lakehouse có thể tổ chức bảng trên nền lưu trữ và cho nhiều bộ máy tính toán truy cập theo các cơ chế tương thích.

Trong chương kiến trúc dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Chuyển yêu cầu sử dụng thành trách nhiệm và hợp đồng giữa các lớp.
- Phân biệt luồng dữ liệu logic với cách triển khai công nghệ.
- Thiết kế đường dữ liệu bình thường, đường xử lý lỗi và đường tái xử lý.
- Đặt chất lượng, metadata, lineage, bảo mật và điều phối vào kiến trúc.
- Đánh giá một phương án thông qua tính đúng, độ mới, khả năng vận hành và chi phí.

## 1. Bắt đầu từ đầu ra cần phục vụ

Trước khi chọn thành phần, cần làm rõ sản phẩm dữ liệu:

- Ai hoặc ứng dụng nào sử dụng?
- Kết quả dùng để quyết định hoặc thực hiện điều gì?
- Một dòng trong đầu ra đại diện cho đối tượng nào?
- Dữ liệu phải mới đến đâu và truy vấn phải phản hồi thế nào?
- Cần giữ lịch sử, điều chỉnh quá khứ và chạy lại trong phạm vi nào?
- Người dùng nào được xem chi tiết, người dùng nào chỉ được xem tổng hợp?
- Khi chưa đủ dữ liệu, hệ thống phải dừng công bố hay thể hiện trạng thái nào?

Ví dụ, “báo cáo đơn hàng hằng ngày” và “bảng theo dõi đơn đang chờ xử lý cập nhật trong vài phút” có thể dùng chung nguồn nhưng không nhất thiết dùng cùng bảng đầu ra, cách cập nhật hoặc tài nguyên truy vấn.

Thiết kế có thể đi ngược từ lớp phục vụ để xác định nhu cầu, trong khi đường dữ liệu thực tế đi từ nguồn đến các đầu ra. Cách làm này tránh thu thập mọi thứ trước rồi mới tìm người sử dụng.

## 2. Nhìn các lớp theo trách nhiệm

| Lớp | Trách nhiệm chính | Đầu ra hoặc cam kết với lớp sau |
| --- | --- | --- |
| Nguồn | Tạo và quản lý dữ liệu trong ngữ cảnh ban đầu | Ngữ nghĩa, khóa, cách truy xuất, đặc điểm thay đổi |
| Thu thập | Đưa dữ liệu vào phạm vi nền tảng kiểm soát | Dữ liệu tiếp nhận có metadata, phạm vi bao phủ và vị trí đọc |
| Xử lý | Chuẩn hóa và chuyển dữ liệu thành mô hình có nghĩa | Đầu ra đúng grain, quy tắc, chất lượng và phiên bản logic |
| Lưu trữ | Giữ dữ liệu cùng cấu trúc và vòng đời phù hợp | Khả năng truy cập, cập nhật, khôi phục và tái sử dụng theo hợp đồng |
| Phục vụ | Cung cấp dữ liệu phù hợp với người hoặc ứng dụng tiêu thụ | Giao diện, định nghĩa, quyền, độ mới và trạng thái công bố |

Lưu trữ không chỉ là một bước ở giữa nguồn và xử lý. Nó hỗ trợ nhiều điểm trong đường đi: dữ liệu vừa tiếp nhận, dữ liệu chuẩn hóa, mô hình nghiệp vụ và kết quả phục vụ đều có thể được lưu bền vững.

```mermaid
flowchart LR
    S[Nguồn: cơ sở dữ liệu, API, tệp, sự kiện] --> I[Thu thập]
    I --> R[(Lưu dữ liệu tiếp nhận)]
    R --> P[Xử lý và chuẩn hóa]
    P --> C[(Lưu bảng chuẩn hóa và nghiệp vụ)]
    C --> T[Xây dữ liệu phục vụ]
    T --> M[(Lưu bảng hoặc phiên bản phục vụ)]
    M --> V[SQL, BI, API, chia sẻ dữ liệu]
    C --> V
    R -. Đọc lại .-> P
    C -. Tái tính .-> T
```

Sơ đồ là một cách tổ chức điển hình, không phải yêu cầu mọi hệ thống đều có đủ từng vùng vật lý. Với nguồn nhỏ, một nền tảng có thể thực hiện nhiều trách nhiệm trong cùng môi trường. Điều cần giữ rõ là ý nghĩa dữ liệu, quyền ghi, điều kiện chuyển lớp và khả năng khôi phục.

## 3. Thiết kế lớp nguồn: hiểu ngữ nghĩa và giới hạn

Lớp nguồn có thể nằm ngoài quyền kiểm soát của nhóm dữ liệu. Nó có mục tiêu riêng: hệ thống giao dịch phục vụ ứng dụng, một đối tác cung cấp tệp, hoặc thiết bị phát sinh sự kiện. Kiến trúc phải tôn trọng giới hạn của nguồn thay vì giả định có thể đọc bất cứ lúc nào với bất kỳ tải nào.

### 3.1. Lập hợp đồng nguồn

Với mỗi nguồn, cần ghi nhận:

| Nội dung | Câu hỏi cần xác minh |
| --- | --- |
| Chủ sở hữu | Ai giải thích và thông báo thay đổi nguồn? |
| Đối tượng dữ liệu | Đây là trạng thái, thay đổi trạng thái hay sự kiện nghiệp vụ? |
| Khóa và quan hệ | Khóa duy nhất trong phạm vi nào, quan hệ có thể thay đổi không? |
| Thời gian | Cột nào là thời gian có hiệu lực, thời gian ghi nguồn, múi giờ nào? |
| Thay đổi | Có update, delete, bản ghi gửi lại, chỉnh sửa ngược thời gian không? |
| Truy xuất | Snapshot, truy vấn tăng dần, CDC, API, tệp hay luồng sự kiện? |
| Giới hạn | Tải đọc, hạn mức API, cửa sổ xuất, độ trễ và thời gian lưu nhật ký? |
| Cấu trúc | Lược đồ, kiểu, đơn vị, phiên bản và cơ chế thông báo thay đổi? |
| Mức đầy đủ | Làm thế nào biết một phạm vi dữ liệu đã được giao đủ? |

Một khóa tăng dần có thể giúp lấy bản ghi mới nhưng không tự giúp nhận biết sửa và xóa bản ghi cũ. Tương tự, thời điểm tiếp nhận không tự thay thế được thứ tự phiên bản tại nguồn.

### 3.2. Bảo vệ hệ thống nguồn

Một truy vấn quét bảng giao dịch lớn mỗi phút có thể gây ảnh hưởng đến ứng dụng. Tùy khả năng nguồn, phương án có thể là xuất tăng dần, đọc từ một nguồn sao chép được phép, CDC hoặc nhận tệp do nguồn chuẩn bị.

Mỗi cách có đánh đổi. Đọc từ bản sao có thể giảm tải một điểm nhưng cần hiểu độ trễ sao chép. CDC cần cơ chế nạp trạng thái ban đầu và tiếp tục thay đổi nhất quán. API có thể có phân trang và hạn mức; tệp có thể cần dấu hiệu giao hoàn tất để tránh đọc khi chưa ghi xong.

Không được chọn cơ chế chỉ vì nhóm đã có sẵn connector. Khả năng kết nối phải phù hợp ngữ nghĩa và giới hạn vận hành.

## 4. Thiết kế lớp thu thập: tiếp nhận có thể kiểm chứng và khôi phục

Thu thập chịu trách nhiệm vận chuyển dữ liệu cùng thông tin đủ để tiếp tục, đối soát và đọc lại. Những biến đổi tại đây nên phục vụ việc tiếp nhận an toàn: giải nén, kiểm tra cấu trúc ban đầu, gắn metadata hoặc loại bỏ trường không được phép đưa vào nền tảng theo chính sách.

Không nên giấu các quy tắc tính chỉ số trong nhiều connector mà thiếu quản lý phiên bản và tài liệu. Nếu một quy tắc nghiệp vụ phải thực hiện sớm vì yêu cầu cụ thể, cần xem nó như một biến đổi có hợp đồng và kiểm tra rõ ràng.

### 4.1. Phong bì metadata

Dữ liệu tiếp nhận thường cần đi cùng các trường như:

```text
source_system       hệ thống phát sinh
source_object       bảng, đối tượng, luồng hoặc tệp nguồn
source_key          khóa bản ghi nếu có
source_version      phiên bản hoặc thứ tự thay đổi nếu nguồn hỗ trợ
operation           insert, update, delete hoặc loại sự kiện
source_event_time   thời gian theo hợp đồng nguồn
source_position     vị trí đọc có thể dùng để tiếp tục
schema_version      phiên bản cấu trúc khi có
batch_id            mã phạm vi hoặc lần tiếp nhận
ingested_at         thời điểm nền tảng nhận dữ liệu
```

Tên trường chỉ là minh họa; có thể dùng cấu trúc metadata riêng của hệ thống. Không phải nguồn nào cũng cung cấp mọi trường. Nếu thiếu thông tin cần để chọn trạng thái mới nhất hoặc nhận biết xóa, kiến trúc phải ghi rõ giới hạn hoặc bổ sung cơ chế khác.

### 4.2. Điểm đọc, ghi bền vững và khôi phục

Một luồng nạp cần xác định khi nào được phép tiến checkpoint. Nếu tiến mốc trước khi dữ liệu được lưu theo thiết kế, lỗi ở bước ghi có thể làm mất phạm vi đã bỏ qua. Nếu ghi thành công nhưng chưa tiến mốc, lần chạy sau có thể nhận lại dữ liệu; hệ thống cần xử lý việc nhận lại mà không tạo sai kết quả.

Do đó, mục tiêu không chỉ là giảm trùng lặp. Thiết kế phải bảo đảm phối hợp giữa nguồn, điểm lưu và trạng thái lần chạy phù hợp cơ chế nền tảng. Nhận dữ liệu ít nhất một lần rồi khử trùng hoặc cập nhật theo khóa là một cách thường dùng, nhưng phải xác định rõ khóa và ngữ nghĩa lặp lại.

Đọc lại từ nguồn chỉ khả thi trong cửa sổ nguồn còn giữ dữ liệu cần thiết. Nếu gián đoạn vượt cửa sổ đó, có thể cần nạp lại trạng thái nền hoặc một quy trình phục hồi khác.

### 4.3. Theo lô, lô nhỏ và liên tục

Các cách này khác nhịp tiếp nhận và xử lý, không phải mức độ quan trọng của chất lượng. Luồng theo lô cần nhận biết một đợt đã hoàn tất; luồng liên tục cần xử lý tiến độ, dữ liệu đến muộn và trạng thái đang thay đổi.

Chọn nhịp theo nhu cầu đầu cuối. Một pipeline chạy mỗi phút không tạo ra dữ liệu mới mỗi phút nếu nguồn chỉ giao tệp mỗi ngày.

## 5. Thiết kế lớp lưu trữ: có mục đích cho từng vùng

Tách lớp lưu trữ theo mức độ xử lý giúp giới hạn quyền ghi và làm rõ nơi bắt đầu chạy lại. Một cách tổ chức phổ biến gồm:

| Vùng | Ý nghĩa | Quy tắc thiết kế đáng chú ý |
| --- | --- | --- |
| Tiếp nhận hoặc gốc | Dữ liệu gần biểu diễn nguồn, có metadata | Giữ đủ để truy vết và tái xử lý trong phạm vi cho phép |
| Chuẩn hóa | Kiểu, khóa, đơn vị, thời gian và thay đổi đã được diễn giải | Hợp đồng cấu trúc và grain ổn định hơn nguồn |
| Nghiệp vụ | Thực thể, quan hệ và mô hình dùng lại | Định nghĩa được chấp nhận, lịch sử phù hợp |
| Phục vụ | Bảng, view hoặc cấu trúc tối ưu cho cách tiêu thụ | Quyền, độ mới, hiệu năng và phiên bản giao diện |

Các tên bronze, silver hoặc gold có thể được dùng để mô tả những mức tương tự. Tên vùng không tự bảo đảm dữ liệu đã đúng; cần quy tắc chuyển vùng và kiểm tra thực tế.

### 5.1. Phân biệt phương tiện, định dạng và bảng

Object storage là một cách lưu đối tượng. Parquet là định dạng tệp theo cột. Một định dạng bảng cùng catalog và bộ máy tương thích có thể bổ sung cách quản lý phiên bản, cập nhật và trạng thái bảng theo khả năng của chúng.

Chỉ đặt nhiều tệp vào một thư mục không tự tạo ra đầy đủ cơ chế giao dịch hoặc kiểm soát đọc-ghi đồng thời. Kho dữ liệu có thể quản lý nhiều chi tiết này cho người dùng, nhưng kiến trúc vẫn cần hiểu những bảo đảm được cung cấp và phạm vi của chúng.

Đặc biệt, cập nhật thành công một bảng không đồng nghĩa nhiều bảng liên quan đã được công bố nhất quán. Nếu người dùng cần một bộ dữ liệu cùng thời điểm chốt, cần thiết kế cơ chế công bố tương ứng.

### 5.2. Vòng đời và dữ liệu nhạy cảm

Giữ dữ liệu gốc giúp sửa lỗi và chạy lại, nhưng không có nghĩa là giữ mọi trường vô thời hạn. Mỗi vùng cần chính sách thời gian lưu, quyền, xóa, snapshot và các ngoại lệ phục vụ khôi phục theo yêu cầu được chấp nhận.

Các bản sao, tệp xuất, bộ nhớ đệm và dữ liệu dẫn xuất cũng cần được tính vào phạm vi quản trị. Một trường nhạy cảm đã bị loại khỏi vùng gốc vẫn có thể tồn tại ở bảng phục vụ nếu quy trình chưa xem xét đường đi đầy đủ.

## 6. Thiết kế lớp xử lý: đúng ngữ nghĩa trước khi tối ưu

Lớp xử lý biến dữ liệu tiếp nhận thành các mô hình có thể dùng. Một chuỗi trách nhiệm thường gồm:

1. Kiểm tra dữ liệu có đọc được và có trường cần thiết.
2. Chuẩn hóa kiểu, đơn vị và thời gian.
3. Nhận biết bản ghi trùng và diễn giải phiên bản.
4. Áp dụng insert, update, delete hoặc ngữ nghĩa sự kiện.
5. Kết hợp dữ liệu tham chiếu và lịch sử thuộc tính.
6. Xây thực thể hoặc mô hình nghiệp vụ.
7. Tính chỉ số và tổng hợp theo grain đầu ra.
8. Kiểm tra trước khi công bố.

### 6.1. Grain và thứ tự biến đổi

Giả sử nguồn phát nhiều thay đổi cho một đơn hàng. Bảng thay đổi có một dòng cho mỗi thay đổi nhận được, còn bảng hiện hành có một dòng cho mỗi đơn. Hai bảng cần quy tắc xử lý khác nhau.

Nếu muốn tính đơn hiện đang thanh toán, phải chọn trạng thái hiện hành đúng trước khi lọc `PAID`. Lọc bỏ trạng thái `CANCELLED` ở dữ liệu thay đổi trước khi chọn phiên bản có thể giữ lại một phiên bản đã thanh toán cũ.

Tương tự, khi nối đơn với nhiều dòng hàng, tổng tiền đơn có thể bị lặp. Trước khi tối ưu bộ máy tính toán, cần bảo đảm grain và phép nối đúng ý nghĩa.

### 6.2. ETL và ELT trong thiết kế lớp

Với ETL, biến đổi chính diễn ra trước khi nạp vào đích phục vụ được xét. Với ELT, dữ liệu được nạp vào nền tảng đích trước rồi mới thực hiện phần biến đổi chính tại đó. Một hệ thống có thể phối hợp cả hai tùy lớp và yêu cầu.

Dù chọn cách nào, cần giữ rõ nguồn đầu vào, quy tắc và nơi lưu kết quả. Việc xử lý trong cùng một kho dữ liệu không làm mất ranh giới logic giữa bảng tiếp nhận, mô hình chuẩn hóa và sản phẩm được công bố.

### 6.3. Phân công công cụ theo trách nhiệm

- **dbt** có thể hỗ trợ tổ chức mô hình biến đổi, quan hệ phụ thuộc, kiểm thử và tài liệu trong những môi trường được hỗ trợ. Bộ máy tính toán của nền tảng thực thi phần công việc tương ứng.
- **Spark** có thể thực hiện tính toán phân tán cho các kiểu xử lý phù hợp, đọc từ nguồn và ghi vào đích được cấu hình.
- **Công cụ điều phối** quản lý lịch, phụ thuộc và trạng thái tác vụ; điều kiện dữ liệu đầy đủ cần được định nghĩa riêng.

Không phải hệ thống nào cũng cần cả ba như những sản phẩm độc lập. Chọn công cụ cần tính đến khối lượng, kỹ năng, khả năng tích hợp và công việc vận hành.

## 7. Thiết kế lớp phục vụ theo người tiêu thụ

Lớp phục vụ là ranh giới công bố của sản phẩm dữ liệu. Nó nên cung cấp những giao diện có nghĩa và có thể sử dụng, thay vì buộc mọi người đọc trực tiếp dữ liệu gốc.

| Nhu cầu | Giao diện có thể phù hợp | Điểm phải làm rõ |
| --- | --- | --- |
| Phân tích linh hoạt | Bảng, view, SQL | Grain, mô tả, khả năng kết hợp, quyền |
| Theo dõi chỉ số định kỳ | Dashboard, lớp chỉ số | Định nghĩa thống nhất, thời điểm chốt, trạng thái cập nhật |
| Ứng dụng nội bộ | API hoặc cấu trúc phục vụ riêng | Độ trễ, tính sẵn sàng, hợp đồng phản hồi |
| Trao đổi với bên nhận xác định | Tệp hoặc giao diện chia sẻ | Lịch giao, cấu trúc, xác nhận hoàn tất |
| Huấn luyện mô hình | Tập dữ liệu theo thời điểm | Lịch sử, nhãn, thông tin đã có tại thời điểm cần xét |

Tốc độ truy vấn, độ mới dữ liệu và độ đầy đủ là các đặc tính khác nhau. Một truy vấn trả nhanh có thể đọc bảng cũ; một bảng cập nhật liên tục có thể chưa đủ dữ liệu cho một khoảng nghiệp vụ đã chốt.

### 7.1. Công bố là một hành động có điều kiện

Cần xác định khi nào đầu ra được coi là sẵn sàng:

- Đầu vào đã đáp ứng điều kiện bao phủ cần thiết.
- Các biến đổi đã hoàn tất trong phạm vi cần công bố.
- Kiểm tra bắt buộc đã đạt hoặc ngoại lệ đã được xử lý theo quy tắc.
- Metadata về thời điểm, phiên bản và giới hạn đã được cập nhật.
- Người dùng không nhận một phần kết quả như thể đó là sản phẩm hoàn tất.

Tùy nền tảng, có thể dùng bảng tạm, hoán đổi đối tượng, phiên bản dữ liệu hoặc cơ chế chỉ định bản công bố hiện hành. Không nên hứa cập nhật nguyên tử cho nhiều đối tượng nếu nền tảng và thiết kế chưa cung cấp bảo đảm đó.

## 8. Thiết kế hợp đồng ở ranh giới lớp

Một hợp đồng dữ liệu mô tả điều lớp cung cấp cam kết và điều lớp nhận có thể dựa vào. Nó giúp giới hạn phụ thuộc vào chi tiết triển khai.

| Nội dung hợp đồng | Ví dụ |
| --- | --- |
| Ý nghĩa và grain | Một dòng đại diện cho một đơn hiện hành |
| Khóa và quan hệ | `order_id` duy nhất trong phạm vi sản phẩm |
| Cấu trúc | Tên trường, kiểu, khả năng rỗng, đơn vị |
| Thay đổi | Phiên bản lớn hơn thay phiên bản nhỏ; có cách thể hiện xóa |
| Thời gian | Múi giờ nghiệp vụ, thời gian có hiệu lực, thời điểm cập nhật |
| Chất lượng | Khóa không rỗng, không trùng ở grain đã công bố |
| Bao phủ và độ mới | Phạm vi đã tiếp nhận hoặc được chốt, cách đo độ trễ |
| Quyền và sở hữu | Nhóm được sử dụng, chủ sở hữu, đầu mối hỗ trợ |
| Tương thích | Cách báo thay đổi, phiên bản mới và kế hoạch chuyển đổi |

Thêm một cột có thể ít ảnh hưởng trong một giao diện nhưng vẫn gây lỗi ở bên nhận dùng schema cố định. Vì vậy tính tương thích cần được đánh giá theo hợp đồng và cách tiêu thụ thực tế, không chỉ theo loại thao tác kỹ thuật.

## 9. Các năng lực xuyên suốt không nên bị bỏ ngoài sơ đồ

### 9.1. Điều phối và trạng thái dữ liệu

Điều phối phải xét phụ thuộc dữ liệu. Một bảng tổng hợp không nên được công bố chỉ vì tác vụ thu thập trả mã thành công; cần biết đợt dữ liệu tương ứng đã đáp ứng điều kiện đầu vào.

Nên phân biệt trạng thái như đã nhận, đã lưu bền vững, đã xử lý, đã kiểm tra và đã công bố. Chúng không nhất thiết là một máy trạng thái chung cho mọi hệ thống, nhưng sự phân biệt giúp tránh đồng nhất hoàn thành tác vụ với sẵn sàng sử dụng.

### 9.2. Metadata và lineage

Metadata giúp hiểu dữ liệu và trách nhiệm; lineage giúp theo dõi quan hệ từ nguồn đến đầu ra. Cần ghi được nguồn, phiên bản mô hình, lần chạy, phạm vi dữ liệu và sản phẩm bị tác động trong mức cần thiết.

Nếu lineage chỉ thu được ở các mô hình dbt, những đoạn xử lý ngoài hệ thống đó vẫn cần được bổ sung hoặc ghi rõ là chưa được bao phủ. Không nên kết luận một bảng không có bên sử dụng chỉ vì công cụ chưa quan sát được đường xuất thủ công.

### 9.3. Quan sát, bảo mật và DataOps

Quan sát cần bao phủ trạng thái tác vụ, độ mới, khối lượng, tỷ lệ lỗi, chi phí và điều kiện chất lượng quan trọng. Cảnh báo cần có người nhận cùng hành động phù hợp.

Quyền cần được thực thi ở các điểm lưu và cung cấp. Tài khoản thu thập không nên tự có quyền quản trị mọi vùng; người xem BI không mặc nhiên được đọc payload gốc. Thông tin xác thực cần được quản lý bằng cơ chế dành cho bí mật.

DataOps kết nối mã, cấu hình, kiểm tra, triển khai, giám sát và phục hồi thành quy trình có thể lặp lại. Sửa mã không tự sửa dữ liệu đã tính sai; kiến trúc phải có đường tái xử lý và công bố lại.

## 10. Ví dụ thiết kế: hai sản phẩm từ dữ liệu đơn hàng

Tình huống sau là giả định để học thiết kế. Một doanh nghiệp cần:

- **P01 — phân tích hằng ngày:** bảng theo ngày-cửa hàng và dashboard trước cuộc họp sáng; có lịch sử 24 tháng.
- **P02 — theo dõi vận hành:** danh sách đơn hiện đang chờ một bước xử lý; mục tiêu dữ liệu có thể truy vấn trong năm phút kể từ thay đổi tại nguồn, theo phạm vi đo đã thống nhất.

Nguồn giả định có:

- Cơ sở dữ liệu đơn hàng với khóa ổn định, phiên bản thay đổi và cách thể hiện xóa.
- Cơ chế nạp trạng thái ban đầu và tiếp tục thay đổi được phối hợp nhất quán.
- Danh mục cửa hàng có lịch sử vùng quản lý đủ cho P01.
- Khả năng cung cấp thay đổi với độ trễ tương thích mục tiêu P02, cần được đo kiểm.

Nếu nguồn không có những khả năng này, phương án phải được điều chỉnh. Không thể bảo đảm độ mới năm phút bằng việc chỉ tăng tài nguyên ở lớp xử lý.

### 10.1. Kiến trúc logic đề xuất

```mermaid
flowchart LR
    S1[Đơn hàng: trạng thái nền và thay đổi] --> I1[Thu thập có vị trí nguồn]
    S2[Danh mục cửa hàng có lịch sử] --> I2[Thu thập theo lịch]
    I1 --> R[(Vùng tiếp nhận có metadata)]
    I2 --> R
    R --> N[Chuẩn hóa và áp dụng thay đổi]
    N --> C[(Đơn hàng hiện hành và lịch sử cần thiết)]
    N --> D[(Danh mục có hiệu lực)]
    C --> A[Mô hình phân tích ngày-cửa hàng]
    D --> A
    A --> P1[Bảng đã kiểm tra và dashboard P01]
    C --> O[Mô hình trạng thái vận hành]
    O --> P2[Giao diện hoặc bảng phục vụ P02]
```

Phương án dùng chung dữ liệu có ngữ nghĩa rõ rồi tách phần phục vụ theo nhu cầu. P01 có thể sử dụng mô hình SQL được tổ chức bằng dbt nếu nền tảng phù hợp. Một số bước chuẩn hóa hoặc xử lý khối lượng lớn có thể dùng Spark khi có lý do. Đây là các lựa chọn triển khai, không phải điều kiện để sơ đồ logic hợp lệ.

Nếu P02 cần giao diện truy cập có đặc điểm khác lớp phân tích, có thể có cấu trúc lưu riêng. Khi đó phải quản lý đồng bộ, quyền, chi phí và cách đối soát với trạng thái chuẩn, thay vì coi bản sao phục vụ là một hệ thống không liên quan.

### 10.2. Phân chia trách nhiệm

| Thành phần | Hợp đồng chính trong ví dụ |
| --- | --- |
| Thu thập đơn | Giữ đủ thay đổi cùng vị trí nguồn, diễn giải được lần gửi lại |
| Vùng tiếp nhận | Có dữ liệu và metadata để tái xử lý trong cửa sổ đã chấp nhận |
| Bảng đơn chuẩn hóa | Một dòng hiện hành mỗi đơn, chọn đúng phiên bản, xử lý xóa đúng quy tắc |
| Lịch sử cần thiết | Đủ để phân tích hoặc tái hiện theo nhu cầu đã được xác định |
| Danh mục cửa hàng | Xác định được vùng có hiệu lực tại thời điểm nghiệp vụ cần dùng |
| P01 | Grain ngày-cửa hàng, chỉ số thống nhất, có thời điểm chốt và trạng thái hoàn tất |
| P02 | Grain và tiêu chí chọn đơn rõ, có thời điểm phản ánh thay đổi và trạng thái khi chậm |

Bảng hiện hành không tự cung cấp mọi lịch sử. Nếu P01 cần trạng thái đơn tại một thời điểm chốt trước đây, phải giữ lịch sử hoặc snapshot đủ dùng, thay vì chỉ đọc trạng thái mới nhất hôm nay.

### 10.3. Phân bổ thời gian cho mục tiêu năm phút

Một ngân sách thời gian tham khảo cho P02 có thể là:

| Chặng | Thời gian dự kiến, giây |
| --- | ---: |
| Thay đổi tại nguồn đến khả dụng cho cơ chế đọc | 60 |
| Thu thập và lưu bền vững | 45 |
| Chuẩn hóa và cập nhật mô hình | 90 |
| Kiểm tra điều kiện công bố | 30 |
| Cập nhật giao diện phục vụ hoặc bộ nhớ đệm liên quan | 45 |
| Biên còn lại | 30 |
| **Tổng** | **300** |

Các con số là giả định thiết kế để nhận diện chặng cần kiểm soát, không phải kết quả đo hay bảo đảm mặc định. Thời gian chờ hàng đợi cần được tính trong các chặng liên quan. Nếu dùng mục tiêu theo phân vị, phải đo phân phối độ trễ đầu cuối; cộng các phân vị riêng từng chặng không tự tạo ra cùng phân vị cho toàn tuyến.

Độ trễ P02 được đo từ thời điểm thay đổi được nguồn ghi nhận theo hợp đồng đến lúc kết quả tương ứng thực sự có thể được truy vấn tại giao diện phục vụ. Cần thống nhất phạm vi tải, tình huống và cách đo trước khi nghiệm thu.

## 11. Thiết kế đường lỗi và đường chạy lại

Một sơ đồ chỉ có mũi tên thuận chưa đủ cho vận hành. Với từng ranh giới, cần hỏi dữ liệu có thể ở trạng thái nào khi lỗi và lần chạy sau tiếp tục ra sao.

| Tình huống | Hành vi cần thiết kế |
| --- | --- |
| Nguồn ngừng cung cấp | Phát hiện độ trễ, giữ vị trí đọc, thể hiện trạng thái đầu ra |
| Ghi tiếp nhận thành công nhưng chưa tiến checkpoint | Có thể đọc lại mà không tạo tác dụng sai ở đầu ra |
| Payload không đọc được | Cách ly có lý do và metadata; không âm thầm coi phạm vi đã đủ |
| Schema thay đổi không tương thích | Ngăn phần xử lý có rủi ro, xác định sản phẩm bị ảnh hưởng, phối hợp nguồn |
| Kiểm tra nghiệp vụ thất bại | Không công bố như đầu ra hoàn tất; điều tra theo chủ sở hữu được giao |
| Ghi bảng phục vụ thất bại | Giữ hoặc xác định bản công bố còn dùng được theo thiết kế |
| Dữ liệu đến muộn | Cập nhật đúng ngày hoặc thực thể bị ảnh hưởng theo chính sách |
| Cần sửa logic quá khứ | Xác minh đầu vào còn đủ, tái tính, kiểm tra và công bố lại |

Tái xử lý có thể bắt đầu từ vùng tiếp nhận hoặc một lớp đã chuẩn hóa, tùy loại lỗi. Lỗi cách đọc payload thường cần dữ liệu gốc; lỗi công thức tổng hợp có thể chỉ cần bảng nghiệp vụ đủ chi tiết. Giữ đầu ra 24 tháng không tự bảo đảm có thể chạy lại từ dữ liệu gốc cho 24 tháng.

Cần kiểm soát xung đột giữa backfill và luồng đang chạy. Một lần chạy lại dùng trạng thái cũ không được vô tình ghi đè trạng thái mới hơn. Cơ chế ghi theo khóa, phiên bản, phạm vi hoặc thế hệ dữ liệu phải phù hợp nền tảng và hợp đồng.

## 12. Chuyển sơ đồ logic thành phương án triển khai

Sau khi các trách nhiệm đã rõ, mới ánh xạ sang công cụ và môi trường. Một bảng ánh xạ nên nêu cả lý do và người vận hành:

| Quyết định | Căn cứ cần có |
| --- | --- |
| Dùng kho dữ liệu, lakehouse hoặc kết hợp | Tải xử lý, cách truy vấn, loại dữ liệu, quản trị và năng lực nhóm |
| Xử lý trong cùng nền tảng hay bộ máy riêng | Khả năng tính toán, chi phí di chuyển, tích hợp, độ phức tạp |
| Dùng chung hay tách tài nguyên phục vụ | Mức đồng thời, ưu tiên, nhiễu tải, chi phí |
| Tạo bao nhiêu vùng dữ liệu | Khả năng chạy lại, quyền, vòng đời và nhu cầu dùng lại |
| Triển khai theo lô hay liên tục | Độ mới thực sự cần, khả năng nguồn và vận hành |
| Lưu thêm phiên bản hoặc snapshot | Nhu cầu tái hiện, phục hồi, lịch sử và thời hạn |

Tách logic không bắt buộc tách triển khai ngay. Ngược lại, gộp nhiều trách nhiệm vào một nền tảng không có nghĩa là được bỏ hợp đồng, phân quyền và điều kiện công bố.

Cũng cần tránh tạo quá nhiều bản sao chỉ để mỗi lớp có một ô riêng trên sơ đồ. Mỗi bản sao nên có mục đích, người sở hữu, cách cập nhật và thời hạn lưu xác định.

## 13. Hồ sơ thiết kế tối thiểu có thể xem xét

Một thiết kế có thể kiểm tra nên bao gồm:

1. Các sản phẩm cần phục vụ, người dùng và mục tiêu quan trọng.
2. Hợp đồng nguồn và những giả định chưa xác minh.
3. Sơ đồ trách nhiệm logic và cách ánh xạ triển khai.
4. Grain, khóa, thời gian và ngữ nghĩa thay đổi tại các ranh giới.
5. Điều kiện chất lượng, đầy đủ và công bố đầu ra.
6. Nơi lưu dữ liệu, quyền và chính sách vòng đời.
7. Đường khôi phục, đọc lại, cách ly và tái xử lý.
8. Cơ chế điều phối, metadata, lineage và quan sát.
9. Chủ sở hữu, đầu mối hỗ trợ và giới hạn vận hành.
10. Bằng chứng nghiệm thu, chi phí dự kiến và các đánh đổi đã chọn.

Có thể kiểm tra thiết kế bằng một bản ghi cụ thể: nó đi từ nguồn đến sản phẩm như thế nào, định danh được giữ ra sao, thay đổi trạng thái tác động gì và người vận hành lần theo nó bằng thông tin nào. Sau đó thử một bản ghi trùng, một bản ghi đến muộn và một lần lỗi giữa hai bước. Những tình huống này thường bộc lộ khoảng trống mà sơ đồ công cụ chưa thể hiện.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Năm lớp nghĩa là phải có năm dịch vụ | Lớp là trách nhiệm logic; triển khai theo nhu cầu thực tế |
| Lưu trữ chỉ nằm sau thu thập | Dữ liệu có thể được lưu ở nhiều mức xử lý và phục vụ |
| Dữ liệu gốc luôn được cung cấp trực tiếp | Cần xét ngữ nghĩa, quyền và khả năng sử dụng của bên nhận |
| Chọn công cụ trước sẽ làm yêu cầu rõ hơn | Phải hiểu sản phẩm và ranh giới để đánh giá công cụ |
| Tác vụ cuối chạy thành công là được công bố | Cần điều kiện dữ liệu, kiểm tra và tính nhất quán phù hợp |
| Một bảo đảm giao nhận cục bộ bảo đảm toàn tuyến | Phải kiểm soát cả đọc, ghi, xử lý lặp và công bố đầu cuối |
| Bảng hiện hành thay thế được mọi lịch sử | Các câu hỏi theo thời điểm có thể cần lịch sử hoặc snapshot riêng |
| Có dữ liệu gốc là chắc chắn chạy lại được | Còn cần logic, schema, tham chiếu, trạng thái và công suất phù hợp |

## 15. Bài tập vận dụng

Một tổ chức có cơ sở dữ liệu giao dịch và danh mục khách hàng xuất mỗi đêm. Họ cần dashboard phân tích trước 08:30 và một ứng dụng xem trạng thái đơn mới trong ba phút. Nguồn đơn hàng hỗ trợ đọc thay đổi, nhưng nhóm chưa xác minh thời gian giữ nhật ký, cách lấy trạng thái nền và cách thể hiện xóa. Danh mục có thể được sửa nhưng tệp hiện tại chỉ chứa trạng thái mới nhất.

Hãy thực hiện:

1. Vẽ năm trách nhiệm logic và chỉ ra dữ liệu được lưu ở những điểm nào.
2. Nêu ít nhất ba câu hỏi cần xác minh trước khi cam kết độ mới ba phút.
3. Viết hợp đồng ngắn cho bảng đơn hàng hiện hành.
4. Chọn điểm xuất phát để sửa lỗi công thức tổng hợp và lỗi giải mã payload.
5. Giải thích giới hạn nếu người dùng muốn phân tích theo nhóm khách hàng có hiệu lực tại ngày mua.
6. Nêu hành vi khi kiểm tra đầu ra thất bại trước giờ công bố.

**Gợi ý tự đối chiếu:** thiết kế cần phân biệt nhịp phục vụ của hai sản phẩm và có thể dùng chung lớp chuẩn hóa phù hợp. Mục tiêu ba phút phụ thuộc độ trễ nguồn, thu thập, xử lý, kiểm tra và giao diện cuối; cửa sổ phát lại cùng trạng thái nền quyết định khả năng khôi phục. Bảng hiện hành cần grain, khóa, thứ tự phiên bản, quy tắc xóa, metadata và điều kiện chất lượng. Sửa tổng hợp có thể bắt đầu từ lớp nghiệp vụ đủ chi tiết, còn sửa giải mã thường cần dữ liệu gốc. Tệp danh mục mới nhất không tự cung cấp lịch sử hiệu lực. Khi kiểm tra thất bại, hệ thống phải xử lý theo chính sách công bố đã thống nhất và biểu thị đúng trạng thái, thay vì trình bày kết quả chưa đạt như một sản phẩm hoàn tất.
