# Đánh giá kiến trúc Lambda, Kappa và xử lý thống nhất lô với luồng

Một nền tảng dữ liệu thường phải giải quyết đồng thời hai nhu cầu: cung cấp kết quả mới đủ nhanh và có khả năng tính lại lịch sử khi dữ liệu hoặc logic thay đổi. Nếu chỉ tập trung vào độ trễ, nhóm có thể gặp khó khăn khi cần sửa số liệu quá khứ. Nếu chỉ tính lại toàn bộ dữ liệu, kết quả có thể đến quá muộn cho tác vụ vận hành.

Lambda, Kappa và xử lý thống nhất lô với luồng là những cách tiếp cận vấn đề này. Chúng liên quan đến cách tổ chức đường tính toán, dữ liệu nguồn, trạng thái và đầu ra; không đơn thuần là lựa chọn một công cụ. Trong Data Engineering, việc đánh giá phải gắn với kho dữ liệu hoặc lakehouse, cơ chế thu thập, điều phối, chất lượng, lineage và năng lực DataOps. dbt, Spark cùng các công cụ khác có thể thực hiện những phần của thiết kế, nhưng tên công cụ không xác định kiến trúc.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Mô tả luồng dữ liệu và trách nhiệm của các lớp trong Lambda và Kappa.
- Giải thích xử lý thống nhất lô với luồng ở mức mô hình lập trình và ngữ nghĩa.
- Nhận diện rủi ro chồng lấn khi hợp nhất kết quả batch và speed.
- Đánh giá khả năng replay, tái tính toán và thay đổi logic của một kiến trúc.
- Phân biệt dùng chung mã với bảo đảm kết quả tương đương.
- Chọn hướng thiết kế dựa trên độ trễ, lịch sử, trạng thái, đầu ra và khả năng vận hành.

## 2. Xác định vấn đề trước khi chọn kiến trúc

Giả sử một doanh nghiệp cần tổng giá trị đơn hàng theo giờ. Nhóm kinh doanh muốn xem cập nhật gần hiện tại, nhưng cũng cần sửa lại báo cáo khi nhận thêm đơn đến trễ hoặc khi phát hiện sai quy tắc loại trừ.

Có ít nhất bốn yêu cầu khác nhau:

1. **Độ mới:** kết quả gần hiện tại phải xuất hiện sau bao lâu?
2. **Tính hoàn chỉnh:** khi nào một kết quả theo giờ được xem là đã chốt, và có được điều chỉnh không?
3. **Tái tính toán:** có thể chạy lại bao nhiêu lịch sử với logic mới?
4. **Khả năng phục vụ:** trong lúc tính lại hoặc phục hồi, người dùng đọc dữ liệu nào?

Cần xác định cả mức chi tiết của dữ liệu và ngữ nghĩa thay đổi. “Sự kiện đơn hàng” có thể là một lần tạo đơn, một bản cập nhật trạng thái, hoặc ảnh hiện tại của đơn. Ba loại đầu vào dẫn tới cách tính khác nhau.

```text
Nguồn đủ thông tin
+ quy tắc biến đổi xác định
+ cơ chế quản lý trạng thái
+ cách ghi và công bố đầu ra
= điều kiện để tính toán có thể kiểm chứng
```

Bất kỳ kiến trúc nào cũng cần giải quyết những yếu tố này. Tách thành nhiều đường xử lý hay gom vào một đường chỉ thay đổi cách tổ chức trách nhiệm.

## 3. Kiến trúc Lambda

### 3.1. Ý tưởng chính

Lambda tổ chức một đường xử lý theo lô để tính kết quả trên lịch sử và một đường xử lý nhanh cho dữ liệu mới. Lớp phục vụ kết hợp các kết quả để người dùng có thông tin gần hiện tại trong khi phần lịch sử được cập nhật định kỳ.

```mermaid
flowchart LR
    A[Nguồn dữ liệu] --> B[Dữ liệu gốc và lịch sử]
    A --> C[Speed layer]
    B --> D[Batch layer]
    D --> E[Batch view]
    C --> F[Speed view]
    E --> G[Serving layer hợp nhất]
    F --> G
    G --> H[Người dùng hoặc ứng dụng]
```

Trong mô hình này:

- **Batch layer:** đọc phạm vi lịch sử, tính lại kết quả và tạo batch view.
- **Speed layer:** xử lý dữ liệu mới với độ trễ thấp và tạo speed view cho phần batch chưa bao phủ.
- **Serving layer:** cung cấp truy vấn kết hợp theo một ranh giới rõ ràng.

Batch view không tự đúng chỉ vì nó được tính trên nhiều dữ liệu. Nó vẫn phụ thuộc vào nguồn đủ, quy tắc nghiệp vụ đúng, xử lý trùng và kiểm tra chất lượng. Speed view cũng có thể chính xác trong phạm vi thiết kế; tên “speed” không bắt buộc nghĩa là tính xấp xỉ.

### 3.2. Vai trò của mốc bao phủ

Giả sử batch view đã tính đầy đủ đến mốc nguồn `W`. Speed view phải cung cấp phần sau `W`, hoặc lớp phục vụ phải có quy tắc ưu tiên rõ để loại bỏ chồng lấn. Khi batch view mới được công bố đến mốc `W2`, phần speed tương ứng cần được bỏ hoặc không còn được truy vấn.

Mốc này có thể liên quan đến vị trí nhật ký, manifest hoặc một ranh giới có bằng chứng. Chỉ ghi “batch đã chạy xong lúc 10:00” không cho biết nó đã bao phủ dữ liệu nguồn đến đâu.

Cần phân biệt mốc theo thứ tự nhận hoặc vị trí nguồn với thời gian nghiệp vụ. Một sự kiện đến lúc 10:10 có thể thuộc giờ nghiệp vụ 09:00. Nếu chỉ phân chia batch và speed bằng event time mà không xử lý dữ liệu đến trễ, có thể bỏ sót hoặc tính trùng.

### 3.3. Ví dụ hợp nhất đúng và sai

Batch view chứa tổng 100 triệu VND cho một phạm vi đã chốt. Speed view có 12 triệu VND dữ liệu chưa vào batch và 3 triệu VND đang chồng lấn với batch.

```text
Cộng trực tiếp hai view:
100 + (12 + 3) = 115 triệu VND  → sai do tính trùng 3 triệu

Nếu loại đúng phần chồng lấn:
100 + 12 = 112 triệu VND
```

Trong dữ liệu có cập nhật hoặc xóa, vấn đề không chỉ là cộng tổng. Một đơn bị hủy có thể cần rút đóng góp đã nằm trong batch view. Lớp hợp nhất phải hiểu đầu ra là trạng thái, số gia hay chuỗi cập nhật; không thể áp một phép cộng cho mọi trường hợp.

### 3.4. Lợi ích có thể có

- Có một đường rõ ràng để tính lại lịch sử.
- Có thể phục vụ dữ liệu mới mà không chờ hoàn tất toàn bộ batch.
- Cho phép dùng các cơ chế xử lý khác nhau khi hai loại tải có yêu cầu rất khác.
- Hữu ích khi một đường batch đáng tin đã tồn tại và nhu cầu độ mới xuất hiện thêm.

### 3.5. Chi phí và rủi ro

Hai đường thường tạo thêm mã, kiểm tra, trạng thái, hạ tầng và công việc vận hành. Nếu quy tắc nghiệp vụ được triển khai khác nhau, kết quả có thể lệch. Mỗi lần sửa logic cần kiểm tra cả hai và cách chuyển giao ranh giới.

Các rủi ro quan trọng gồm:

- Khác ngữ nghĩa thời gian, chống trùng hoặc làm tròn tiền giữa hai đường.
- Hợp nhất bị thiếu hoặc trùng khi công bố batch view mới.
- Người dùng đọc hai phiên bản không nhất quán trong quá trình chuyển đổi.
- Cơ chế điều chỉnh dữ liệu trễ không được thiết kế.
- Khó truy vết một giá trị đã đến từ batch, speed hay một lần hợp nhất nào.

Không nên chọn Lambda chỉ vì hệ thống “vừa có batch vừa có streaming”. Một luồng streaming ghi bảng rồi một tác vụ batch tổng hợp bảng đó chưa nhất thiết có hai view thay thế và hợp nhất theo mô hình Lambda.

## 4. Kiến trúc Kappa

### 4.1. Ý tưởng chính

Kappa đặt trọng tâm vào một đường xử lý luồng cho dữ liệu mới và sử dụng replay khi cần tính lại. Một nguồn có khả năng lưu giữ và đọc lại sự kiện cung cấp đầu vào cho việc khôi phục hoặc tái tính toán.

```mermaid
flowchart LR
    A[Nguồn sự kiện hoặc thay đổi] --> B[Nguồn có thể đọc lại]
    B --> C[Đường xử lý luồng]
    C --> D[View hoặc bảng phục vụ]
    D --> E[Người dùng]
    B -. replay .-> F[Phiên bản xử lý mới]
    F -. kiểm chứng và chuyển đổi .-> D
```

“Một đường” chủ yếu nói về cách biểu diễn logic xử lý. Khi nâng cấp, vẫn có thể chạy hai phiên bản song song một thời gian, có dữ liệu lưu trữ lịch sử và có các tác vụ vận hành khác. Kappa không có nghĩa toàn bộ nền tảng chỉ có một tiến trình hoặc không bao giờ có công việc hữu hạn.

### 4.2. Replay cần những điều kiện gì?

Replay là đọc lại dữ liệu đã được giữ để thực hiện lại tính toán. Nó chỉ có thể tái tạo kết quả mong muốn nếu đầu vào và ngữ nghĩa đủ rõ.

| Điều kiện | Vì sao cần |
|---|---|
| Dữ liệu cần thiết còn tồn tại | Không thể đọc lại những sự kiện đã bị xóa mà không có nguồn thay thế |
| Có định danh, thứ tự và ngữ nghĩa sự kiện phù hợp | Phân biệt bản sao, phiên bản và thao tác cập nhật/xóa |
| Logic có thể tái hiện | Tránh phụ thuộc không kiểm soát vào giờ hiện tại, số ngẫu nhiên hoặc dịch vụ bên ngoài |
| Dữ liệu tham chiếu có lịch sử hoặc quy tắc phiên bản | Một bảng tỷ giá hiện tại không tự tái tạo kết quả dùng tỷ giá quá khứ |
| Đầu ra xử lý được việc ghi lại | Không cộng trùng hoặc lặp tác động như gửi thông báo |
| Năng lực đủ để bắt kịp | Replay có thể mất rất lâu nếu chỉ ngang tốc độ dữ liệu mới |
| Có cách công bố phiên bản mới | Người dùng không bị trộn dữ liệu cũ và mới ngoài thiết kế |

Một nhật ký được compact để chỉ giữ giá trị gần nhất cho mỗi khóa có thể phù hợp xây lại trạng thái hiện tại trong một số điều kiện. Nó không mặc nhiên giữ đầy đủ mọi thay đổi để tái tính mọi chỉ số lịch sử. Cần hiểu chính sách giữ và xóa của nguồn, không chỉ xác nhận rằng nguồn “có log”.

### 4.3. Một cách thay đổi logic

Một quy trình thường dùng là:

1. Xác định phạm vi và phiên bản đầu vào cần tính lại.
2. Tạo phiên bản xử lý và đầu ra mới, tách với đầu ra đang phục vụ.
3. Replay lịch sử và tiếp tục nhận dữ liệu mới theo cơ chế có tiến độ rõ ràng.
4. Kiểm tra tính đúng, đầy đủ và khả năng bắt kịp.
5. Chuyển người đọc sang phiên bản mới theo cơ chế nhất quán.
6. Giữ khả năng quay lại hoặc đối chiếu trong thời hạn phù hợp, rồi dọn phiên bản cũ theo chính sách.

Nếu replay trực tiếp vào đầu ra hiện tại bằng phép cộng, có thể tạo số liệu gấp đôi. Nếu đầu ra phát thông báo hoặc gọi hệ thống ngoài, cần cách tách tác động thật khỏi việc tính lại. Ghi lại dữ liệu không đồng nghĩa được thực hiện lại mọi hành động nghiệp vụ.

### 4.4. Lợi ích có thể có

- Giảm việc duy trì hai triển khai nghiệp vụ riêng cho batch và speed.
- Tập trung cơ chế xử lý trạng thái và dữ liệu mới trong một mô hình.
- Có thể dùng replay để xây view mới hoặc phục hồi khi đầu vào còn đầy đủ.

### 4.5. Chi phí và rủi ro

- Thời hạn giữ sự kiện và dữ liệu tham chiếu có thể tạo chi phí đáng kể.
- Replay dài có thể gây áp lực lên nguồn, xử lý và đích ghi.
- Ngữ nghĩa trạng thái, dữ liệu trễ và nâng cấp phải được kiểm soát.
- Đổi logic không có nghĩa có thể dùng nguyên trạng thái cũ; cần xem tính tương thích hoặc xây lại.
- Một số phép tính toàn cục hoặc xử lý lịch sử rất lớn có thể phù hợp hơn với cách thực thi hữu hạn riêng.

Kappa không phải lời hứa rằng mọi bài toán đều nên chuyển thành luồng liên tục. Nếu nhu cầu chủ yếu là báo cáo ngày và dữ liệu chỉ được giao theo tệp ngày, thêm một nền vận hành luồng có thể tạo nhiều chi phí mà không tăng giá trị sử dụng.

## 5. Xử lý thống nhất lô với luồng

### 5.1. Thống nhất mô hình, không xóa bỏ khác biệt của đầu vào

Cách tiếp cận thống nhất xem dữ liệu hữu hạn và dữ liệu tiếp tục phát sinh trong cùng một mô hình xử lý hoặc API. Một phép biến đổi có thể được mô tả một lần rồi chạy trên lịch sử hữu hạn hoặc trên dữ liệu mới, trong phạm vi hệ thống hỗ trợ.

```mermaid
flowchart LR
    A[Đầu vào hữu hạn] --> C[Mô hình biến đổi dùng chung]
    B[Đầu vào tiếp tục phát sinh] --> C
    C --> D[Cơ chế thực thi phù hợp]
    D --> E[Kết quả có ngữ nghĩa công bố rõ ràng]
```

Đầu vào hữu hạn có điểm kết thúc. Một số tính toán có thể hoàn tất khi đã đọc hết. Đầu vào không có điểm kết thúc tự nhiên cần quy tắc cửa sổ, tiến độ thời gian hoặc chính sách trạng thái để tạo và chốt kết quả.

Vì vậy, thống nhất API không có nghĩa tất cả truy vấn batch đều chạy được nguyên dạng trên luồng không giới hạn, hoặc mọi phép toán có cùng chi phí.

### 5.2. Phân biệt mô hình thống nhất và cơ chế thực thi

Một công cụ có thể cung cấp mô hình streaming nhưng thực thi theo vi lô. Một công cụ khác xử lý dữ liệu liên tục. Cả hai có thể hỗ trợ một phần phép toán trên dữ liệu hữu hạn và không hữu hạn.

Đối với thiết kế, cần trả lời:

- Phép toán nào được hỗ trợ cho từng loại đầu vào?
- Khi nào kết quả được phát ra và có thể thay đổi?
- Trạng thái được giới hạn và phục hồi như thế nào?
- Tối ưu cho dữ liệu hữu hạn có khác tối ưu cho luồng không?
- Tác động đầu ra có cùng cơ chế bảo đảm không?

Spark có thể tham gia các bài toán batch và streaming theo những mô hình mà nền tảng hỗ trợ. Điều đó không tự chứng minh hai job có cùng kết quả nếu chúng dùng cách phân cửa sổ, dữ liệu tham chiếu hoặc kiểu ghi khác nhau.

### 5.3. Điều kiện để kết quả lô và luồng tương đương

Cần đối chiếu ít nhất các yếu tố sau:

| Yếu tố | Ví dụ gây khác kết quả |
|---|---|
| Phạm vi đầu vào | Batch có thêm dữ liệu trễ mà luồng đã loại |
| Mức chi tiết và chống trùng | Batch chọn một phiên bản, luồng cộng mọi sự kiện |
| Thời gian và múi giờ | Một đường dùng event time, đường khác dùng processing time |
| Quy tắc chốt | Batch đợi hết phạm vi, luồng chốt theo watermark |
| Dữ liệu tham chiếu | Replay dùng trạng thái hiện tại thay vì trạng thái có hiệu lực khi sự kiện xảy ra |
| Phép tính | Sai khác làm tròn hoặc thứ tự cộng số thực |
| Tác động đầu ra | Một đường thay bảng, đường khác cộng thêm |
| Phiên bản logic | Thay đổi cấu hình hoặc thư viện giữa hai lần chạy |

Dùng chung hàm chuẩn hóa hoặc mã biến đổi giúp giảm sai khác, nhưng các điều kiện xung quanh vẫn phải được kiểm chứng. Nếu có sai khác được chấp nhận, cần mô tả rõ phạm vi và độ lệch cho phép.

### 5.4. Quan hệ với Lambda và Kappa

Lambda và Kappa tập trung vào cách tổ chức kiến trúc và tái tính toán. Thống nhất lô với luồng tập trung nhiều vào mô hình biểu diễn và thực thi. Chúng không phải ba lựa chọn hoàn toàn loại trừ.

Một thiết kế Lambda có thể dùng cùng thư viện nghiệp vụ cho hai đường. Một thiết kế theo tinh thần Kappa có thể dùng nguồn lịch sử hữu hạn để replay bằng cơ chế tối ưu cho batch. Một nền tảng thống nhất vẫn có thể phải duy trì đầu ra riêng khi chạy lại lịch sử.

Câu hỏi cần thiết là hệ thống thực tế có bao nhiêu đường logic, nguồn nào giữ lịch sử, trạng thái nào phải quản lý và người dùng đọc kết quả gì. Nhãn kiến trúc chỉ giúp thảo luận sau khi những điều này đã rõ.

## 6. So sánh các cách tiếp cận

| Tiêu chí | Lambda | Kappa | Xử lý thống nhất lô với luồng |
|---|---|---|---|
| Trọng tâm | Kết hợp kết quả lịch sử và đường cập nhật nhanh | Một đường logic luồng và replay | Một mô hình hoặc API cho đầu vào hữu hạn và không hữu hạn |
| Tái tính lịch sử | Đường batch rõ ràng | Replay qua logic xử lý phù hợp | Chạy trên đầu vào hữu hạn nếu được hỗ trợ |
| Rủi ro nổi bật | Lệch logic, chồng lấn và chuyển giao view | Thiếu lịch sử, replay chậm, trạng thái và tác động lặp | Nhầm dùng chung API với cùng ngữ nghĩa hoặc cùng hiệu năng |
| Yêu cầu về nguồn | Dữ liệu lịch sử và dữ liệu mới có thể liên hệ rõ | Đọc lại đủ dữ liệu cần thiết hoặc có nguồn lịch sử thay thế | Nguồn và adapter có ranh giới, tiến độ rõ |
| Công bố kết quả mới | Hợp nhất hoặc chuyển giữa các view | Thường xây phiên bản mới rồi chuyển người đọc | Vẫn cần thiết kế theo đầu ra và cơ chế chạy lại |
| Chi phí vận hành | Hai đường và lớp hợp nhất | Luồng dài hạn, lưu giữ và replay | Tùy cơ chế thực thi; vẫn có trạng thái, nguồn và đích |
| Khi đáng đánh giá | Nhu cầu lịch sử và cập nhật nhanh có cơ chế khác biệt rõ | Luồng sự kiện và replay đáp ứng yêu cầu | Muốn giảm phân kỳ mã và dùng mô hình chung trên nhiều loại đầu vào |

Không có thứ tự cố định về chi phí hay độ tin cậy. Một thiết kế Kappa vận hành trạng thái phức tạp có thể khó hơn một Lambda nhỏ đã chuẩn hóa. Một mô hình thống nhất có thể giảm công sức phát triển nhưng vẫn cần nhiều tài nguyên khi replay lịch sử.

## 7. Những câu hỏi quyết định tính khả thi

### 7.1. Dữ liệu lịch sử có đủ không?

Xác định thời hạn giữ, dữ liệu đã bị loại, trạng thái hiện tại và lịch sử thay đổi. Nếu chỉ giữ snapshot hiện tại, không thể mặc định tái tạo mọi kết quả theo thời gian trước đó.

Nếu giữ cả log nóng và dữ liệu lưu trữ dài hạn, cần cách nối các phạm vi, nhận diện bản sao và giữ nguyên semantics của sự kiện. Kho lưu trữ lâu dài có thể hỗ trợ replay, nhưng việc đọc từ đó cũng phải được thiết kế.

### 7.2. Tính toán có thể tái hiện không?

Cần kiểm soát phiên bản mã, cấu hình, schema và dữ liệu tham chiếu. Logic phụ thuộc trực tiếp vào `now()` hoặc gọi một API trả trạng thái hiện tại có thể tạo kết quả khác khi chạy lại.

Có thể cần truyền thời điểm đánh giá như đầu vào, giữ phiên bản tham chiếu hoặc thiết kế mô hình có lịch sử. Không phải mọi sự khác biệt đều là lỗi: nếu mục tiêu là áp logic mới cho toàn bộ lịch sử, kết quả thay đổi là có chủ đích. Điều cần rõ là thay đổi nào được mong đợi.

### 7.3. Replay có thể bắt kịp không?

Giả sử có `B` sự kiện lịch sử cần xử lý, nguồn tiếp tục tạo `λ` sự kiện/giây và đường replay đạt năng lực `μ` sự kiện/giây. Nếu cùng năng lực phải vừa xử lý lịch sử vừa theo kịp dữ liệu mới, một mô hình xấp xỉ là:

```text
Thời gian bắt kịp ≈ B / (μ - λ), với μ > λ
```

Nếu `μ ≤ λ`, không thể bắt kịp theo mô hình ổn định này. Phải xét riêng giới hạn đọc nguồn, ghi đích, trạng thái và các tác vụ đang phục vụ. Năng lực đo trên dữ liệu hiện tại chưa chắc áp dụng cho lịch sử có schema hoặc phân bố khác.

### 7.4. Khi tính lại, người dùng có được phục vụ không?

Cần xác định chạy riêng tài nguyên, đầu ra phiên bản mới, cách chuyển đổi và quy trình quay lại. Chạy replay chung có thể làm pipeline hiện tại chậm và vi phạm SLO dù replay cuối cùng hoàn tất đúng.

Trong một lakehouse, snapshot hoặc giao dịch bảng có thể hỗ trợ một phần việc công bố. Không được suy rằng giao dịch một bảng tự bảo đảm chuyển đổi nhất quán nhiều bảng liên quan. Trong warehouse cũng cần kiểm tra phạm vi giao dịch và cơ chế công bố của nền tảng.

## 8. Vận hành và DataOps cho cả ba cách tiếp cận

### 8.1. Kiểm tra tính đúng

Dùng các bộ dữ kiện có bản sao, cập nhật, xóa, sự kiện đến sai thứ tự, dữ liệu trễ và dữ liệu tham chiếu đổi phiên bản. Kiểm tra theo khóa, phiên bản và giá trị nghiệp vụ, thay vì chỉ so tổng số dòng.

Nếu có hai đường, cần đối chiếu trong cùng phạm vi và điều kiện chốt. Nếu có replay, cần kiểm tra không tạo tác động lặp. Nếu có mô hình chung, cần thử cả đầu vào hữu hạn và không hữu hạn theo các phép toán thực sự sử dụng.

### 8.2. Điều phối và quản lý vòng đời

Bộ điều phối có thể quản lý batch, nạp bù, kiểm tra và chuyển đổi phiên bản. Dịch vụ chạy dài hạn cần thêm quản lý tiến trình, khởi động lại, checkpoint và cảnh báo phù hợp.

Các phép biến đổi phân tích dùng dbt có thể là lớp downstream trong một kiến trúc cập nhật nhanh. Việc lịch dbt chạy định kỳ không tự tạo Lambda; phải xem có các view thay thế và hợp nhất như thế nào.

### 8.3. Khả năng quan sát và truy vết

Nên theo dõi độ trễ đầu cuối, tiến độ nguồn, phần việc chưa xử lý, trạng thái, thời gian checkpoint, tỷ lệ dữ liệu cách ly và mức phục vụ. Các dấu vết nên liên hệ được với phiên bản logic, đầu vào và lần công bố.

Lineage cần giúp trả lời một giá trị được tạo từ đường nào hoặc phiên bản nào. Khi replay sửa lịch sử, metadata giúp xác định báo cáo và ứng dụng bị ảnh hưởng.

### 8.4. Thay đổi và phục hồi

Thử các điểm lỗi sau ghi nhưng trước xác nhận tiến độ. Kiểm chứng trạng thái được khôi phục có tương thích với mã mới không. Có quy trình nạp lại phạm vi, tách đầu ra thử khỏi đầu ra phục vụ và dọn phiên bản cũ theo chính sách.

Các cơ chế “exactly once” chỉ có ý nghĩa trong phạm vi bảo đảm cụ thể của chúng. Phải xem nguồn, trạng thái, đích và tác động bên ngoài có nằm trong cùng cơ chế hay không.

## 9. Bài tập đánh giá kiến trúc

### 9.1. Đề bài

Một doanh nghiệp có luồng sự kiện trạng thái đơn hàng. Mỗi sự kiện có `event_id`, khóa đơn, số thứ tự phiên bản và event time. Nhóm cần một view gần hiện tại và khả năng tính lại 90 ngày khi thay quy tắc phân loại. Các dữ kiện sau là giả định học tập:

- Tốc độ dữ liệu mới ổn định trong mô hình là **1.000 sự kiện/giây**.
- Một lần thay logic cần xử lý **720.000.000 sự kiện** lịch sử.
- Nếu replay trên tài nguyên riêng, phiên bản mới đạt **5.000 sự kiện/giây**, đã bao gồm xử lý và ghi trong mô hình. Nó phải tiếp tục nhận dữ liệu mới trong lúc replay.
- Log truy cập nhanh chỉ giữ **7 ngày**. Kho dữ liệu gốc giữ payload lịch sử **180 ngày**, nhưng chưa xác minh rằng có đủ metadata thứ tự và phiên bản schema để replay chính xác.
- Bảng tham chiếu phân loại hiện chỉ giữ giá trị hiện tại; yêu cầu tính lại chưa nêu dùng phân loại hiện tại hay phân loại có hiệu lực tại thời điểm đơn hàng.
- Đầu ra hiện tại là bảng trạng thái có thể xây một phiên bản mới riêng. Một nhánh khác gửi thông báo cho ứng dụng và không được phép phát lại thông báo cũ chỉ vì replay.

Trả lời:

1. Chỉ từ log 7 ngày, có thể khẳng định replay được 90 ngày không?
2. Theo mô hình tốc độ, thời gian để phiên bản mới bắt kịp là bao nhiêu?
3. Vì sao kết quả tính thời gian chưa đủ để chấp nhận thiết kế Kappa?
4. Nếu chọn Lambda, cần đặc biệt kiểm tra những gì khi hợp nhất batch view và speed view?
5. Dùng chung một API cho batch và streaming có tự giải quyết các khoảng trống của đề không?
6. Đề xuất những việc cần làm rõ trước khi chốt phương án.

### 9.2. Phần tự đối chiếu

**Câu 1.** Không. Log 7 ngày không đủ 90 ngày. Kho gốc 180 ngày có thể là nguồn bổ sung, nhưng phải xác minh đủ dữ liệu và semantics để đọc lại. Thời hạn giữ byte không chứng minh khả năng tái tạo mọi sự kiện cần thiết.

**Câu 2.** Khi cùng phiên bản mới phải xử lý lịch sử và dữ liệu mới:

```text
Năng lực còn lại để bắt kịp = 5.000 - 1.000
                            = 4.000 sự kiện/giây

Thời gian = 720.000.000 / 4.000
          = 180.000 giây
          = 50 giờ
```

Tính `720.000.000 / 5.000 = 40 giờ` sẽ bỏ qua dữ liệu mới tiếp tục đến. 50 giờ là kết quả trong mô hình không đổi của đề; chưa gồm khởi tạo, kiểm chứng, chuyển đổi hoặc các điểm nghẽn không được mô hình hóa.

**Câu 3.** Còn thiếu bằng chứng về nguồn lịch sử, thứ tự và schema; chưa rõ ngữ nghĩa bảng tham chiếu; phải tránh phát lại thông báo; cần kiểm tra đầu ra phiên bản mới và cơ chế chuyển đổi. Kappa chỉ khả thi nếu các điều kiện đó được giải quyết, không phải chỉ vì tốc độ xử lý lớn hơn tốc độ đến.

**Câu 4.** Cần mốc bao phủ có bằng chứng, loại chồng lấn, xử lý dữ liệu trễ và cập nhật/xóa, đối chiếu quy tắc hai đường và kiểm tra công bố view mới. Không cộng trực tiếp hai tổng nếu cùng chứa một phần đơn hàng. Cần làm rõ đầu ra là trạng thái hay số gia.

**Câu 5.** Không. API thống nhất có thể giảm phân kỳ mã, nhưng không tạo lại metadata bị thiếu, không quyết định ngữ nghĩa phân loại và không tự ngăn tác động thông báo lặp. Cần thiết kế nguồn, thời gian, trạng thái và đầu ra tương ứng.

**Câu 6.** Làm rõ mục tiêu tính lại dùng định nghĩa hiện tại hay lịch sử; xác minh kho gốc; quyết định cách đọc nối nguồn nóng và lịch sử; thiết kế phiên bản đầu ra và chuyển đổi; tách nhánh thông báo khỏi replay hoặc áp cơ chế kiểm soát phù hợp; thử tải, lỗi và tính tương đương trên bộ dữ liệu đại diện.

Không đủ dữ kiện để chọn một kiến trúc duy nhất trong bài tập. Kết quả hợp lý là xác định điều kiện khả thi và công việc cần xác minh, sau đó so sánh chi phí và mức phức tạp của các phương án đáp ứng yêu cầu.

## 10. Một khung quyết định thực tế

| Câu hỏi | Nếu chưa có câu trả lời |
|---|---|
| Cần kết quả nhanh đến đâu và có chấp nhận tạm thời không? | Chưa đủ cơ sở chọn speed layer hoặc chế độ cập nhật |
| Dữ liệu lịch sử đầy đủ nằm ở đâu? | Chưa thể cam kết tái tính toán |
| Có thể tái hiện thứ tự, phiên bản và dữ liệu tham chiếu không? | Cần làm rõ ngữ nghĩa trước khi dựa vào replay |
| Đầu ra hỗ trợ thay phiên bản hoặc ghi lại thế nào? | Có rủi ro trộn phiên bản, trùng hoặc tác động lặp |
| Nếu có hai đường, hợp nhất theo ranh giới nào? | Chưa đủ để nghiệm thu Lambda |
| Mô hình chung hỗ trợ những phép toán nào? | Chưa thể khẳng định dùng lại toàn bộ mã |
| Replay và phục hồi mất bao lâu ở tải đại diện? | Chưa thể cam kết RTO hoặc thời gian đổi logic |
| Ai vận hành và kiểm chứng các bước chuyển đổi? | Cần xác định trách nhiệm trước khi bàn giao |

Một kiến trúc tốt cần giải thích được cách phục vụ hiện tại và cách sửa đổi tương lai. Nếu một pipeline batch đơn giản đã đáp ứng nhu cầu, không cần thêm một kiến trúc phức tạp chỉ để mang tên Lambda hay Kappa. Nếu cần nhiều kiểu xử lý, nên giữ ngữ nghĩa dùng chung càng rõ càng tốt và kiểm chứng các ranh giới nơi dữ liệu được chốt, ghi lại hoặc chuyển giao.

## 11. Câu hỏi tự kiểm tra

- Vì sao hai pipeline cùng tồn tại chưa đủ để gọi kiến trúc là Lambda?
- Trong Lambda, dữ liệu đến trễ làm phức tạp ranh giới batch và speed như thế nào?
- Một nguồn log còn dữ liệu 90 ngày có thể vẫn không đủ để tái tính chính xác vì những lý do nào?
- Khi đổi logic, vì sao không nên mặc định dùng nguyên trạng thái cũ?
- Sự khác nhau giữa replay dữ liệu và lặp lại hành động nghiệp vụ là gì?
- Những bằng chứng nào giúp khẳng định kết quả batch và streaming tương đương trong phạm vi đã chốt?

Đánh giá Lambda, Kappa và xử lý thống nhất cần đi từ dữ liệu và ngữ nghĩa đến đường tính toán, trạng thái và công bố kết quả. Khi các điều kiện này rõ ràng, nhóm có thể so sánh mức phức tạp và chi phí dựa trên bằng chứng, đồng thời giữ khả năng phục hồi và tái tính toán đúng với nhu cầu sử dụng.