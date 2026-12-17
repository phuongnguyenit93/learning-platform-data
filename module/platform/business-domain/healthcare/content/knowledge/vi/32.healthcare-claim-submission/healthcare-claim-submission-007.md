# Xác nhận gửi, tiếp nhận và lỗi định dạng theo từng hồ sơ

> **Trọng tâm bài học:** Gắn từng dấu hiệu vào đúng hồ sơ theo dõi, phiên bản và lượt theo dõi bằng chứng cứ giả lập đã được cung cấp, thay vì suy từ nhãn cấp nhóm. **Nguyên tắc cốt lõi:** Tách chứng cứ khỏi diễn giải; giữ riêng khoảng trống, mâu thuẫn và lịch sử, không biến tiếp nhận thành chấp thuận quyền lợi hoặc giao dịch tiền.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và hồ sơ theo dõi đề nghị thanh toán khi xác định đơn vị gắn nhãn.
- Lập bảng ba dấu hiệu độc lập cho đúng hồ sơ, phiên bản và lượt theo dõi, kèm tham chiếu chứng cứ.
- Kiểm chứng cách xử lý chứng cứ cấp nhóm, chứng cứ lặp, chứng cứ đến muộn và chứng cứ thiếu phạm vi mà không ghi đè lịch sử.
- Tính số phạm vi hiện tại có từng dấu hiệu, nêu đúng mẫu số và không cộng các tập chồng lấn.
- Thiết kế tiêu chí nghiệm thu cho bốn biến động giả lập: lịch hẹn trùng, hợp nhất hồ sơ người bệnh, hủy dịch vụ đã thu tiền và điều chỉnh phiên bản kết quả có lưu vết.
- Xác định quyền xem, quyền ghi diễn giải và ranh giới với phân bổ viện phí của người bệnh, bên bảo hiểm và bên khác.

## 1. Phạm vi: nhãn theo dõi không phải kết quả thanh toán

Trong chương **Đề nghị thanh toán** của BUSINESS_DOMAIN_HEALTHCARE, bài này phân tích cách một cơ sở y tế theo dõi nội bộ ba loại dấu hiệu: **đã gửi**, **đã tiếp nhận** và **ngoại lệ định dạng** theo từng hồ sơ. Mục đích là giúp nhân viên vận hành không nhầm một dấu hiệu ở cấp nhóm với bằng chứng ở cấp hồ sơ, không nhầm phiên bản cũ với phiên bản hiện tại, và không suy diễn rằng một hồ sơ đã được chấp thuận hoặc đã có tiền về.

> **Ranh giới của bài:** Toàn bộ tên, mã và chứng cứ đều giả lập. Ba nhãn tiếng Anh `sent`, `received`, `format exception` chỉ là nhãn hàng đợi nội bộ được cung cấp trong tình huống học tập. Chúng không đại diện cho thông điệp, giao thức, mã phản hồi, cấu trúc hồ sơ hay quy trình của tổ chức bảo hiểm có thật. Chứng cứ được coi là tài liệu mờ đục đã được cung cấp sẵn; bài không hướng dẫn tạo, giải mã, nộp hồ sơ, gửi lại hay liên hệ bên ngoài.

Trong phạm vi này:

- **Đã gửi (`sent`)**: có chứng cứ giả lập được chỉ định là đủ để ghi nhận dấu hiệu “đã gửi” cho đúng đối tượng theo dõi. Không chỉ vì có một thao tác nội bộ hay một nhãn ở cấp nhóm mà tự kết luận từng hồ sơ đã gửi.
- **Đã tiếp nhận (`received`)**: có chứng cứ giả lập được chỉ định là đủ để ghi nhận dấu hiệu “đã tiếp nhận” cho đúng hồ sơ, phiên bản và lượt theo dõi. Đây không phải chấp thuận nội dung, quyền lợi, số tiền hay thanh toán.
- **Ngoại lệ định dạng (`format exception`)**: có chứng cứ giả lập ghi nhận một ngoại lệ thuộc nhóm định dạng trong phạm vi xác định. Nhãn không tiết lộ lỗi kỹ thuật cụ thể, không cho phép suy ra nguyên nhân, cách sửa hay kết quả xét duyệt.

Các khái niệm BA nền tảng đã được học ở BUSINESS_ANALYSIS. Nội dung dưới đây tập trung vào điểm đặc thù vận hành y tế: nhiều đối tượng cùng liên quan một người bệnh, nhiều phiên bản có thể đồng thời tồn tại và việc gán nhầm trạng thái có thể làm sai danh sách công việc hoặc tạo kỳ vọng sai về viện phí.

## 2. Phân biệt đối tượng trước khi gắn nhãn

### 2.1. “Hồ sơ” trong bài là hồ sơ theo dõi đề nghị thanh toán

Cụm từ “theo từng hồ sơ” không có nghĩa là lấy mã người bệnh làm đơn vị cập nhật. Cần tách các đối tượng sau:

| Đối tượng | Dùng để phân biệt điều gì? | Không được suy ra điều gì? |
|---|---|---|
| Hồ sơ người bệnh | Nhận diện người trong hệ thống vận hành | Tất cả hồ sơ đề nghị của người đó có cùng trạng thái |
| Lịch hẹn | Kế hoạch đến cơ sở vào một khoảng thời gian | Đã phát sinh lượt khám, dịch vụ hay nghĩa vụ thanh toán |
| Lượt khám | Lần tiếp nhận và xử lý nghiệp vụ cụ thể | Mỗi lượt khám chỉ có một hồ sơ đề nghị hoặc một phiên bản |
| Chỉ định dịch vụ | Yêu cầu nghiệp vụ cho một dịch vụ | Dịch vụ đã thực hiện, đã có kết quả hoặc đã được bên chi trả chấp thuận |
| Kết quả | Thông tin kết quả có phiên bản và nguồn gốc | Nhãn tiếp nhận hồ sơ xác nhận tính đúng đắn chuyên môn của kết quả |
| Hồ sơ theo dõi đề nghị thanh toán | Đơn vị nội bộ đang được theo dõi trong bài | Là bản thay thế cho hồ sơ người bệnh hay sổ thu tiền |
| Phiên bản hồ sơ theo dõi | Một bản nội dung được phân biệt với bản trước | Phiên bản mới tự thừa hưởng bằng chứng tiếp nhận bản cũ |
| Lượt theo dõi | Một lần theo dõi riêng được gắn với một phiên bản trong dữ liệu giả lập | Mọi chứng cứ cùng hồ sơ đều thuộc cùng lượt |

Tên gọi “lượt theo dõi” chỉ giúp tách dòng lịch sử trong bài. Nó không mô tả một thủ tục thực tế, không phải hướng dẫn thực hiện thêm lần gửi.

### 2.2. Phạm vi nhận diện tối thiểu

Để gắn một dấu hiệu vào đúng đối tượng trong mô phỏng, người phân tích phải trả lời được:

1. Đây là hồ sơ theo dõi nào?
2. Chứng cứ nói về phiên bản nào?
3. Chứng cứ nói về lượt theo dõi nào?
4. Chứng cứ áp dụng cho một hồ sơ, một tập hồ sơ được liệt kê rõ hay chỉ cấp nhóm?
5. Chứng cứ nào được dùng và có mâu thuẫn chưa xử lý không?

Đây là **các chiều nhận diện nghiệp vụ**, không phải danh sách trường của một định dạng thật. Nếu một chiều bắt buộc chưa rõ, giữ dấu hiệu ở danh sách cần làm rõ thay vì đoán theo tên người bệnh, số tiền hoặc vị trí dòng.

**Ví dụ:** Người giả lập NB-M có hai lịch hẹn trùng thời gian. Một lịch được hủy trước tiếp nhận; lịch còn lại gắn với lượt khám LK-M. Dấu hiệu `received` của hồ sơ theo dõi thuộc LK-M không chứng minh lịch bị hủy đã phát sinh hồ sơ và càng không được nhân đôi sang một hồ sơ khác chỉ vì cùng người bệnh.

## 3. Tách chứng cứ, diễn giải và trạng thái hiển thị

Một bảng vận hành dễ gây hiểu nhầm nếu chỉ có một cột “Trạng thái”. Bài này dùng ba lớp khái niệm để giữ được nguồn gốc kết luận:

### 3.1. Lớp chứng cứ được cung cấp

Lưu dấu vết tham chiếu tới chứng cứ giả lập, phạm vi mà chứng cứ đã được xác định là áp dụng, và hai mốc quan sát:

- **Mốc sự kiện:** thứ tự hoặc thời điểm được nêu sẵn trong bộ dữ kiện.
- **Mốc ghi nhận:** lúc dấu hiệu được đưa vào bảng theo dõi nội bộ.

Hai mốc có thể khác thứ tự. Một chứng cứ được ghi nhận sau không nhất thiết mô tả sự kiện mới hơn. Trong bài, tham chiếu như “CC-71” chỉ trỏ tới một dữ kiện giả lập đã cung cấp, không phải đường dẫn tới hệ thống thật.

Không sao chép thông tin định danh, nội dung kết quả hay dữ liệu nhạy cảm không cần thiết vào bảng theo dõi. Người xử lý ngoại lệ có thể cần biết hồ sơ nào bị ảnh hưởng nhưng không vì thế cần xem toàn bộ hồ sơ người bệnh.

### 3.2. Lớp diễn giải nội bộ

Ghi rõ vì sao chứng cứ đủ hoặc chưa đủ để gắn nhãn:

- “Phạm vi khớp HST-A, bản 1, lượt A1”.
- “Chỉ xác nhận nhóm N-M; chưa có danh sách thành viên được xác nhận”.
- “Cùng chứng cứ đã được ghi nhận trước đó; không tạo thêm một hồ sơ được tiếp nhận”.
- “Có hai kết luận đối lập cho cùng phạm vi; chờ rà soát nội bộ”.

Không tự tạo một ý nghĩa nghiệp vụ chi tiết hơn nội dung chứng cứ. Ví dụ, từ `format exception` không được suy ra “sai giấy tờ”, “không đủ quyền lợi” hay “bị từ chối thanh toán”.

### 3.3. Lớp hiển thị để điều phối công việc

Một hồ sơ có thể hiển thị đồng thời:

- Có bằng chứng `sent` cho phiên bản hiện tại.
- Chưa đủ bằng chứng `received` cho cùng phiên bản và lượt theo dõi.
- Có hoặc không có `format exception` trong phạm vi đó.
- Có hoặc không có điểm cần rà soát về phạm vi, thứ tự hay mâu thuẫn.

Không ép mọi dấu hiệu thành một chuỗi tuyến tính “gửi → nhận → hoàn tất”. Đặc biệt, **ngoại lệ không phải một bậc sau tiếp nhận**, và **tiếp nhận không phải trạng thái đóng toàn bộ công việc**.

Một nhãn tổng hợp có thể dùng để sắp xếp danh sách, nhưng luôn phải cho người có quyền xem được các chiều thành phần và lý do tổng hợp. “Cần rà soát” hữu ích hơn một màu xanh khi chứng cứ còn mâu thuẫn.

### 3.4. Sơ đồ phân loại chứng cứ trong bảng học tập

```mermaid
flowchart TD
    A["Chứng cứ giả lập có sẵn"] --> B["Xác định hồ sơ, phiên bản, lượt và phạm vi"]
    B --> C{"Phạm vi đủ rõ?"}
    C -->|Chưa| D["Giữ riêng chứng cứ cấp nhóm hoặc chưa rõ phạm vi"]
    C -->|Đủ| E{"Trùng hoặc mâu thuẫn?"}
    E -->|Trùng| F["Giữ dấu vết nhập lặp, không tăng số đếm"]
    E -->|Mâu thuẫn| G["Giữ hai nguồn, phân công rà soát nội bộ"]
    E -->|Không| H["Ghi dấu hiệu độc lập cho đúng phạm vi"]
    D --> I["Lưu diễn giải, người ghi và điều còn chưa biết"]
    F --> I
    G --> I
    H --> I
    I --> J["Tổng hợp theo phạm vi hiện tại, không suy ra quyền lợi hoặc tiền"]
```

Sơ đồ chỉ mô tả cách đọc dữ kiện có sẵn trong lớp học. Không có bước kết nối, gửi, sửa định dạng hay thực hiện hành động với tổ chức bên ngoài; nhánh “chưa rõ” không tự trở thành thất bại.

## 4. Ma trận diễn giải trong mô phỏng

Các quy tắc dưới đây là quy ước riêng của tình huống học tập, không phải quy định của một bên chi trả.

| Dữ kiện được cung cấp | Có thể ghi nhận | Không được kết luận | Việc nội bộ còn mở |
|---|---|---|---|
| Chỉ có `sent` khớp đầy đủ phạm vi | Có bằng chứng đã gửi cho phạm vi đó | Đã tiếp nhận, đã xét duyệt, đã thanh toán | Theo dõi khoảng trống chứng cứ theo lịch rà soát giả lập |
| Chỉ có `received` khớp đầy đủ phạm vi | Có bằng chứng tiếp nhận cho phạm vi đó | Tự tạo thêm bằng chứng `sent` còn thiếu | Ghi riêng khoảng trống lịch sử; không phủ nhận chứng cứ tiếp nhận hợp lệ |
| Có cả `sent` và `received` khớp cùng phạm vi | Hai dấu hiệu đều có bằng chứng | Đã chấp thuận số tiền hoặc tiền đã về | Công việc xét duyệt và tiền, nếu có, thuộc các sổ khác |
| Có `format exception` khớp đầy đủ phạm vi | Có ngoại lệ được ghi nhận cho phạm vi đó | Mọi hồ sơ trong nhóm đều lỗi; lỗi đồng nghĩa từ chối quyền lợi | Phân công rà soát nội bộ, giữ nguyên nguồn chứng cứ |
| Nhóm có `received` nhưng chưa rõ thành viên | Có dấu hiệu ở cấp nhóm | Mỗi hồ sơ trong nhóm đã tiếp nhận | Giữ riêng phần chưa đủ bằng chứng cấp hồ sơ |
| `received` thuộc bản cũ, `sent` thuộc bản hiện tại | Bản cũ có tiếp nhận; bản hiện tại có gửi | Bản hiện tại đã tiếp nhận | Hiển thị hai phiên bản, không kế thừa nhãn |
| Hai chứng cứ mâu thuẫn cùng phạm vi | Có mâu thuẫn cần làm rõ | Chọn tùy ý chứng cứ mới ghi nhận nhất | Đưa vào danh sách rà soát, không xóa lịch sử |
| Một chứng cứ bị ghi nhận lặp | Lịch sử có lần nhập lặp | Có thêm một lần tiếp nhận hoặc thêm một hồ sơ | Đánh dấu trùng tham chiếu, tránh đếm lặp |

**Phân biệt hai câu:** “Chưa có bằng chứng tiếp nhận” nói về điều đang biết. “Không được tiếp nhận” khẳng định một kết quả. Khi dữ kiện chỉ thiếu, dùng câu thứ nhất.

## 5. Theo dõi nhiều phiên bản mà không mất dòng lịch sử

### 5.1. Không đổi nhãn quá khứ để làm đẹp trạng thái hiện tại

Giả sử HST-B bản 1 đã có `received`. Sau đó dữ liệu nghiệp vụ giả lập xuất hiện một bản 2, được xác định riêng là bản cần theo dõi hiện tại. Bảng theo dõi cần giữ được cả hai sự thật:

- Bản 1 từng có bằng chứng tiếp nhận.
- Bản 2 chưa có bằng chứng tiếp nhận nếu bộ dữ kiện chưa cung cấp.

Không sửa bản 1 thành “chưa nhận” để đồng nhất toàn hồ sơ; cũng không đưa `received` của bản 1 sang bản 2. Từ việc có bản mới không suy ra một hành động gửi lại hoặc một quyết định của bên ngoài đã xảy ra.

Nếu kết quả nghiệp vụ có điều chỉnh phiên bản, người phân tích chỉ ghi nhận quan hệ nguồn gốc đã được cung cấp: hồ sơ theo dõi nào gắn với bản kết quả nào. Bài không đánh giá nội dung kết quả, không quyết định phải điều chỉnh hồ sơ ra ngoài và không hướng dẫn điều trị.

### 5.2. Sự kiện đến muộn không được làm lùi trạng thái bằng cách ghi đè

Có trường hợp dấu hiệu `received` được ghi nhận trước trong bảng, còn chứng cứ `sent` của cùng phạm vi được đưa vào sau. Bổ sung chứng cứ `sent` làm đầy lịch sử, không có nghĩa hồ sơ “quay lại trạng thái đã gửi”.

Ngược lại, nếu `format exception` được ghi nhận muộn nhưng liên quan bản cũ, cần để ngoại lệ ở bản cũ. Không tự coi phiên bản hiện tại có lỗi. Một hồ sơ có lịch sử ngoại lệ không đồng nghĩa mọi phiên bản về sau đều là ngoại lệ.

### 5.3. Gộp hồ sơ người bệnh không gộp các dấu hiệu một cách cơ học

Khi tình huống giả lập cho biết hai hồ sơ người bệnh đã được người có quyền phê duyệt hợp nhất, phải giữ được liên kết nguồn trước và sau hợp nhất. Không vì cùng trỏ tới một người bệnh sau hợp nhất mà hợp nhất luôn hai hồ sơ theo dõi đề nghị thanh toán, cộng dồn số lần tiếp nhận hoặc lấy nhãn tốt hơn áp cho cả hai.

Bài chỉ phân tích hậu quả đối với bảng theo dõi sau một quyết định hợp nhất đã được cung cấp. Không hướng dẫn thực hiện hợp nhất hay vượt quyền phê duyệt.

## 6. Sản phẩm mẫu: một nhóm, bốn hồ sơ, nhiều phạm vi

### 6.1. Bối cảnh và dữ kiện

Cơ sở giả lập Mây Trắng dùng một bảng nội bộ để học cách đọc chứng cứ mờ đục. Nhóm N-M có bốn hồ sơ HST-A, HST-B, HST-C, HST-D. Bốn hồ sơ này độc lập; không cộng các ca hay liên kết quyền lợi giữa chúng.

- HST-A đang theo dõi bản 1, lượt A1.
- HST-B từng theo dõi bản 1, lượt B1; bản 2, lượt B2 được xác định là phạm vi hiện tại.
- HST-C đang theo dõi bản 1, lượt C1.
- HST-D đang theo dõi bản 1, lượt D1.

Các mã trên chỉ là nhãn giảng dạy. Không có dữ liệu người bệnh thật, số tiền, định dạng hồ sơ hoặc thông tin kết nối.

Bộ chứng cứ giả lập đã cung cấp gồm:

| Tham chiếu | Nội dung tóm lược được phép sử dụng | Phạm vi đã xác định |
|---|---|---|
| CC-01 | `sent` | HST-A, bản 1, lượt A1 |
| CC-02 | `received` | HST-A, bản 1, lượt A1 |
| CC-03 | `received` | HST-B, bản 1, lượt B1 |
| CC-04 | `sent` | HST-B, bản 2, lượt B2 |
| CC-05 | `format exception` | HST-C, bản 1, lượt C1 |
| CC-06 | `received` | Nhóm N-M; chưa xác định hồ sơ thành viên nào được bao phủ |
| CC-07 | `received` | HST-D, bản 1, lượt D1 |
| CC-08 | Lần ghi nhận lặp của chính CC-07 | Không phải một chứng cứ tiếp nhận độc lập |

Dữ kiện bổ sung: chưa có chứng cứ `sent` cho C1 hoặc D1; chưa có chứng cứ `received` cho B2. Bộ dữ kiện không có kết quả xét duyệt, xác nhận quyền lợi, xác định phần tiền bên nào chịu hay giao dịch thu/chi.

### 6.2. Bảng theo dõi đúng theo từng phạm vi hiện tại

| Hồ sơ và phạm vi hiện tại | Đã gửi | Đã tiếp nhận | Ngoại lệ định dạng | Ghi chú cần giữ |
|---|---|---|---|---|
| HST-A, bản 1, A1 | Có CC-01 | Có CC-02 | Chưa có chứng cứ ngoại lệ | Không kết luận đã xét duyệt hoặc đã có tiền |
| HST-B, bản 2, B2 | Có CC-04 | Chưa đủ bằng chứng | Chưa có chứng cứ ngoại lệ | CC-03 chỉ thuộc bản 1, B1 |
| HST-C, bản 1, C1 | Chưa đủ bằng chứng | Chưa đủ bằng chứng | Có CC-05 | Không suy ra nguyên nhân cụ thể hoặc tự suy ra dấu hiệu đã gửi |
| HST-D, bản 1, D1 | Chưa đủ bằng chứng | Có CC-07 | Chưa có chứng cứ ngoại lệ | CC-08 là ghi nhận lặp; còn khoảng trống chứng cứ gửi |

Bảng không dùng “không có ngoại lệ” như một khẳng định tuyệt đối. “Chưa có chứng cứ ngoại lệ” chỉ mô tả dữ liệu đang có.

CC-06 được giữ ở cấp nhóm, không dùng để lấp khoảng trống của B2 hoặc C1. Nếu sau này xuất hiện dữ kiện làm rõ phạm vi CC-06, đó là một diễn giải bổ sung có dấu vết, không được âm thầm viết lại bảng quá khứ như thể trước đây đã biết.

### 6.3. Đọc đúng số lượng

Với **bốn phạm vi hiện tại** nêu trên:

- Có bằng chứng `sent`: 2 phạm vi, A1 và B2.
- Có bằng chứng `received`: 2 phạm vi, A1 và D1.
- Có bằng chứng `format exception`: 1 phạm vi, C1.
- Có cả `sent` và `received` cùng phạm vi: 1, A1.
- Chưa đủ bằng chứng `received`: 2 phạm vi, B2 và C1.

Các số đếm dấu hiệu **không loại trừ nhau**. Không cộng 2 + 2 + 1 để kết luận có năm hồ sơ. CC-03 là lịch sử bản cũ; CC-06 là chứng cứ cấp nhóm chưa phân bổ; CC-08 là ghi nhận lặp. Cả ba đều không làm tăng số hồ sơ hiện tại đã tiếp nhận.

Câu báo cáo phù hợp: “Trong 4 phạm vi hiện tại, 2 có bằng chứng tiếp nhận cấp hồ sơ. Một dấu hiệu tiếp nhận cấp nhóm chưa rõ phạm vi được giữ riêng. Chưa có dữ liệu xét duyệt hoặc giao dịch tiền trong tình huống này.”

Câu không phù hợp: “Đã nhận 3/4, đã hoàn tất 75% thanh toán.” Câu đó vừa phân bổ tùy tiện chứng cứ cấp nhóm vừa đánh đồng tiếp nhận với tiền.

### 6.4. Các nhánh mở rộng để kiểm tra thiết kế

**Nhánh A: CC-09 xác nhận `received` cho B2.** Bảng hiện tại của HST-B được bổ sung dấu hiệu này với CC-09. CC-03 vẫn là bằng chứng lịch sử cho B1. Không xóa hoặc thay nguồn CC-03 để tạo cảm giác B2 đã tiếp nhận từ trước.

**Nhánh B: xuất hiện dấu hiệu về CC-05 nhưng không rõ thuộc C1 hay bản cũ.** Không tự thay đổi ngoại lệ hiện tại. Ghi nhận dữ kiện mới là chưa xác định phạm vi và phân công rà soát nội bộ. Không suy đoán rằng ngoại lệ đã hết.

**Nhánh C: một dịch vụ liên quan HST-A bị hủy sau khi thu tiền trong dữ kiện nghiệp vụ riêng.** Nhãn `received` của A1 không phải chứng cứ hoàn tiền, không tự đảo giao dịch và không xác định phần trách nhiệm mới. Nếu bảng theo dõi cần hiển thị liên kết, chỉ dẫn tới bản ghi hủy/hoàn nội bộ đã được cung cấp và nêu rõ đây là luồng khác. Không dùng bài học này để thực hiện hoàn tiền hoặc điều chỉnh hồ sơ bên ngoài.

**Nhánh D: có kết quả điều chỉnh phiên bản liên quan HST-B.** Giữ liên kết phiên bản và lịch sử theo dữ kiện được cung cấp. Không suy ra CC-03 hoặc CC-09 xác nhận kết quả điều chỉnh, và không tự quyết định hành động chuyên môn hay hành động đề nghị thanh toán tiếp theo.

### 6.5. Giải thích thiết kế và tiêu chí chấp nhận hoàn chỉnh

Sản phẩm của ca là bảng tại 6.2, báo cáo số đếm tại 6.3 và bộ quy tắc chấp nhận dưới đây. Đầu vào chỉ là CC-01 đến CC-08 cùng bốn phạm vi hiện tại; nhánh A–D là các kiểm tra độc lập, không tự nhập thêm vào báo cáo gốc.

| Điểm thiết kế | Lý do chọn và hệ quả đối với sản phẩm |
|---|---|
| Dùng hồ sơ + phiên bản + lượt làm phạm vi kết luận | Một người bệnh có thể có nhiều lượt khám và nhiều bản theo dõi; cách này giữ CC-03 ở B1 thay vì làm B2 có tiếp nhận giả. |
| Tách ba dấu hiệu thành ba cột | D1 có tiếp nhận nhưng thiếu chứng cứ gửi vẫn biểu diễn được; không cần bịa lịch sử để ép đủ một chuỗi trạng thái. |
| Giữ chứng cứ cấp nhóm và bản ghi trùng riêng | CC-06 chưa phân bổ và CC-08 không độc lập; không biến chúng thành hồ sơ thứ ba đã tiếp nhận. |
| Tách liên kết viện phí và quyền xem khỏi nhãn | Không có căn cứ phân bổ tiền trong ca; bảng không được tự điền phần người bệnh, bảo hiểm hay bên khác chịu hoặc mở toàn bộ hồ sơ nhạy cảm. |

| Mã | Given — dữ kiện có sẵn | When — thao tác phân tích nội bộ | Then — đầu ra nghiệm thu |
|---|---|---|---|
| AC-01 | Chỉ dùng CC-01 đến CC-08 | Chốt bảng theo bốn phạm vi hiện tại | Có gửi ở A1, B2; tiếp nhận ở A1, D1; ngoại lệ ở C1; các khoảng trống như bảng 6.2. |
| AC-02 | CC-03 khớp B1, B2 là hiện tại | Xem HST-B | Hiển thị lịch sử B1 riêng; B2 chưa đủ bằng chứng tiếp nhận, không kế thừa từ B1. |
| AC-03 | CC-06 chỉ có phạm vi nhóm | Tổng hợp số phạm vi tiếp nhận | Kết quả vẫn là 2/4; dấu hiệu cấp nhóm được giữ riêng với lý do chưa phân bổ. |
| AC-04 | CC-08 là ghi nhận lặp CC-07 | Rà soát D1 | Giữ nguồn và dấu vết lặp; D1 chỉ được tính một lần có tiếp nhận, khoảng trống gửi vẫn còn. |
| AC-05 | Nhánh A cung cấp riêng CC-09 khớp B2 | Bổ sung diễn giải cho nhánh A | B2 có tiếp nhận theo CC-09, tổng là 3/4 trong riêng nhánh A; ghi người bổ sung và lý do, giữ nguyên lịch sử CC-03. |
| AC-06 | Nhánh B chưa làm rõ phạm vi chứng cứ mới | Rà soát ngoại lệ C1 | Không xóa CC-05 hoặc kết luận hết ngoại lệ; ghi mục chờ làm rõ có người phụ trách, không liên hệ bên ngoài. |

Sau khi nghiệm thu, người rà soát có thể đối chiếu từ báo cáo về từng ô rồi về tham chiếu chứng cứ. Không có kết luận về xét duyệt, số tiền, định dạng kỹ thuật hoặc kết quả chuyên môn nào được tạo thêm trong quá trình đó.

## 7. Ranh giới với xét duyệt và phần viện phí từng bên chịu

Ba nhãn theo dõi không đủ để xác định bên nào chịu bao nhiêu. Cần tách bốn mặt thông tin trong phân tích vận hành:

| Mặt thông tin | Câu hỏi được trả lời | Bài học này có quyết định không? |
|---|---|---|
| Dấu hiệu theo dõi | Có chứng cứ gửi, tiếp nhận, ngoại lệ cho phạm vi nào? | Có, trong mô phỏng và theo chứng cứ đã cho |
| Xét duyệt nội dung/quyền lợi | Đã có quyết định nào, hiệu lực và phạm vi nào? | Không; không có dữ kiện trong ca chính |
| Phân bổ trách nhiệm viện phí | Phần người bệnh, bên bảo hiểm hoặc bên khác được ghi nhận ra sao? | Không tính hoặc thay đổi từ ba nhãn |
| Thu, chi và đối soát tiền | Có giao dịch nào, khớp với chứng từ nào? | Không; tiếp nhận không phải giao dịch |

Nếu một tình huống khác cung cấp sẵn bản phân bổ trách nhiệm đã được người có thẩm quyền xác nhận, bảng theo dõi chỉ tham chiếu bản đó trong phạm vi được phép xem. Không đổi phần người bệnh chịu thành không đồng chỉ vì có `received`; không chuyển phần bảo hiểm sang người bệnh chỉ vì có `format exception`.

Tương tự, một hồ sơ được xem là đã tiếp nhận trong bảng này vẫn có thể còn công việc ở các luồng khác. Nhân viên vận hành không được dùng nhãn đó để hứa thời điểm có tiền, xác nhận quyền lợi hay yêu cầu người bệnh thanh toán thêm. Bài không cung cấp tư vấn pháp lý, tài chính, điều khoản bảo hiểm hoặc hướng dẫn thu tiền.

## 8. Quyền truy cập, trách nhiệm xử lý và dấu vết

### 8.1. Phân quyền theo công việc, không theo sự tiện lợi

Một mô hình quyền giả lập có thể phân tách như sau. Đây là quy ước học tập, không phải ma trận bắt buộc cho cơ sở thật.

| Vai trò giả lập | Có thể xem hoặc ghi gì trong bảng nội bộ? | Ranh giới |
|---|---|---|
| Nhân viên theo dõi | Xem phạm vi được giao, tham chiếu chứng cứ đã được phép; bổ sung ghi nhận và lý do | Không sửa nguồn gốc chứng cứ, không tự quyết định quyền lợi hay tiền |
| Người rà soát ngoại lệ | Xem các điểm thiếu, trùng, mâu thuẫn trong phạm vi phân công; ghi kết luận rà soát nội bộ | Không suy đoán nội dung mờ đục hoặc thực hiện liên hệ ngoài phạm vi bài |
| Người kiểm soát chất lượng | Xem lịch sử thay đổi cần thiết, kiểm tra kết luận có đúng phạm vi không | Không dùng quyền kiểm tra để đọc toàn bộ bệnh án không liên quan |
| Nhân viên viện phí | Xem nhãn theo dõi nếu công việc cần và được cấp quyền | Không lấy nhãn thay thế căn cứ phân bổ, thu hoặc hoàn tiền |

Việc phân công một ngoại lệ chỉ xác định ai tiếp tục rà soát trong mô phỏng. Nó không phải quyền sửa hồ sơ gốc, gửi thông tin, vượt kiểm soát hoặc thay đổi trạng thái của hệ thống bên ngoài.

### 8.2. Một thay đổi cần trả lời được các câu hỏi truy vết

- Ai đã bổ sung hay điều chỉnh diễn giải nội bộ?
- Diễn giải trước và sau khác nhau ở đâu?
- Dựa vào chứng cứ nào, cho hồ sơ, phiên bản, lượt theo dõi nào?
- Thay đổi do dữ kiện mới, sửa gán nhầm phạm vi hay xử lý ghi nhận trùng?
- Việc gì còn chưa biết sau thay đổi?

Giữ dấu vết không đồng nghĩa công khai mọi thông tin cho mọi người. Lịch sử cũng cần giới hạn quyền xem. Một ghi chú sửa gán nhầm chỉ cần nói đủ để hiểu phạm vi sửa, không chép lại dữ liệu người bệnh vào phần mô tả tự do.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế trong mô phỏng | Cách sửa cụ thể — Sai → Đúng |
|---|---|---|
| Đếm dòng chứng cứ thay vì đếm hồ sơ đúng phạm vi | Một chứng cứ nhập ba lần bị tính thành ba hồ sơ; hoặc trộn bản cũ và phạm vi hiện tại vào một tỷ lệ. | “CC-07 và CC-08 là hai hồ sơ nhận” → “D1 là một phạm vi có tiếp nhận; CC-08 là ghi nhận lặp”. Nêu đơn vị đếm, mẫu số và thời điểm chốt; ca chính dùng bốn phạm vi hiện tại. |
| Dùng nhãn tổng hợp che khoảng trống | Chỉ ghi “đã nhận” cho D1 làm người xem tưởng lịch sử gửi cũng đầy đủ, rồi tự tạo dữ kiện cho khớp trình tự mong đợi. | “D1 hoàn tất” → “D1 có tiếp nhận theo CC-07; chưa đủ bằng chứng gửi”. Giữ hai chiều cùng hiển thị, không phủ nhận tiếp nhận hợp lệ. |
| Hiểu ngoại lệ định dạng thành từ chối quyền lợi | Đánh đồng hai kết luận khác nhau khiến người đọc tự quy lỗi, suy ra khoản không được chi trả hoặc tạo hướng dẫn sửa lỗi thật. | “C1 bị từ chối tiền” → “C1 có nhãn ngoại lệ theo CC-05; chưa có dữ kiện quyền lợi”. Bảo toàn phạm vi, nguồn và người rà soát nội bộ, không đoán nguyên nhân kỹ thuật. |
| Coi ngoại lệ biến mất trên màn hình là đã xử lý xong | Đổi bộ lọc, chuyển danh sách hoặc đổi phiên bản hiện tại đều có thể làm ẩn dòng cũ mà không có kết luận kết thúc. | “Không còn thấy CC-05 nên đã hết ngoại lệ” → tra đúng C1 và lịch sử; chỉ ghi kết luận kết thúc khi có dữ kiện đủ rõ cho cùng phạm vi, giữ dấu vết trước–sau. |
| Dùng một mốc chờ để tự kết luận thất bại | Nhầm mốc ưu tiên rà soát với bằng chứng về kết quả; dẫn tới khẳng định chưa được nhận hoặc thực hiện hành động không được giao. | “Qua mốc là bị từ chối” → “Đến mốc rà soát nội bộ, vẫn chưa đủ bằng chứng tiếp nhận”. Chỉ ưu tiên kiểm tra phần chưa biết trong dữ kiện được cung cấp, không suy ra quyền gửi lại hay thời hạn thật. |

## Checklist nghiệm thu

Người phân tích có thể dùng các tiêu chí sau khi xem bản thiết kế bảng theo dõi của ca giả lập:

- [ ] **Nhận diện đúng đơn vị:** Không gắn nhãn đề nghị thanh toán trực tiếp lên người bệnh hay lịch hẹn để thay thế trạng thái hồ sơ theo dõi.
- [ ] **Tách phiên bản và lượt theo dõi:** Có thể xem B1 và B2 riêng; bản hiện tại không kế thừa nhãn của bản trước.
- [ ] **Giữ phạm vi chứng cứ:** CC-06 không tự phân bổ cho bốn hồ sơ; CC-05 chỉ áp dụng C1 theo dữ kiện.
- [ ] **Không cưỡng ép trình tự:** D1 có `received` vẫn được ghi nhận dù thiếu chứng cứ `sent`, đồng thời khoảng trống được hiển thị.
- [ ] **Không đếm lặp:** CC-08 không làm tăng số hồ sơ hoặc số phạm vi tiếp nhận độc lập.
- [ ] **Giữ lịch sử:** Một lần bổ sung chứng cứ hoặc sửa gán nhầm không xóa diễn giải trước đó; có người ghi, lý do và nguồn đối chiếu.
- [ ] **Tách phạm vi tài chính:** Không trường phân bổ trách nhiệm của người bệnh, bên bảo hiểm, bên khác hoặc giao dịch nào bị tự thay đổi bởi ba nhãn theo dõi.
- [ ] **Bảo vệ thông tin:** Vai trò chỉ xem dữ kiện và dấu vết cần cho nhiệm vụ; ghi chú không chứa dữ liệu nhạy cảm thừa.
- [ ] **Đếm có định nghĩa:** Báo cáo nêu rõ mẫu số, phạm vi hiện tại hay lịch sử, thời điểm chốt và các dấu hiệu có thể chồng lấn.
- [ ] **Kết luận vừa đủ:** Nơi thiếu dữ kiện ghi “chưa đủ bằng chứng”, không chuyển thành khẳng định thất bại hoặc thành công.
- [ ] **Kiểm chứng biến động liên quan:** Bốn ca độc lập về lịch trùng, hồ sơ người bệnh hợp nhất, hủy dịch vụ đã thu và kết quả điều chỉnh không tự làm nhân đôi, xóa hoặc kế thừa nhãn; liên kết nguồn vẫn truy vết được.
- [ ] **Giữ phạm vi lớp học:** Chỉ dùng dữ liệu giả lập và chứng cứ mờ đục có sẵn; không có hướng dẫn định dạng thật, giao thức, gửi ra ngoài, chẩn đoán hay điều trị.

Đây là tiêu chí nghiệp vụ cho mô hình học tập. Không phải hướng dẫn kiểm thử giao thức, xác nhận khả năng nộp hồ sơ, sửa định dạng thật hoặc vận hành một kênh trao đổi với bên ngoài.

## Bài thực hành

Giữ nguyên bốn hồ sơ của ca chính cho bài 1–4. Mỗi bài bắt đầu lại từ CC-01 đến CC-08; không cộng dồn các nhánh. Các tham chiếu mới chỉ là mã chứng cứ lớp học, không chứa cấu trúc hoặc nội dung hồ sơ thật.

1. **Cơ bản — bổ sung đúng phiên bản.** Có thêm CC-09, nhãn `received`, xác định rõ HST-B bản 2, B2. Lập dòng B2 sau bổ sung gồm ba dấu hiệu và nguồn, một dòng lịch sử B1 phải giữ, rồi tính lại số phạm vi hiện tại có tiếp nhận. Nêu thông tin cần lưu để biết ai đã bổ sung và vì sao.
2. **Đếm và báo cáo — phạm vi cấp nhóm.** Bản tổng hợp nội bộ ghi “3 hồ sơ đã nhận” vì tính thêm CC-06, không có dữ kiện mới nào làm rõ thành viên. Viết một câu chỉ ra lỗi mẫu số hoặc phạm vi, một câu báo cáo thay thế có cả số đếm cấp hồ sơ lẫn dấu hiệu cấp nhóm và một quy tắc chống đếm CC-08 hai lần.
3. **Biên quyền hạn — tách trách nhiệm viện phí.** Nhân viên viện phí đề nghị đặt phần người bệnh chịu bằng không cho HST-A vì A1 đã tiếp nhận. Đầu vào không có bản phân bổ trách nhiệm hoặc giao dịch. Lập ba dòng “người bệnh / bên bảo hiểm / bên khác” với kết luận biết hay chưa biết, ghi rõ bảng theo dõi có được thay đổi số tiền không; nêu vai trò được xem nhãn theo nguyên tắc cần cho công việc.
4. **Ngoại lệ — chứng cứ thiếu phạm vi.** CC-10 mang nhãn `format exception` nhưng chỉ nêu HST-B, không rõ bản 1 hay bản 2, cũng không rõ lượt. Viết một mục rà soát gồm phần đã biết, phần chưa biết, người phụ trách theo vai trò và ba điều không được thay đổi ở B1/B2. Giải thích vì sao không gắn ngay cho B2 dù B2 là hiện tại.
5. **Tổng hợp — bốn biến động vận hành độc lập.** Dùng bốn dòng dữ kiện dưới đây, mỗi dòng là một nhánh riêng. Lập ma trận nghiệm thu bốn dòng, mỗi dòng gồm đối tượng bị ảnh hưởng, nhãn không được suy ra, liên kết hoặc dấu vết phải giữ và quyền hạn bị giới hạn. Không tạo nội dung kết quả chuyên môn hay hành động ngoài bảng học tập.

| Nhánh độc lập của bài 5 | Dữ kiện giả lập đã được cung cấp |
|---|---|
| Lịch trùng | NB-M có LH-M1 và LH-M2 trùng khoảng hẹn giả lập; LH-M1 đã hủy trước tiếp nhận, LH-M2 gắn LK-M; HST-A là hồ sơ theo dõi thuộc LK-M, A1 có CC-02. Không có hồ sơ theo dõi nào được cung cấp cho LH-M1. |
| Hồ sơ người bệnh trùng | Quyết định nội bộ M-01 của người có quyền đã cho biết NB-U và NB-V được hợp nhất về NB-W. HST-U bản 1, U1 có `received` theo CC-U; HST-V bản 1, V1 chỉ có `sent` theo CC-V. Hai hồ sơ theo dõi vẫn độc lập. |
| Hủy dịch vụ đã thu | Bản ghi giả lập HUY-A cho biết DV-A liên quan HST-A đã hủy sau bản ghi thu THU-A. A1 vẫn có CC-02. Không cung cấp bản phân bổ trách nhiệm hay chứng cứ hoàn tiền. |
| Kết quả điều chỉnh | Bản ghi DIEUCHINH-B cho biết KQ-B bản 2 thay thế bản 1, có người ghi, lý do và liên kết bản trước; không có nội dung chuyên môn. HST-B bản 1 liên kết KQ-B bản 1, HST-B bản 2 liên kết KQ-B bản 2; chỉ B1 có CC-03, B2 chỉ có CC-04. |

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án bài thực hành 1–5</summary>

1. **Bài 1:** B2 có gửi CC-04, tiếp nhận CC-09, chưa có chứng cứ ngoại lệ. B1 giữ tiếp nhận CC-03, không đổi thành B2 hoặc xóa bản cũ. Có 3/4 phạm vi hiện tại có tiếp nhận trong riêng nhánh này: A1, B2, D1. Ghi người bổ sung, mốc ghi nhận, phạm vi B2 và lý do “thêm chứng cứ CC-09”; không ghi B2 đã tiếp nhận từ mốc của B1 vì hai phạm vi khác nhau.
2. **Bài 2:** Sai ở việc biến chứng cứ chỉ rõ cấp nhóm thành một hồ sơ cụ thể, không phải đã tìm được hồ sơ thứ ba. Báo cáo đúng: “Trong 4 phạm vi hiện tại, 2 có bằng chứng tiếp nhận cấp hồ sơ; một dấu hiệu tiếp nhận cấp nhóm chưa rõ phạm vi được giữ riêng.” Chỉ đếm CC-07 một lần cho D1; CC-08 là dấu vết nhập lặp, không tạo thêm chứng cứ độc lập nên cũng không làm tăng số đếm.
3. **Bài 3:** Cả ba dòng “người bệnh chịu”, “bên bảo hiểm chịu”, “bên khác chịu” đều ghi **chưa xác định từ dữ kiện ca này**. “Chưa xác định” không phải số không. Không thay đổi phần tiền, quyền lợi, thu hoặc hoàn từ CC-02 vì đây chỉ là chứng cứ tiếp nhận. Nhân viên viện phí được xem nhãn trong phạm vi nhiệm vụ đã cấp quyền; quyền xem đó không cho phép mở toàn bộ bệnh án hoặc tự duyệt phân bổ.
4. **Bài 4:** Đã biết: CC-10 gắn HST-B và nhãn ngoại lệ. Chưa biết: bản nào, lượt nào, phạm vi áp dụng có khớp hiện tại không. Người rà soát ngoại lệ trong phân công nội bộ giữ mục chờ làm rõ. Không gắn ngoại lệ cho B2; không xóa tiếp nhận CC-03 ở B1; không sửa dấu hiệu gửi CC-04 của B2 hoặc tự suy ra quyền lợi. Bản hiện tại không phải bằng chứng rằng mọi dữ kiện thiếu phạm vi đều thuộc bản đó.
5. **Bài 5:** Ma trận dưới đây là một đầu ra đạt; các dòng không cộng dồn và không thực hiện hợp nhất, hoàn tiền hay sửa kết quả thật.

| Nhánh | Đối tượng và kết luận không được suy ra | Dấu vết hoặc liên kết cần giữ | Giới hạn quyền |
|---|---|---|---|
| Lịch trùng | LH-M1 đã hủy không tự có hồ sơ tiếp nhận; CC-02 chỉ thuộc A1 của HST-A gắn LK-M. | Giữ LH-M1 đã hủy, LH-M2 → LK-M → HST-A; không nhân đôi nhãn sang lịch hủy. | Nhân viên theo dõi chỉ đọc quan hệ đã cung cấp, không tự tạo lượt khám hay mở lịch đã hủy. |
| Hồ sơ người bệnh trùng | NB-W là đích hợp nhất người bệnh, không làm U1 và V1 thành cùng hồ sơ theo dõi; V1 chưa có tiếp nhận. | Giữ NB-U/NB-V → NB-W, tham chiếu M-01, CC-U ở U1 và CC-V ở V1. | Dùng quyết định đã có; không coi quyền ghi diễn giải là quyền phê duyệt hợp nhất hoặc chuyển nhãn. |
| Hủy dịch vụ đã thu | Hủy DV-A không xóa CC-02; tiếp nhận A1 cũng không chứng minh đã hoàn THU-A hoặc đổi bên chịu phí. | Liên kết HUY-A với DV-A và THU-A theo dữ kiện; phần người bệnh/bảo hiểm/bên khác còn chưa xác định, hoàn tiền chưa có chứng cứ. | Nhân viên viện phí chỉ xem liên kết theo quyền; bài không cho phép đảo thu, hoàn tiền hoặc thay đổi phân bổ. |
| Kết quả điều chỉnh | KQ-B bản 2 không thừa hưởng tiếp nhận CC-03 của B1; B2 vẫn chỉ có gửi CC-04. | Giữ hai bản kết quả, liên kết tương ứng với hai bản HST-B và DIEUCHINH-B có người ghi, lý do, bản trước. | Theo dõi nguồn gốc đã cung cấp, không đánh giá nội dung chuyên môn, sửa kết quả hoặc quyết định hành động gửi tiếp. |

Điểm chung là trạng thái của lịch, nhận diện người bệnh, dịch vụ, kết quả và trách nhiệm tiền không được dùng để tự sinh một dấu hiệu hồ sơ khác. Mỗi thay đổi diễn giải nội bộ cần chỉ ra dữ kiện nguồn và phần kết luận vẫn chưa biết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã hồ sơ người bệnh không đủ làm đơn vị gắn nhãn tiếp nhận đề nghị thanh toán?
2. “Chưa có bằng chứng tiếp nhận” khác “không được tiếp nhận” ở điểm nào?
3. Một chứng cứ tiếp nhận hợp lệ được ghi nhận trước chứng cứ gửi cùng phạm vi có buộc phải bị xóa không? Vì sao?
4. Vì sao tổng số phạm vi có gửi, tiếp nhận và ngoại lệ có thể lớn hơn số phạm vi hiện tại?
5. Điều gì xảy ra với kết luận đã biết nếu hai chứng cứ trái nhau cùng khớp một phạm vi?
6. Người kiểm soát chất lượng cần xem lịch sử diễn giải có đồng nghĩa được xem toàn bộ kết quả người bệnh và quyết định tiền không?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án tự kiểm tra 1–6</summary>

1. Một người bệnh có thể có nhiều lịch, lượt khám, hồ sơ theo dõi và phiên bản; mã người bệnh không xác định đúng phạm vi chứng cứ. Cần phân biệt hồ sơ theo dõi, phiên bản, lượt và phạm vi áp dụng để tránh chuyển nhãn nhầm.
2. Câu thứ nhất mô tả giới hạn dữ kiện đang có; câu thứ hai khẳng định một kết quả. Thiếu chứng cứ không đủ tạo kết quả phủ định, nên giữ khoảng trống và điều cần rà soát.
3. Không. Mốc ghi nhận khác mốc sự kiện, nên việc bổ sung chứng cứ gửi chỉ làm đầy lịch sử. Giữ tiếp nhận hợp lệ và dấu vết bổ sung, không ép hồ sơ “lùi” về đã gửi.
4. Ba dấu hiệu độc lập có thể cùng tồn tại trên một phạm vi. Ca chính có 2 gửi + 2 tiếp nhận + 1 ngoại lệ nhưng chỉ 4 phạm vi; tổng 5 là tổng dấu hiệu, không phải số hồ sơ độc lập.
5. Giữ cả hai nguồn và ghi điểm mâu thuẫn chờ rà soát nội bộ; không chọn nguồn nhập sau để ghi đè. Mâu thuẫn làm kết luận chưa chắc chắn, không tự cho phép suy ra thành công, thất bại hoặc sửa dữ liệu nguồn.
6. Không. Quyền kiểm tra chỉ bao phủ dữ kiện cần cho nhiệm vụ; lịch sử cũng bị giới hạn quyền xem. Nhãn theo dõi và quyền đọc lịch sử không thay thế thẩm quyền xem toàn bộ bệnh án, xét duyệt quyền lợi hoặc thay đổi viện phí.

</details>

## Kết luận

Theo dõi tốt không phải là làm cho mọi hồ sơ nhanh chóng có một nhãn “hoàn tất”. Điều cốt lõi là mỗi kết luận đều có **đúng hồ sơ, đúng phiên bản, đúng lượt theo dõi, đúng phạm vi chứng cứ và dấu vết diễn giải**. Khi chưa biết, nói rõ điều chưa biết.

Trong bài học này, `sent`, `received` và `format exception` chỉ hỗ trợ điều phối hàng đợi nội bộ từ dữ kiện giả lập. Chúng không quyết định xét duyệt, phần viện phí từng bên chịu, giao dịch tiền hay bất kỳ nội dung chẩn đoán, điều trị nào.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây chỉ phục vụ đối chiếu khái niệm vòng đời hành chính, quyền truy cập và lưu vết. Chúng không định nghĩa ba nhãn lớp học, không phải căn cứ pháp lý áp dụng cho ca giả lập và không được dùng trong bài để triển khai định dạng, giao thức hoặc gửi hồ sơ thật. Liên kết về cổng chính thức để tra cứu đúng tên tài liệu, không giả định đường dẫn trang con hay phiên bản cụ thể.

1. [Centers for Medicare & Medicaid Services — Medicare Claims Processing Manual](https://www.cms.gov/): Tra cứu tên tài liệu trong bộ Manuals để phân biệt các chủ đề xử lý hồ sơ, quyết định hành chính và thông tin thanh toán; bài chỉ đối chiếu sự khác biệt khái niệm, không trích quy trình nộp hoặc cấu trúc kỹ thuật.
2. [U.S. Department of Health & Human Services — Minimum Necessary Requirement](https://www.hhs.gov/): Tra cứu nguyên tắc giới hạn thông tin sức khỏe cần dùng theo mục đích và vai trò; dùng để rà soát quyền xem tham chiếu chứng cứ thay vì mở toàn bộ hồ sơ người bệnh.
3. [U.S. Department of Health & Human Services — HIPAA Security Rule, Audit Controls, 45 CFR 164.312(b)](https://www.hhs.gov/): Tra cứu khái niệm ghi nhận và kiểm tra hoạt động hệ thống có dữ liệu sức khỏe; dùng để đối chiếu yêu cầu giữ nguồn, người thay đổi và lịch sử diễn giải, không mô tả cách vận hành một hệ thống thật.
