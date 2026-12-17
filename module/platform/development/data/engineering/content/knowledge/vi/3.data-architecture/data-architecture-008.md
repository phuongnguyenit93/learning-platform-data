# Phân tích khả năng mở rộng, phụ thuộc và điểm lỗi đơn

Một pipeline có nhiều worker vẫn có thể dừng vì chỉ có một cơ sở dữ liệu metadata. Một hệ thống tự mở rộng vẫn có thể tích tụ dữ liệu vì đích ghi đã chạm hạn mức. Hai bản sao dịch vụ vẫn có thể cùng ngừng khi chúng phụ thuộc vào một nguồn điện, một vùng triển khai hoặc cùng một cấu hình sai.

Phân tích kiến trúc dữ liệu cần đi qua toàn bộ đường phục vụ, nhận diện nơi giới hạn năng lực và những thành phần có thể làm dịch vụ không đáp ứng yêu cầu. Trong Data Engineering, việc này áp dụng cho kho dữ liệu, lakehouse, luồng nạp theo lô hoặc thời gian thực, biến đổi bằng dbt hay Spark, bộ điều phối, kiểm tra chất lượng và lineage. Thực hành DataOps giúp biến phân tích thành cấu hình, kiểm chứng, cảnh báo và hướng dẫn phục hồi có thể duy trì.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt hiệu năng hiện tại, khả năng mở rộng và khả năng chịu lỗi.
- Phân tích điểm nghẽn theo nguồn, xử lý, trạng thái, đích và lớp phục vụ.
- Lập bản đồ phụ thuộc dữ liệu và phụ thuộc vận hành.
- Nhận diện điểm lỗi đơn, lỗi tương quan và miền lỗi chung.
- Đánh giá tác động của mất một thành phần tới dữ liệu và mức phục vụ.
- Đề xuất kiểm chứng tải, chuyển đổi dự phòng và phục hồi bằng tiêu chí rõ ràng.

## 2. Ba câu hỏi khác nhau về một hệ thống

| Khía cạnh | Câu hỏi | Ví dụ |
|---|---|---|
| Hiệu năng | Ở cấu hình và tải hiện tại, hệ thống xử lý được bao nhiêu với độ trễ nào? | Xử lý 2.100 sự kiện/giây và P95 độ trễ 40 giây trong bộ thử |
| Khả năng mở rộng | Khi tải hoặc dữ liệu tăng, có thể tăng năng lực bằng cách nào và với chi phí gì? | Thêm worker giúp tới khi đích ghi trở thành giới hạn |
| Khả năng chịu lỗi | Khi một thành phần hoặc miền lỗi không hoạt động, dịch vụ còn đáp ứng điều kiện nào? | Mất một worker nhưng vẫn theo kịp dữ liệu mới |

Một hệ thống chạy nhanh ở tải thấp chưa được chứng minh có thể mở rộng. Một hệ thống mở rộng tốt khi mọi thành phần khỏe chưa được chứng minh chịu lỗi. Ngược lại, có dự phòng không có nghĩa dự phòng đủ năng lực phục vụ tải cao điểm.

Cần đánh giá cùng điều kiện sử dụng: loại dữ liệu, kích thước, phân bố khóa, phép biến đổi, mức đồng thời, yêu cầu độ mới và tình huống lỗi.

## 3. Khả năng mở rộng bắt đầu từ đường đi đầu cuối

### 3.1. Tách các tầng có giới hạn riêng

```mermaid
flowchart LR
    A[Nguồn và giao diện đọc] --> B[Thu thập hoặc hàng đợi]
    B --> C[Xử lý và trạng thái]
    C --> D[Ghi và commit]
    D --> E[Bảng hoặc lớp phục vụ]
    E --> F[Truy vấn của người dùng]
```

Mỗi tầng có thể bị giới hạn bởi một yếu tố khác:

| Tầng | Giới hạn thường gặp | Số đo hữu ích |
|---|---|---|
| Nguồn | Hạn mức API, kết nối, tải cơ sở dữ liệu | Tốc độ đọc cho phép, lỗi, thời gian phản hồi |
| Thu thập | Băng thông, số phân vùng, bộ đệm | Byte/giây, sự kiện/giây, tiến độ và phần tồn đọng |
| Xử lý | CPU, bộ nhớ, I/O, skew, shuffle | Thời gian xử lý theo bước, tải worker, phân bố tác vụ |
| Trạng thái | Kích thước theo khóa, checkpoint, khôi phục | Dung lượng, thời gian checkpoint và phục hồi |
| Ghi | Hạn mức, đồng thời, khóa, commit | Tốc độ ghi bền vững, thời gian commit, xung đột |
| Phục vụ | Mẫu truy vấn, đồng thời, quét dữ liệu | Phân vị thời gian đáp ứng, hàng chờ, dữ liệu đọc |
| Quản lý | Metadata, catalog, điều phối | Độ trễ thao tác quản lý và khả năng sẵn sàng |

Tăng năng lực ở một tầng có thể chuyển điểm nghẽn sang tầng khác. Ví dụ, thêm worker Spark có thể làm tăng số kết nối và khiến đích ghi từ chối nhiều hơn. Chia thành nhiều mô hình dbt chạy đồng thời có thể vượt giới hạn truy vấn của nền tảng thay vì hoàn tất sớm hơn.

### 3.2. Mô hình năng lực của chuỗi xử lý

Trong một mô hình đơn giản, nếu mọi tầng xử lý cùng một đơn vị công việc và không có cơ chế giảm hoặc nhân dữ liệu, năng lực bền vững của chuỗi không vượt tầng có năng lực thấp nhất.

```text
Năng lực chuỗi xấp xỉ ≤ min(năng lực các tầng)
```

Phải quy đổi về cùng đơn vị. Một bước lọc bỏ phần lớn dữ liệu hoặc một phép join nhân dòng làm lưu lượng giữa các tầng khác nhau. Không thể lấy trực tiếp “dòng/giây” ở các tầng có mức chi tiết khác nhau rồi so như nhau.

Mô hình này giúp khoanh vùng, không thay thế thử tải. Các tầng còn tương tác qua bộ đệm, áp lực ngược, khóa và tài nguyên dùng chung.

### 3.3. Throughput, độ trễ và đồng thời

**Throughput** là lượng công việc hoàn tất trong một khoảng thời gian. **Độ trễ** là thời gian một đơn vị công việc đi qua phạm vi đo. **Đồng thời** là số công việc hoạt động hoặc chờ cùng lúc theo định nghĩa.

Tăng đồng thời có thể tăng throughput tới một mức, sau đó làm hàng chờ dài hơn và độ trễ tăng. Một số truy vấn lớn cùng chạy có thể tranh tài nguyên với nạp dữ liệu. Cần đo cả tốc độ hoàn tất lẫn phân vị độ trễ, thay vì chỉ đếm tác vụ đang hoạt động.

## 4. Những cách mở rộng và giới hạn của chúng

### 4.1. Mở rộng dọc

Mở rộng dọc là tăng tài nguyên của một nút hoặc một đơn vị tính toán, chẳng hạn CPU, bộ nhớ hoặc năng lực I/O. Cách này có thể đơn giản khi ứng dụng chưa phân tán tốt, nhưng có giới hạn cấu hình và có thể cần gián đoạn để thay đổi tùy nền tảng.

Nhiều bộ nhớ hơn không sửa được một thuật toán có lượng công việc tăng quá nhanh. Nhiều CPU hơn không giúp nếu tác vụ chủ yếu đợi đích ghi hoặc bị tuần tự hóa bởi một khóa chung.

### 4.2. Mở rộng ngang

Mở rộng ngang là thêm đơn vị xử lý hoặc lưu trữ. Hiệu quả phụ thuộc khả năng chia công việc và chi phí phối hợp.

Các điều kiện cần xem xét:

- Có đủ phân vùng hoặc tác vụ để phân bổ không?
- Dữ liệu có chia đều không?
- Phần tính toán nào bắt buộc tuần tự hoặc cùng trạng thái?
- Có phải trao đổi dữ liệu lớn giữa các worker không?
- Metadata và commit có chịu được nhiều bên ghi không?
- Nguồn và đích có cho phép mở thêm kết nối không?

Thêm gấp đôi worker không mặc định gấp đôi năng lực. Phần việc tuần tự, trao đổi dữ liệu và phối hợp có thể chiếm tỷ trọng ngày càng lớn.

### 4.3. Chia theo dữ liệu, theo tải và theo miền

Có thể chia công việc theo phạm vi dữ liệu, tách tài nguyên nạp khỏi truy vấn BI, hoặc tách những miền có yêu cầu độc lập. Tách đúng giúp giảm tranh chấp và phạm vi ảnh hưởng của sự cố.

Tách cũng tạo thêm giao diện, bản sao hoặc chi phí quản lý. Một bảng dùng chung bị cập nhật theo nhiều đường vẫn cần kiểm soát đồng thời. Không nên coi tách thành nhiều pipeline là đủ để chúng độc lập.

### 4.4. Tự động mở rộng cần thời gian và tín hiệu đúng

Autoscaling có thể bổ sung tài nguyên theo tín hiệu, nhưng không tức thời. Cần tính thời gian phát hiện, cấp tài nguyên, nạp trạng thái, cân bằng lại và đạt năng lực thực tế.

CPU thấp chưa chắc nghĩa là đủ năng lực: hệ thống có thể đợi I/O hoặc bị đích hạn chế. CPU cao cũng chưa chắc cần mở rộng nếu là một tác vụ ngắn không ảnh hưởng mức phục vụ. Tín hiệu nên liên hệ với độ trễ, phần tồn đọng và điểm nghẽn thực tế.

Phải đặt giới hạn để không làm quá tải nguồn, đích hoặc ngân sách. Tăng worker khi một đích đang lỗi có thể tạo thêm yêu cầu thử lại mà không tạo thêm kết quả.

## 5. Skew và khóa nóng có thể phá vỡ giả định chia đều

Giả sử mỗi worker xử lý tối đa 800 sự kiện/giây trong điều kiện thử. Tổng tải là 2.100 sự kiện/giây. Nếu 45% sự kiện cùng một khóa và phép tính yêu cầu toàn bộ khóa đó ở cùng worker, khóa nóng tạo:

```text
2.100 × 45% = 945 sự kiện/giây
```

945 vượt năng lực 800 của một worker. Dù tổng năng lực nhiều worker lớn hơn 2.100, phân vùng chứa khóa nóng vẫn tồn đọng.

Cần xác định mức lệch, nguyên nhân và phép toán có thể chia nhỏ hay không. Một số tổng hợp có thể tính cục bộ rồi gộp; một số quy tắc trạng thái có thứ tự không thể chia tùy tiện. Các kỹ thuật chia khóa phải bảo toàn ngữ nghĩa và có bước hợp nhất đúng.

Ở lưu trữ, quá nhiều phân vùng hoặc tệp nhỏ có thể làm tăng chi phí liệt kê, lập kế hoạch và metadata. Với lakehouse, bảo trì tệp và snapshot có thể trở thành phần giới hạn quan trọng. Với warehouse, cần đánh giá cách tổ chức dữ liệu và kế hoạch truy vấn thực tế, thay vì áp cùng một chiến lược phân vùng cho mọi tải.

## 6. Tồn đọng và áp lực ngược

### 6.1. Hàng đợi hấp thụ biến động, không tạo năng lực vô hạn

Gọi `λ` là tốc độ đến và `μ` là tốc độ xử lý hiệu dụng, cùng đơn vị. Trong mô hình tốc độ không đổi:

```text
Nếu λ > μ:
  Tồn đọng tăng với tốc độ λ - μ

Nếu μ > λ và đang có B đơn vị tồn đọng:
  Thời gian bắt kịp ≈ B / (μ - λ)
```

Nếu dữ liệu mới vẫn đến, không chia `B` cho toàn bộ `μ`. Phần năng lực phục vụ dữ liệu mới phải được trừ đi.

Hàng đợi có giới hạn dung lượng hoặc thời hạn lưu. Nếu phần tồn đọng vượt giới hạn, dữ liệu có thể không còn đọc lại được hoặc nguồn bắt đầu từ chối. Cần theo dõi tuổi dữ liệu cũ nhất, tiến độ đọc và khoảng cách tới giới hạn, bên cạnh tổng số thông điệp.

### 6.2. Backpressure cần có chính sách

**Backpressure — áp lực ngược** là cơ chế khiến phần trước giảm hoặc dừng phát khi phần sau không theo kịp. Nó giúp kiểm soát bộ đệm trong phạm vi thiết kế, nhưng có thể làm độ trễ lan ngược tới nguồn.

Phải quyết định nguồn có thể chờ không, dữ liệu được giữ ở đâu và trong bao lâu. Nếu không thể chờ, cần cơ chế tiếp nhận hoặc xử lý khác phù hợp yêu cầu. Bỏ dữ liệu, lấy mẫu hoặc giảm chức năng chỉ được dùng khi sản phẩm cho phép và có cách theo dõi ảnh hưởng.

### 6.3. Thử lại có thể làm sự cố nặng hơn

Khi đích bị chậm, mọi worker thử lại ngay và không giới hạn có thể tạo thêm tải. Các cơ chế thường cần cân nhắc là giới hạn lần thử, tăng khoảng đợi, thêm độ lệch ngẫu nhiên, giới hạn đồng thời và ngắt tạm yêu cầu tới đích đang lỗi.

Thử lại không sửa dữ liệu sai vĩnh viễn. Bản ghi không hợp lệ cần đường xử lý riêng với chủ sở hữu và cách giải quyết. Chuyển sang vùng cách ly mà không theo dõi không được xem là đã phục hồi đầy đủ dữ liệu.

## 7. Bản đồ phụ thuộc cần bao gồm cả dữ liệu và vận hành

### 7.1. Những phụ thuộc dễ bị bỏ sót

Một pipeline có thể cần:

- Giao diện nguồn và lịch sử để đọc lại.
- Mạng, phân giải tên, định danh và quyền truy cập.
- Nơi cấp hoặc làm mới thông tin xác thực.
- Bộ điều phối và cơ sở dữ liệu metadata của nó.
- Catalog hoặc cơ chế commit bảng.
- Nơi lưu checkpoint, log và trạng thái.
- Bảng tham chiếu, schema hoặc cấu hình nghiệp vụ.
- Dịch vụ phục vụ truy vấn và cơ chế công bố.
- Hệ thống metric, cảnh báo và người xử lý.

Lineage mô tả quan hệ dữ liệu giúp tìm các bảng bị ảnh hưởng, nhưng không nhất thiết chứa đầy đủ phụ thuộc định danh, mạng hoặc điều phối. Cần bổ sung góc nhìn vận hành.

### 7.2. Không phải phụ thuộc nào cũng ảnh hưởng theo cùng cách

| Phụ thuộc | Câu hỏi về ảnh hưởng |
|---|---|
| Bộ điều phối | Tác vụ đang chạy có tiếp tục không? Tác vụ mới có được khởi chạy không? |
| Catalog | Engine có cần truy cập cho mọi truy vấn hay có thể dùng metadata đã có trong phạm vi nào? |
| Dịch vụ định danh | Token hiện tại còn dùng được bao lâu? Khởi động lại có lấy được quyền không? |
| Checkpoint store | Có thể tiếp tục xử lý nhưng chưa checkpoint không? Giới hạn và rủi ro là gì? |
| Hệ thống cảnh báo | Luồng dữ liệu có tiếp tục nhưng sự cố không được phát hiện không? |
| Bảng tham chiếu | Có thể dùng phiên bản cũ không, và người dùng chấp nhận tới khi nào? |

Câu trả lời phụ thuộc nền tảng và cấu hình. Không nên mặc định sự cố một dịch vụ quản lý làm mọi truy vấn dừng ngay, hoặc mặc định cache giúp hoạt động vô thời hạn.

Cần phân biệt hoạt động đang chạy, hoạt động khởi tạo mới, khả năng thay đổi cấu hình và khả năng phục hồi. Một lỗi chưa ảnh hưởng luồng đang chạy vẫn có thể khiến hệ thống không thể phục hồi khi worker tiếp theo hỏng.

## 8. Nhận diện điểm lỗi đơn và miền lỗi chung

### 8.1. Điểm lỗi đơn là gì?

**Single Point of Failure — SPOF**, hay điểm lỗi đơn, là thành phần hoặc phụ thuộc mà sự cố của riêng nó có thể khiến dịch vụ trong phạm vi phân tích không đáp ứng yêu cầu, khi không có cơ chế dự phòng hiệu quả.

Ví dụ:

- Một máy chứa cơ sở dữ liệu metadata và không có cơ chế phục hồi đáp ứng mục tiêu.
- Một tiến trình ghi duy nhất không có người thay thế hoặc cơ chế khởi động lại phù hợp.
- Một gateway duy nhất mà mọi đường đọc phải đi qua.
- Một bảng tham chiếu bắt buộc chỉ do một quy trình thủ công không có phương án thay thế cung cấp.

Cần luôn nêu phạm vi. Một thành phần có thể là SPOF cho cập nhật dữ liệu nhưng không làm mất khả năng đọc phiên bản cũ. Nếu sản phẩm cần dữ liệu mới trong 5 phút, khả năng đọc bản cũ chưa đủ để nói dịch vụ vẫn đạt.

### 8.2. Hai bản sao chưa chắc loại bỏ SPOF

Hai dịch vụ cùng nằm trên một máy có thể cùng mất khi máy hỏng. Hai nút ở hai máy vẫn có thể cùng mất khi dùng một vùng lỗi chung, một mạng hoặc một kho bí mật duy nhất.

Các **miền lỗi — failure domains** có thể là tiến trình, máy, cụm, vùng triển khai hoặc những ranh giới khác trong môi trường. Cần xem lỗi nào dự phòng đang muốn chịu được, rồi kiểm tra các bản sao có thực sự tách khỏi miền lỗi đó không.

Một cấu hình sai được triển khai tới mọi bản sao hoặc một thay đổi schema không tương thích có thể tạo lỗi tương quan. Dự phòng hạ tầng không thay thế kiểm tra thay đổi, triển khai theo giai đoạn và khả năng quay lại.

### 8.3. Chuyển đổi dự phòng cần bảo vệ dữ liệu

Failover không chỉ là khởi động một bản sao. Phải xác định:

- Ai phát hiện thành phần chính không hoạt động?
- Ai được phép trở thành bên ghi mới?
- Làm sao ngăn hai bên cùng tự nhận là chính và ghi xung đột?
- Trạng thái và tiến độ có nhất quán với đầu ra đã ghi không?
- Người dùng được chuyển tới đâu và thấy phiên bản nào?

Các cơ chế bầu chọn, quorum, khóa hoặc fencing có thể tham gia tùy thiết kế. **Fencing** nhằm ngăn một bên ghi cũ tiếp tục tác động khi quyền ghi đã chuyển. Không nên tự triển khai cơ chế phức tạp này nếu nền tảng đã có giao diện được hỗ trợ phù hợp; cần hiểu và kiểm chứng bảo đảm thực tế của nó.

### 8.4. Khả dụng cao khác phục hồi thảm họa

**High Availability — HA** tập trung duy trì mức phục vụ qua những kiểu lỗi được thiết kế chịu đựng. **Disaster Recovery — DR** tập trung khôi phục sau các sự cố lớn hơn hoặc mất phạm vi tài nguyên quan trọng. Ranh giới cụ thể cần được nêu trong thiết kế.

Bản sao trực tiếp có thể sao chép cả thao tác xóa sai. Bản sao lưu có thể giúp phục hồi nhưng cần thời gian đọc lại và kiểm chứng. Vì vậy, dự phòng, sao lưu và khôi phục là những cơ chế bổ sung nhau.

Cần định nghĩa RTO theo thời điểm dữ liệu lại đáp ứng điều kiện phục vụ, và RPO theo phạm vi dữ liệu có thể mất. Khởi động lại tiến trình nhanh chưa đủ nếu cần nhiều giờ để trạng thái và đầu ra bắt kịp.

## 9. Phương pháp phân tích một kiến trúc

### Bước 1: Chọn một đường phục vụ cụ thể

Ví dụ: từ nguồn xác nhận đơn hàng đến lúc bảng phục vụ đọc được trạng thái mới. Ghi yêu cầu về độ trễ, chất lượng, quyền và mức tải.

### Bước 2: Vẽ các thành phần và phụ thuộc

Tách đường dữ liệu, trạng thái và các dịch vụ vận hành cần thiết. Nêu ai sở hữu từng thành phần và chúng chia sẻ tài nguyên hay miền lỗi nào.

### Bước 3: Ghi năng lực và điều kiện đo

Đo ở tải đại diện, cùng đơn vị và đúng phạm vi. Phân biệt con số đã đo, cấu hình tối đa, ước lượng và giới hạn do nguồn xác nhận. Kiểm tra phân bố khóa và đuôi độ trễ.

### Bước 4: Giả lập mất từng thành phần quan trọng

Với mỗi kịch bản, trả lời điều gì dừng, dữ liệu nằm ở đâu, ai phát hiện, cách phục hồi, năng lực còn lại và có đáp ứng mức phục vụ không. Xem cả sự cố xảy ra trong giờ cao điểm hoặc trong lúc nạp bù.

### Bước 5: Ưu tiên điểm cần cải thiện

Ưu tiên theo tác động, khả năng phát hiện, thời gian phục hồi và xác suất hoặc bằng chứng thực tế. Không cần loại bỏ mọi phụ thuộc bằng nhiều lớp dự phòng nếu hậu quả và nhu cầu không đòi hỏi. Một phương án phục hồi đơn giản có thể phù hợp nếu đáp ứng mục tiêu đã thống nhất.

### Bước 6: Kiểm chứng và ghi giới hạn

Thử tải tăng, mất worker, đích chậm, nguồn không sẵn sàng, lỗi xác thực, gián đoạn checkpoint và lỗi khi commit theo phạm vi liên quan. Thử có kiểm soát trên môi trường phù hợp; giữ bằng chứng và điều kiện thử. Nếu chưa thử một miền lỗi quan trọng, ghi rõ thay vì khẳng định hệ thống đã chịu được.

## 10. Bài tập: năng lực, khóa nóng và thành phần dùng chung

### 10.1. Đề bài

Một pipeline nhận **2.100 sự kiện/giây** và có **4 worker**. Trong mô hình thử nghiệm:

- Mỗi worker xử lý hiệu dụng **800 sự kiện/giây** khi dữ liệu phân bố đều.
- Giả sử năng lực cộng tuyến tính trong các câu hỏi phân bố đều; không có giới hạn khác ngoài điều được nêu.
- Nguồn và hàng đợi chịu được tải, dữ liệu không mất trong thời gian bài tập.
- Đích bình thường ghi được **3.000 sự kiện/giây**.
- Mọi worker cần cùng một dịch vụ metadata để commit. Dịch vụ này hiện chạy trên một máy, chưa có cơ chế dự phòng đáp ứng mức phục vụ.
- Bảng phục vụ cũ vẫn có thể đọc trong một số lỗi commit, nhưng không được cập nhật; yêu cầu độ mới là tối đa 5 phút.

Xét ba kịch bản **độc lập**, không cộng dồn tồn đọng:

**A.** Phân bố đều. Một worker ngừng hoạt động. Đúng lúc đó đã có sẵn **180.000 sự kiện tồn đọng** cần xử lý, còn dữ liệu mới tiếp tục đến 2.100 sự kiện/giây.

**B.** Cả bốn worker hoạt động và phân bố đều, nhưng đích giảm còn **1.800 sự kiện/giây** trong **10 phút**, sau đó trở lại 3.000. Trước đợt chậm không tồn đọng.

**C.** Đích bình thường, cả bốn worker hoạt động nhưng **45%** dữ liệu thuộc cùng một khóa. Phép tính hiện tại yêu cầu một khóa nằm trên một worker và chưa thể chia nhỏ.

Yêu cầu:

1. Tính năng lực đầu cuối bình thường theo mô hình phân bố đều.
2. Ở A, tính năng lực còn lại và thời gian bắt kịp phần tồn đọng.
3. Ở B, tính tồn đọng cuối đợt chậm và thời gian bắt kịp sau khi đích phục hồi.
4. Ở C, giải thích vì sao tổng tài nguyên đủ vẫn có thể không theo kịp.
5. Xác định điểm lỗi đơn và phạm vi ảnh hưởng của dịch vụ metadata.
6. Nêu ít nhất ba điều phải kiểm chứng thêm trước khi dùng các phép tính để cam kết sản xuất.

### 10.2. Phần tự đối chiếu

**1. Bình thường:**

```text
Năng lực xử lý = 4 × 800 = 3.200 sự kiện/giây
Năng lực đầu cuối theo mô hình = min(3.200, 3.000)
                              = 3.000 sự kiện/giây
```

Đích là giới hạn trong mô hình bình thường. Năng lực dư so với tải đến là 900 sự kiện/giây, nhưng chỉ có ý nghĩa trong các giả định đã cho.

**2. Kịch bản A:**

```text
Còn 3 worker → 3 × 800 = 2.400 sự kiện/giây
Năng lực đầu cuối = min(2.400, 3.000) = 2.400
Năng lực còn lại để bắt kịp = 2.400 - 2.100 = 300
Thời gian bắt kịp = 180.000 / 300 = 600 giây = 10 phút
```

Hệ thống theo kịp dữ liệu mới và có thể giảm tồn đọng theo mô hình, nhưng chỉ có biên năng lực 300 sự kiện/giây. Thời gian bắt kịp 10 phút không tự chứng minh từng sự kiện vi phạm độ mới 5 phút; cần biết tuổi, thứ tự xử lý và đường công bố. Cũng không được kết luận đạt 5 phút chỉ vì tốc độ xử lý lớn hơn tốc độ đến.

**3. Kịch bản B:**

```text
10 phút = 600 giây
Tồn đọng tăng = (2.100 - 1.800) × 600
              = 180.000 sự kiện

Sau phục hồi:
Năng lực đầu cuối = min(3.200, 3.000) = 3.000
Năng lực bắt kịp = 3.000 - 2.100 = 900
Thời gian bắt kịp = 180.000 / 900 = 200 giây
                  = 3 phút 20 giây
```

Thêm worker khi đích vẫn ở 1.800 không giúp tăng giới hạn đầu cuối trong mô hình. Cần xử lý giới hạn đích hoặc kiểm soát tốc độ và đệm.

**4. Kịch bản C:**

```text
Tải khóa nóng = 2.100 × 45% = 945 sự kiện/giây
```

Một worker chỉ xử lý 800, nên phần khóa nóng tích tụ ít nhất 145 sự kiện/giây trong mô hình đơn giản nếu không có công việc khác trên worker đó. Các worker còn lại không tự chia được trạng thái của khóa. Cần đánh giá lại thuật toán, cách phân chia hoặc khả năng xử lý mỗi khóa; không chỉ tăng tổng số worker.

**5. Điểm lỗi đơn:** Dịch vụ metadata là điểm lỗi đơn đối với commit trong phạm vi đã cho. Nếu nó dừng, nhiều worker vẫn không công bố được thay đổi. Đọc bảng cũ có thể tiếp tục, nhưng sau đủ thời gian sản phẩm vi phạm độ mới 5 phút. Cần xác định cơ chế dự phòng hoặc phục hồi, dữ liệu đã ghi nhưng chưa commit và cách ngăn ghi xung đột khi chuyển đổi.

**6. Cần kiểm chứng:** Năng lực có cộng tuyến tính thật không; byte/sự kiện và loại phép tính có thay đổi không; giới hạn nguồn, hàng đợi, checkpoint và commit; thời gian khôi phục trạng thái; phân vị độ trễ; tính đúng sau thử lại; giới hạn lưu giữ và tác động khi nguồn hoặc đích lỗi lâu hơn. Nên thử cả chuyển đổi metadata thay vì chỉ thử dừng một worker.

## 11. Mẫu bảng phân tích ngắn

| Thành phần | Năng lực và bằng chứng | Phụ thuộc hoặc miền lỗi | Khi lỗi thì điều gì xảy ra? | Phát hiện và phục hồi | Khoảng trống cần xử lý |
|---|---|---|---|---|---|
| Nguồn | Tốc độ và hạn mức được xác nhận | Giao diện, quyền và lịch sử | Ngừng dữ liệu mới hoặc không đọc lại được | Tiến độ, lỗi và quy trình với chủ nguồn | Thời gian giữ và năng lực đọc bù |
| Xử lý | Throughput với tải đại diện | Worker, mạng, trạng thái | Giảm năng lực hoặc mất tiến độ | Khôi phục từ trạng thái được kiểm chứng | Skew, thời gian cân bằng lại |
| Metadata/commit | Tốc độ và phạm vi giao dịch | Dịch vụ dùng chung | Có thể chặn công bố hoặc khởi tạo | Kiểm tra dịch vụ và chuyển đổi | SPOF, fencing, tính nhất quán |
| Đích/serving | Ghi và truy vấn đồng thời | Engine, lưu trữ, catalog | Chậm, không đọc được hoặc dữ liệu cũ | SLI đầu cuối và quy trình phục hồi | Tải cao điểm và phạm vi lỗi |
| Quan sát | Độ phủ số đo và cảnh báo | Kênh thu metric và người xử lý | Sự cố có thể không được phát hiện | Theo dõi chính đường quan sát | Thiếu metric và trách nhiệm |

Bảng cần có số liệu và chủ sở hữu thực tế khi áp dụng vào dự án. Một danh sách thành phần được gắn nhãn “HA” chưa đủ nếu không có phạm vi lỗi, cơ chế chuyển đổi và bằng chứng phục hồi.

## 12. Câu hỏi tự kiểm tra

- Vì sao worker còn dư CPU nhưng pipeline vẫn có thể chậm?
- Khi nào mất một thành phần quản lý chưa làm dừng ngay dữ liệu đang xử lý nhưng vẫn tạo rủi ro lớn?
- Hai bản sao cùng một miền lỗi có thể thất bại đồng thời theo những cách nào?
- Vì sao bản sao lưu không thay thế HA, và HA không thay thế bản sao lưu?
- Cần đo gì để biết hàng đợi còn đủ thời gian đọc lại khi bị tồn đọng?
- Tại sao việc chạy lại thành công phải được kiểm tra bằng dữ liệu, thay vì chỉ bằng trạng thái tiến trình?

Khả năng mở rộng và chịu lỗi phải được đánh giá trên toàn đường phục vụ dữ liệu. Khi năng lực từng tầng, phụ thuộc và miền lỗi được làm rõ, Data Engineer có thể đầu tư đúng điểm, kiểm chứng mức phục vụ khi có sự cố và giữ một thiết kế mà đội ngũ có thể vận hành lâu dài.