# Đơn giản hóa bảng lớn bằng phân rã quyết định và tái sử dụng tri thức

Một bảng quyết định có hàng chục dòng, mỗi dòng vừa kiểm tra tiền, vừa xét chứng từ, chọn cấp và chọn mẫu thông báo. Đổi một câu chữ có thể phải sửa nhiều dòng; sửa ngưỡng ở một nơi nhưng bỏ sót nơi khác làm logic không nhất quán. Nhóm muốn chia bảng thành nhiều bảng nhỏ, nhưng nếu chỉ chia mỗi mười dòng một bảng, người đọc vẫn phải lần theo điều kiện lặp và không biết kết quả cuối được ghép thế nào.

Đơn giản hóa có ích khi làm rõ **mỗi quyết định trả lời câu hỏi nào, cần thông tin gì và dùng chung logic nào**. Mục tiêu là dễ hiểu, dễ thay đổi và có thể kiểm chứng; giảm số dòng chỉ là một dấu hiệu phụ. Một mô hình nhiều hộp hơn vẫn có thể dễ quản lý hơn, nhưng cũng có thể chỉ chuyển độ phức tạp sang những phụ thuộc khó nhìn.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Nhận ra bảng lớn vì tổ hợp điều kiện độc lập, lặp tri thức hay do quyết định thật sự phức tạp.
- Phân rã theo kết luận trung gian và ranh giới nghiệp vụ có ý nghĩa.
- Tách logic dùng chung thành Business Knowledge Model (BKM) có tham số và hợp đồng rõ.
- Phân biệt tái sử dụng hàm với sử dụng lại kết quả của một trường hợp.
- Giữ đúng hit policy, miền, đầu ra, dữ liệu thiếu và điều kiện áp dụng khi ghép mô hình.
- Lập bằng chứng đối chiếu trước/sau, không chỉ so số dòng hoặc vài ca thông thường.

Ví dụ chính dùng quy trình phiếu. Quy tắc tiền, chứng từ và cấp được cung cấp phải được giữ nguyên. Các chiều kênh/ngôn ngữ, mã thông điệp, cấu trúc đầu ra và cách phân rã là **giả định hoặc đề xuất học tập**, không phải chính sách đã được triển khai ở một tổ chức thật. Những bảng và giả mã trong bài chưa phải tệp DMN thực thi.

## 2. Vì sao bảng có thể lớn lên?

### 2.1. Trộn nhiều câu hỏi vào một bảng

Một bảng có thể cùng trả lời:

- Tiền có hợp lệ không?
- Chứng từ đã đủ chưa, cần bổ sung hay làm rõ?
- Phiếu đủ điều kiện thuộc cấp nào?
- Kết quả cần được diễn đạt bằng mẫu thông điệp nào?

Các câu hỏi có liên quan nhưng không dùng toàn bộ cùng đầu vào. Ngôn ngữ thông điệp không tự đổi cấp duyệt; tiền đã bị chặn không cần phân loại dưới/từ ngưỡng để chọn cấp. Khi mọi chiều được nhân chéo, cùng một quy tắc xuất hiện nhiều lần.

Ví dụ có ba nhóm tiền, ba nhãn chứng từ, hai kênh và hai ngôn ngữ thì có `3 × 3 × 2 × 2 = 36` tổ hợp nhãn lý thuyết. Đó chưa phải 36 quy tắc độc lập cần viết. Một số nhãn chưa được sử dụng vì điều kiện đầu tiên đã chặn; một số chỉ ảnh hưởng phần thông điệp.

### 2.2. Những nguyên nhân khác cần phân biệt

| Dấu hiệu | Khả năng nguyên nhân | Hướng xem xét |
|---|---|---|
| Nhiều dòng chỉ khác kênh hoặc ngôn ngữ | Trộn logic nghiệp vụ với cách trình bày | Tách quyết định thông điệp nếu thật sự độc lập |
| Cùng phép phân cấp xuất hiện ở nhiều bảng | Sao chép tri thức | Dùng một hàm/BKM chung với miền và phiên bản rõ |
| Nhiều điều kiện dài nhưng không có tên | Thiếu kết luận trung gian có nghĩa | Tạo trạng thái hoặc phân loại đủ chi tiết |
| Nhiều ngoại lệ thay kết quả khác nhau | Chính sách có tương tác thật | Phân tích phụ thuộc; không giả định tách độc lập được |
| Dòng trùng, sai ngưỡng, mâu thuẫn | Chất lượng nội dung cần làm rõ | Ghi vấn đề và sửa theo nguồn; không che bằng phân rã |
| Bảng đã nhỏ, các cột cùng quyết định một kết quả | Chưa có nhu cầu tách | Có thể giữ nguyên để tránh thêm tầng gọi |

Không có ngưỡng chung như “trên 20 dòng phải tách”. Một bảng 30 dòng rõ và nhất quán có thể dễ dùng hơn sáu bảng phụ thuộc vòng. Cần xem độ lặp, khả năng giải thích và phạm vi thay đổi.

## 3. Ba kỹ thuật khác nhau

| Kỹ thuật | Thay đổi điều gì? | Ví dụ | Điều phải bảo toàn |
|---|---|---|---|
| Rút gọn điều kiện | Gộp các vùng có cùng kết quả khi hợp lệ | Hai khoảng liền nhau cùng kết quả được diễn đạt chung | Miền và nghĩa hit policy, không tạo chồng lấn/khoảng trống |
| Phân rã quyết định | Tách các câu hỏi/kết luận và ghép bằng phụ thuộc | Điều kiện tiếp nhận → phân cấp → kết quả tổng hợp | Thông tin cần thiết, logic ghép, thứ tự bắt buộc |
| Tái sử dụng tri thức | Đóng gói cùng logic với tham số để nhiều nơi gọi | BKM phân cấp theo tiền | Hợp đồng, nguồn, phiên bản và ánh xạ mỗi nơi gọi |

Đây không phải ba lựa chọn loại trừ nhau. Có thể rút gọn một bảng điều kiện, phân rã phần thông điệp và dùng BKM chung cho phân cấp. Mỗi bước cần lý do và bằng chứng riêng; không dùng số dòng sau cùng để thay việc kiểm tra.

DMN cho phép một quyết định sử dụng kết quả quyết định khác và có thể có không, một hoặc nhiều BKM. Vì vậy phân rã không đồng nghĩa mỗi nút phải có đúng một BKM. [OMG — DMN 1.5, mục 5.3](https://www.omg.org/spec/DMN/1.5/PDF).

## 4. Chọn ranh giới phân rã theo nghĩa nghiệp vụ

### 4.1. Mỗi quyết định cần có một câu hỏi và kết quả rõ

Tên “Bảng 1”, “Nhóm A” hoặc “Mười dòng đầu” không giúp giải thích. Tên “Trạng thái điều kiện tiếp nhận” cho biết kết quả được dùng để quyết định có tiếp tục phân cấp hay không. Tên “Cấp mục tiêu” tách khỏi hành động giao cho cá nhân và quyết định chấp thuận cuối.

Với một phần dự định tách, hỏi:

```text
Câu hỏi là gì, kết quả có những giá trị nào?
Ai sử dụng kết quả và để làm gì?
Đầu vào nào thực sự ảnh hưởng kết quả?
Nguồn/chủ quy tắc và lý do thay đổi là gì?
Có thể kiểm chứng phần này bằng ca rõ không?
Thông tin nào cần giữ để phần tiếp theo không phải đoán?
```

Nếu chưa thể gọi tên kết quả trung gian mà chỉ nói “phần trước của bảng”, cần xem lại ranh giới.

### 4.2. Không nén đầu vào làm mất khác biệt quan trọng

Một nhãn “phiếu lớn” chỉ hữu ích nếu có định nghĩa và đủ để các nơi dùng phân biệt đúng. Nếu cấp cần biết `< 20 triệu` hay `≥ 20 triệu`, nhãn có thể được định nghĩa tương ứng. Nhưng nếu quy tắc khác sau đó cần số tiền chính xác, chỉ truyền nhãn là không đủ.

Tương tự, một cờ “không đạt” có thể gộp tiền sai, chứng từ thiếu và chứng từ chưa rõ. Cả ba đều chưa được chọn cấp, nhưng cần hành vi khác nhau: xử lý tiền trước, trả bổ sung hoặc xác minh. Nếu phần thông điệp/luồng cần phân biệt, giữ trạng thái/lý do phù hợp.

Kết quả trung gian phải đủ chi tiết cho các quyết định sử dụng nó, không cần mang mọi dữ liệu vô hạn. Có thể truyền trạng thái cùng lý do hoặc giữ đầu vào trực tiếp cần thiết bằng quan hệ riêng.

### 4.3. Kiểm tra tính độc lập bằng câu hỏi thay đổi

Muốn tách thông điệp khỏi cấp, cần xác nhận: đổi ngôn ngữ hoặc kênh có làm đổi cấp mục tiêu không? Trong ví dụ bài, **giả định không**. Ngược lại, nếu chính sách thực tế có một điều kiện theo loại kênh, không được tự bỏ cột đó chỉ vì tưởng nó thuộc giao diện.

Một cách đánh giá là thay từng chiều trong miền, giữ các chiều khác và xem đầu ra nào được phép đổi. Những kết luận này cần nguồn nghiệp vụ hoặc bằng chứng đối chiếu, không chỉ dựa vào tên cột.

### 4.4. Tách logic không có nghĩa gọi mọi phần đồng thời

Nếu nghiệp vụ yêu cầu kiểm tra tiền trước, việc đưa tiền và chứng từ vào hai Decision không cho phép xác minh đồng thời rồi chọn bất kỳ kết quả có sẵn. Phụ thuộc dữ liệu nói về giá trị cần dùng, không tự thay điều phối hoạt động.

Phân rã cần mô tả cả điều kiện gọi: sau tiền hợp lệ mới đi sang xét chứng từ; chỉ đủ điều kiện mới chọn cấp. Nếu đóng gói nhiều phần trong một dịch vụ, phải chứng minh cách đánh giá/lấy dữ liệu vẫn giữ thứ tự. Không coi việc vẽ mũi tên là bằng chứng thực thi.

## 5. Tình huống bảng lớn của bài

### 5.1. Những quy tắc không được thay khi đơn giản hóa

Dữ kiện giả lập bắt buộc:

1. **Kiểm tra tiền là số nguyên dương trước tiên.**
2. Tiền hợp lệ nhưng **thiếu chứng từ: trả bổ sung trước chọn cấp**.
3. Tiền hợp lệ và chứng từ đủ: **dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc**.
4. Đo chờ và sai cấp.

Tiền 0, âm, có phần lẻ không hợp lệ; không làm tròn để cho qua. Đúng 20 triệu thuộc giám đốc. Có tệp không tự chứng minh đủ chứng từ; chưa biết không mặc định đủ. Chọn cấp không đồng nghĩa đã phân công cá nhân hoặc đã chấp thuận cuối.

Chưa có chính sách ủy quyền, hủy, thanh toán hay cách sửa phiếu đang xử lý dở. Phân rã không được tự tạo các nội dung đó để lấp một bảng còn thiếu nguồn.

### 5.2. Phần bổ sung giả định để minh họa độ lặp

Giả định nhóm đang dùng một bảng tổng hợp với bốn chiều:

- Ba nhóm tiền đã diễn giải: không hợp lệ; nguyên dương dưới 20 triệu; nguyên dương từ 20 triệu.
- Ba nhãn chứng từ: thiếu, chưa xác định, đủ. Khi tiền sai, nhãn này chưa được dùng để đi tiếp hoặc yêu cầu đánh giá chứng từ.
- Hai kênh tiếp nhận: WEB và API.
- Hai ngôn ngữ thông điệp: VI và EN.

**Giả định chính sách bổ sung:** kênh/ngôn ngữ chỉ chọn mẫu thông điệp, không thay điều kiện hoặc cấp. Mẫu thông điệp phụ thuộc mã kết quả, kênh và ngôn ngữ; cùng mã kết quả dùng cùng quy tắc mẫu dù số tiền hợp lệ ở hai phía ngưỡng. Mã mẫu là định danh để học, không phải nội dung thông báo thực tế đã được duyệt.

Bảng tổng hợp trả ba thành phần:

```text
mãKếtQuả ∈ {SAI_TIEN, BO_SUNG, CAN_XAC_MINH, DINH_TUYEN}
cấpMụcTiêu: có giá trị khi DINH_TUYEN, trường hợp khác chưa chọn cấp
mãMẫu: được chọn theo mãKếtQuả + kênh + ngôn ngữ trong danh mục giả định
```

Đầu vào tiền chưa diễn giải được hoặc thiếu nằm ngoài miền ba nhóm trên, cần cách làm rõ ở kiểm tra đầu vào. Không tự biến chúng thành tiền 0 hoặc mặc định một cấp. Tương tự, kênh/ngôn ngữ ngoài danh mục cần được xử lý theo hợp đồng, không tự dùng một mẫu chưa có nguồn.

### 5.3. Một vài dòng đại diện của bảng trước phân rã

| Nhóm tiền | Chứng từ dùng trong luồng | Kênh | Ngôn ngữ | Mã kết quả | Cấp | Mã mẫu minh họa |
|---|---|---|---|---|---|---|
| Không hợp lệ | Không dùng để đi tiếp | WEB | VI | SAI_TIEN | Chưa chọn | SAI_TIEN_WEB_VI |
| Không hợp lệ | Không dùng để đi tiếp | API | EN | SAI_TIEN | Chưa chọn | SAI_TIEN_API_EN |
| Nguyên dương < 20 triệu | Thiếu | WEB | VI | BO_SUNG | Chưa chọn | BO_SUNG_WEB_VI |
| Nguyên dương ≥ 20 triệu | Thiếu | WEB | VI | BO_SUNG | Chưa chọn | BO_SUNG_WEB_VI |
| Nguyên dương < 20 triệu | Chưa xác định | API | EN | CAN_XAC_MINH | Chưa chọn | CAN_XAC_MINH_API_EN |
| Nguyên dương ≥ 20 triệu | Chưa xác định | API | EN | CAN_XAC_MINH | Chưa chọn | CAN_XAC_MINH_API_EN |
| Nguyên dương < 20 triệu | Đủ | WEB | VI | DINH_TUYEN | Trưởng bộ phận | DINH_TUYEN_WEB_VI |
| Nguyên dương ≥ 20 triệu | Đủ | WEB | VI | DINH_TUYEN | Giám đốc | DINH_TUYEN_WEB_VI |

Đây là các dòng đại diện, không phải bảng đầy đủ. Khi liệt kê máy móc mọi nhãn tiền/chứng từ/kênh/ngôn ngữ có thể tạo 36 tổ hợp như trên. Một nhãn chứng từ tồn tại trong dữ liệu không có nghĩa đã được phép thực hiện bước xét chứng từ khi tiền chưa hợp lệ.

Nhìn các dòng, có ba phần bị trộn: điều kiện tiếp nhận, cấp và mã mẫu. Sửa ngưỡng không cần sửa cách chọn mẫu VI/EN; đổi mẫu không nên chạm các điều kiện phân cấp. Đó là cơ sở tách, không chỉ vì số dòng lớn.

## 6. Phân rã bảng lớn thành các quyết định có ý nghĩa

### 6.1. D1 — Kết luận điều kiện tiếp nhận

D1 trả lời: **với dữ liệu tiền và kết quả chứng từ hiện có, luồng có thể tiếp tục chọn cấp không, hay phải xử lý điều kiện trước?**

Đầu ra đề xuất:

```text
SAI_TIEN       — tiền không phải số nguyên dương hoặc chưa diễn giải được
BO_SUNG        — tiền hợp lệ, chứng từ xác nhận thiếu
CAN_XAC_MINH  — tiền hợp lệ, chứng từ chưa xác định/không đủ căn cứ
DU_DIEU_KIEN  — tiền hợp lệ, chứng từ đã xác nhận đủ
```

Đầu vào D1 gồm tiền đã được diễn giải/kiểm tra và kết quả chứng từ có nghĩa trên cùng phiên bản. D1 không trả cấp, không chọn thông điệp chi tiết và không quyết định chấp thuận.

Bảng logic rút gọn bằng lời:

| Tiền | Chứng từ | Kết quả D1 |
|---|---|---|
| Không hợp lệ/chưa xác định | Không xét/không dùng để đi tiếp | SAI_TIEN |
| Hợp lệ | Thiếu | BO_SUNG |
| Hợp lệ | Chưa xác định | CAN_XAC_MINH |
| Hợp lệ | Đủ | DU_DIEU_KIEN |

Bảng này có thể được kiểm chứng độc lập. Nó giữ thứ tự nghiệp vụ qua điều kiện gọi: kết quả chứng từ không được sử dụng để chọn cấp khi tiền chưa hợp lệ. Nếu hệ thống thu thập tệp trước, đó là hoạt động chuẩn bị; không làm D1 coi tiền sai là hợp lệ.

### 6.2. D2 — Cấp mục tiêu, tái sử dụng tri thức phân cấp

D2 chỉ được gọi khi D1 = `DU_DIEU_KIEN`. Nó trả cấp mục tiêu dựa trên số tiền nguyên dương:

```text
D2 — Cấp mục tiêu
Đầu vào: amount theo đồng; tiền đã hợp lệ; chứng từ đủ theo tiền đề D1.
Kết quả: TRUONG_BO_PHAN nếu amount < 20.000.000;
        GIAM_DOC nếu amount ≥ 20.000.000.
```

Để tái sử dụng, có thể đóng logic ngưỡng trong **BKM K1 — Phân cấp theo số tiền**:

```text
K1(amountTheoDong):
    nếu amountTheoDong < 20.000.000 → TRUONG_BO_PHAN
    nếu amountTheoDong ≥ 20.000.000 → GIAM_DOC
```

D2 gọi K1 với tham số amount của phiên bản phiếu. Đây là hàm phân cấp dùng chung nếu nhiều quyết định cần cùng ý nghĩa; nó không chứa kiểm tra chứng từ, mẫu thông báo hay quyền phân công cá nhân.

Một DRD minh họa bằng Mermaid:

```mermaid
flowchart BT
    IAmount([Số tiền]) --> D1[D1: Điều kiện tiếp nhận]
    IReceipt([Kết quả chứng từ]) --> D1
    D1 --> D2[D2: Cấp mục tiêu]
    IAmount --> D2
    K1[K1: BKM phân cấp theo tiền] -. tri thức được gọi .-> D2
    S[Quy tắc tiền/chứng từ/cấp] -. căn cứ .-> D1
    S -. căn cứ .-> K1
```

Hình chỉ là góc nhìn phân tích; phần lời gọi K1, điều kiện D1 và kiểu dữ liệu phải được đặc tả ở logic/triển khai. D2 không tự hạ cấp nếu không tìm được người nhận; đó là phần phân công/vận hành của quyết định khác.

### 6.3. D3 — Mẫu thông điệp, tách khỏi chính sách cấp

D3 trả mã mẫu dựa trên `mãKếtQuả` từ D1, kênh và ngôn ngữ. D3 không đọc số tiền để suy cấp, trừ khi một chính sách thông điệp thực tế được xác nhận có điều kiện theo ngưỡng; giả định bài nói kênh/ngôn ngữ độc lập với cấp.

```text
D3 — Mẫu thông điệp
Đầu vào: mãKếtQuả ∈ {SAI_TIEN, BO_SUNG, CAN_XAC_MINH, DINH_TUYEN}
         kênh ∈ {WEB, API}
         ngôn ngữ ∈ {VI, EN}
Đầu ra: mã mẫu phù hợp.
```

Ví dụ BKM K2 — “Ghép mã mẫu” có thể nhận ba tham số và tra bảng danh mục. Nếu nhiều kênh/ngôn ngữ cùng dùng logic này, K2 là tri thức dùng chung; thay nội dung mẫu của một kênh không sửa K1.

D3 được gọi sau khi D1 trả mã kết quả; với `DINH_TUYEN`, D2 cũng cung cấp cấp mục tiêu cho hành động/hiển thị nếu cần. Với `BO_SUNG`, D2 chưa được gọi và không có cấp mục tiêu; D3 vẫn có thể trả mẫu bổ sung. Việc gửi thông báo, quyền xem và cách xử lý lỗi kênh là phần tích hợp/vận hành, không phải chỉ bảng mẫu.

### 6.4. Phân rã giúp sửa đúng nơi

| Thay đổi | D1 | D2/K1 | D3/K2 |
|---|---|---|---|
| Quy tắc tiền 0/âm/phần lẻ | Rà kết luận tiền/đầu vào D1 | Không đổi | Có thể đổi mẫu SAI_TIEN nếu nội dung thông báo cần |
| Ngưỡng 20 triệu | Không đổi tiền/chứng từ | Đổi K1, ca ranh giới và nguồn | Không đổi nếu mã DINH_TUYEN giữ nghĩa |
| Tiêu chuẩn chứng từ | Đổi kết quả/nguồn D1 | Điều kiện gọi D2 thay đổi | Mẫu BO_SUNG/CAN_XAC_MINH có thể đổi nội dung |
| Mã/ngôn ngữ/kênh | Không đổi | Không đổi | Đổi K2/danh mục D3 |
| Quyền người nhận | Không phải D1/D2/K1 | Không tự giải quyết | Có thể thay thông báo/hướng dẫn, nhưng cần mô hình phân công riêng |

Một bảng lớn thường che những quan hệ tác động này. Sau phân rã, chủ thay đổi biết phần nào phải rà, nhưng phải kiểm tra rằng D1/D2/D3 ghép lại vẫn cho cùng kết quả trong miền gốc.

## 7. Đóng gói tri thức tái sử dụng đúng cách

### 7.1. BKM là hàm với tham số và miền

DMN mô tả BKM như phần logic có thể gọi lại; trong logic, BKM được biểu diễn bằng định nghĩa hàm có tham số và biểu thức/thành phần thân. [OMG — DMN 1.5, mục 5.3.2 và 10.2.1.7](https://www.omg.org/spec/DMN/1.5/PDF).

Một BKM tốt cần:

```text
Tên và mục đích:
Tham số: tên, kiểu, đơn vị, miền:
Kết quả: kiểu, tập giá trị, nghĩa:
Tiền đề gọi:
Logic thân và policy nếu là bảng:
Nguồn/quyền và phiên bản:
Hành vi khi thiếu/ngoài miền:
Các nơi gọi và ca dùng chung:
```

K1 chỉ nhận số tiền theo đồng đã nguyên dương. Không nạp cả phiếu có mọi trạng thái rồi để mỗi nơi gọi tự đoán điều kiện; điều đó làm K1 khó tái sử dụng và dễ được gọi sai miền.

K2 chỉ nhận các mã và danh mục đã chuẩn hóa theo giả định. Không đưa hành động gửi, quyền xem hoặc trạng thái hàng chờ vào một hàm ghép mã mẫu nếu những việc đó không phải đầu ra của quyết định.

### 7.2. Tái sử dụng cùng tri thức, không tái sử dụng kết quả của trường hợp

K1 có thể được D2 gọi nhiều lần với amount của các phiếu khác nhau. Kết quả D2 cho phiếu P-01 không được dùng cho P-02 chỉ vì cùng kênh hoặc cùng bộ phận. Mỗi lần gọi cần đầu vào/phiên bản và dấu vết phù hợp.

Có thể tách BKM chung nhưng vẫn cần bao quanh bằng Decision phù hợp với bối cảnh. Một BKM “phân cấp” dùng cho phiếu đủ điều kiện không tự áp dụng cho hoàn tiền hoặc nhà cung cấp nếu phạm vi khác. Tái sử dụng tên hàm không tự tái sử dụng chính sách.

### 7.3. Khi nào không nên tạo BKM

Giữ logic ngay trong Decision nếu:

- Logic chỉ dùng một lần và ngắn, không cần quản lý riêng.
- Tách ra làm người đọc khó thấy câu hỏi và đầu ra.
- Chưa thống nhất hợp đồng tham số/miền.
- BKM chỉ là một bản sao của cả bảng lớn với cùng các điều kiện chưa rõ.

Tạo BKM chỉ để giảm số dòng trong một bảng không đủ lý do. Cần có lợi ích về tái sử dụng, sở hữu, thay đổi hoặc kiểm chứng. Một BKM có thể có nhiều BKM phụ thuộc, nhưng đồ thị tri thức phải có nghĩa và không tạo vòng khó giải thích; cần kiểm tra tham số và hợp đồng tại từng lời gọi.

### 7.4. Ghép nhiều BKM cần quyết định kết hợp

Nếu D3 cần K2 ghép mã mẫu và một logic khác xác định nội dung hỗ trợ, phải nêu D3 kết hợp kết quả thế nào. Không chỉ nối nhiều BKM rồi để công cụ đoán lấy kết quả cuối. Khi nhiều logic cùng trả thuộc tính, cần cấu trúc đầu ra hoặc Decision trung gian có ý nghĩa.

Ví dụ:

```text
D1 trả mã kết quả
K2 ghép mã mẫu từ mã + kênh + ngôn ngữ
K3 tra mô tả hành động cần thiết từ mã kết quả
D3 kết hợp {mãMẫu, hànhĐộng} theo hợp đồng thông điệp.
```

Nếu D3 chỉ cần mã mẫu, không kéo K3 vào để làm sơ đồ đầy đủ. Nếu K3 ảnh hưởng quyền hoặc hành động, phải xem phạm vi và nguồn riêng, không ẩn trong BKM ghép mẫu.

## 8. Kiểm chứng phân rã có giữ nghĩa không?

### 8.1. Đối chiếu theo miền thay vì so một vài dòng

Phân rã chỉ có ích nếu với cùng đầu vào hợp lệ và cùng phiên bản, kết quả cuối (mã kết quả, cấp và thông tin cần) tương đương bảng gốc trong phạm vi đã tuyên bố. Có thể kiểm tra bằng:

1. Chia miền đầu vào thành các vùng biên/đại diện: tiền sai, dưới ngưỡng, đúng ngưỡng, trên ngưỡng; chứng từ thiếu/chưa rõ/đủ; các kênh/ngôn ngữ.
2. Chạy bảng gốc và chuỗi D1 → D2/D3 trên cùng dữ liệu/phiên bản ở môi trường được phép.
3. So sánh từng thành phần đầu ra, không chỉ một mã cuối. Nếu bảng cũ trả cấp và mẫu cùng một ô, tách ra phải so cả hai.
4. Tìm trường hợp chỉ một mô hình tạo kết quả, một mô hình báo chưa xác định hoặc một policy cho lỗi khác nhau.
5. Kiểm tra những đường gọi ngoài tiền đề, phiên bản thay đổi và dữ liệu thiếu.

Một tập nhỏ không chứng minh mọi miền; phải ghi giới hạn và cách chọn ca. Nếu bảng gốc có dòng vô nghĩa hoặc chính sách chưa chốt, trước tiên ghi sự khác biệt/vi phạm; không lấy nó làm chuẩn đúng chỉ vì đã chạy lâu.

### 8.2. Ma trận ca phiếu sau phân rã

| Ca | D1 | D2/K1 | D3/K2 | Điều bắt buộc cần thấy |
|---|---|---|---|---|
| P-01: tiền 0 | SAI_TIEN | Không gọi | Mẫu SAI_TIEN theo kênh/ngôn ngữ nếu đã có hợp đồng | Không xét chứng từ/chọn cấp |
| P-02: tiền 1.000,5 | SAI_TIEN | Không gọi | Mẫu SAI_TIEN | Không làm tròn |
| P-03: 12 triệu, thiếu | BO_SUNG | Không gọi | Mẫu BO_SUNG | Trả bổ sung trước cấp |
| P-04: 10 triệu, chứng từ chưa rõ | CAN_XAC_MINH | Không gọi | Mẫu CAN_XAC_MINH | Chưa chọn cấp, có chủ xác minh |
| P-05: 19.999.999, đủ | DU_DIEU_KIEN | K1 → trưởng bộ phận | Mẫu DINH_TUYEN | Một cấp đúng dưới ngưỡng |
| P-06: 20.000.000, đủ | DU_DIEU_KIEN | K1 → giám đốc | Mẫu DINH_TUYEN | Đúng ngưỡng thuộc giám đốc |
| P-07: 25 triệu, thiếu | BO_SUNG | Không gọi | Mẫu BO_SUNG | Không chọn giám đốc chỉ vì tiền lớn |

Ở P-01/P-02, D3 vẫn có thể tạo mã thông báo nếu hợp đồng thông báo cho lỗi tiền đã được xác nhận, nhưng D2 không được gọi và không có cấp. Ở P-03/P-07, mẫu bổ sung không đồng nghĩa được chọn cấp. Nếu D3 cần cấp để tạo một thông báo, phải xử lý rằng cấp chưa có; không điền giám đốc/trưởng bộ phận mặc định.

### 8.3. So sánh kết quả trung gian và tác động ngoài bảng

Không chỉ so “cấp cuối cùng giống nhau”. Cần so:

- D1 có trả đúng trạng thái và lý do không?
- D2 có được gọi đúng tiền đề không; K1 nhận đúng đơn vị/phiên bản không?
- D3 có chọn cùng mẫu cho cùng mã/kênh/ngôn ngữ không?
- Không gọi K1 ở trường hợp tiền sai, thiếu/chưa rõ chứng từ?
- Tác động phân công, hàng chờ, thông báo và dấu vết có giống nghĩa không?
- Không có hành động ngoài hợp đồng ở nhánh chưa chọn cấp?

Một bảng gốc có thể đã gửi thông báo dù chọn cấp sai. Phân rã đúng logic nhưng tái sử dụng cùng hành động sai không làm hệ thống đạt. Ngược lại, thay đổi cách thông báo không nên bị diễn giải là thay đổi cấp nếu hợp đồng nói các chiều độc lập.

### 8.4. Policy của từng phần phải được chọn có chủ ý

D1 có thể dùng U nếu các trạng thái đầu vào được thiết kế loại trừ nhau. Nếu một đầu vào có thể đồng thời “thiếu” và “chưa rõ” do dữ liệu lẫn lộn, cần sửa miền/ưu tiên hoặc ghi xung đột; không dùng F để chọn dòng đầu mà che chất lượng trạng thái.

K1 có thể dùng U trong hai vùng `< 20 triệu` và `≥ 20 triệu`, trong miền tiền nguyên dương. D3/K2 có thể cần U nếu mỗi mã+kênh+ngôn ngữ chỉ có một mẫu. Nếu nhiều mẫu được phép đồng thời với cùng kết quả, A có thể phù hợp; nếu ưu tiên mẫu theo chính sách, P/F cần nguồn và ca rõ.

Tái sử dụng BKM không mang theo một policy duy nhất cho mọi Decision. Mỗi bảng/logic có miền và ý định riêng. Gọi K1 trong một bảng có policy F không biến K1 thành F; policy thuộc nơi diễn giải tập luật của bảng đó.

## 9. Quản lý thay đổi sau phân rã

### 9.1. Sửa một phần không được làm lệch phần khác

| Yêu cầu thay đổi | Nơi xem xét đầu tiên | Nơi phải rà tiếp |
|---|---|---|
| Sửa điều kiện tiền nguyên dương | D1 và nguồn dữ liệu/chuẩn hóa | Các đường gọi D1, ca không hợp lệ, mẫu lỗi tiền |
| Sửa tiêu chuẩn chứng từ | D1, nguồn xác minh và tiền đề D2 | Luồng trả bổ sung/cần xác minh, mẫu, phân công |
| Đổi ngưỡng 20 triệu (nếu có nguồn mới) | K1, hiệu lực và ca biên | Mọi nơi gọi K1, cấp thực tế/lịch sử, phép đo sai cấp |
| Thêm ngôn ngữ/kênh | D3/K2 và danh mục mẫu | Hợp đồng, quyền nội dung, ca ngoài danh mục |
| Thay mẫu thông điệp | K2/danh mục | Không tự sửa D1/K1; rà ca và bản dịch |
| Đổi policy của bảng | Bảng/Decision tương ứng | Ca chồng lấn, thứ tự/ưu tiên, công cụ hỗ trợ |
| Đổi hành động sau kết quả | Quy trình/tích hợp | Không tự đổi logic D1/D2/D3; rà gửi lại/hàng chờ |

Cùng một BKM có thể dùng ở nhiều nơi, nên thay đổi K1 cần danh sách các nơi gọi và phạm vi phiên bản. Đổi D3/K2 không được làm cấp sai nếu các đầu ra độc lập theo giả định; nếu không độc lập trong chính sách thật, giả định phải được sửa và phân rã lại.

### 9.2. Phiên bản và công việc đang dở

Khi K1 thay đổi trong tương lai, cần biết phiếu mới, phiếu đang bổ sung, phiếu đã chọn cấp và phiếu đã có kết quả dùng phiên bản nào. Không tự dùng K1 mới để sửa mọi lịch sử; không coi việc chạy lại D3 là một yêu cầu mới nếu cùng phiếu và cùng ý định.

Giữ mã phiên bản/bộ quy tắc và đầu vào tại lần gọi. Nếu một phiếu sửa tiền từ 19 triệu lên 21 triệu, cần tái kiểm tra tiền/chứng từ và xác định chính sách chuyển tiếp, không chỉ gọi K1 mới với số tiền mới. Nếu mất phản hồi sau hành động phân công, tra cứu tác động trước khi gửi lại; BKM không giải quyết tác động trùng.

### 9.3. Dấu vết cho một chuỗi Decision

Hồ sơ đề xuất:

```text
Mã phiếu/lượt và phiên bản dữ liệu:
Kết quả D1, D2, D3 và mốc từng lần đánh giá:
K1/K2 hoặc BKM tương ứng, phiên bản và tham số:
Policy/hit policy của các bảng:
Nguồn/quy tắc hiệu lực:
Các dòng/nhánh phù hợp và lý do:
Cấp mục tiêu, cấp thực tế lần đầu và các lần sửa:
Mẫu/thông báo đã chọn và hành động thực tế:
Trạng thái lỗi/chưa xác định, người nhận ngoại lệ:
```

Không cần ghi mọi nội dung chứng từ vào mọi log; cần đủ để mục đích đối chiếu, quyền truy cập và lưu giữ được xác nhận. Chỉ giữ kết quả cuối không giải thích vì sao một phiếu thiếu chứng từ đã đi tới mẫu định tuyến hoặc vì sao K1 được gọi ngoài tiền đề.

## 10. Đo hiệu quả mà không quy toàn bộ cho phân rã

### 10.1. Bảng nhỏ hơn không tự giảm chờ

Độ phức tạp logic có thể giảm nhưng người duyệt vẫn chờ vì phân công, nguồn lực hoặc xác minh. Thời gian đánh giá D1/K1/K2 không phải thời gian chờ duyệt.

Định nghĩa **đề xuất**:

```text
Chờ của lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt
```

Q1 vào 09:00, bắt đầu 09:30 có chờ 30 phút. Q2 vào 09:10, chưa bắt đầu lúc 12:00 có tuổi chờ 170 phút; chưa có chờ đã kết thúc, không ghi 0. Các mốc cần ý nghĩa, mã lượt, múi giờ và nguồn được xác nhận.

### 10.2. Sai cấp lần đầu và phân rã

Định nghĩa **đề xuất**:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Nếu bốn phiếu đủ điều kiện có một phiếu 20 triệu bị chọn trưởng bộ phận, tỷ lệ là 25% trên tập đó. Sửa sau không xóa sai đầu. Một phiếu thiếu chứng từ bị chọn cấp là vi phạm điều kiện đầu vào báo riêng, không đưa vào mẫu số đủ điều kiện.

Phân rã có thể làm lỗi dễ định vị hơn: D1 báo BO_SUNG nhưng D2 vẫn bị gọi; K1 trả giám đốc đúng nhưng tích hợp đưa vào trưởng bộ phận; D3/K2 dùng nhầm phiên bản. Tuy nhiên, không có dấu vết từng kết quả/mã phiên bản thì không chứng minh được lỗi nằm ở đâu.

Chưa có đường cơ sở hoặc dữ liệu đủ để khẳng định số dòng ít hơn làm giảm tỷ lệ sai cấp/chờ bao nhiêu. Cần cùng phạm vi, định nghĩa, dữ liệu công việc mở và thay đổi đồng thời khi so sánh.

## 11. Bài tập thực hành

Hãy làm bài trước khi đọc phần tự đối chiếu. Những chiều kênh/ngôn ngữ và bảng mẫu trong bài là giả định phục vụ phân rã, không thêm vào quy tắc duyệt.

### Bài 1 — Nhận diện ranh giới phân rã

Một bảng lớn có cột tiền, trạng thái chứng từ, cấp, kênh, ngôn ngữ, mẫu thông báo, người nhận và ghi chú lý do.

Yêu cầu:

- Chỉ ra ít nhất ba câu hỏi quyết định đang bị trộn.
- Đề xuất tên/kết quả cho D1, D2 và một quyết định thông điệp.
- Nêu một chiều không nên đưa vào BKM phân cấp nếu không ảnh hưởng cấp trong giả định bài.
- Nêu một thông tin phải giữ nếu kết quả D1 chưa đủ để người vận hành hành động.

### Bài 2 — Thiết kế BKM tái sử dụng

Hai quyết định D-A và D-B đều cần chọn cấp theo số tiền, nhưng D-A nhận số tiền theo đồng; D-B nhận một cấu trúc phiếu có trường `amount` và cờ phiên bản. Cả hai đều chỉ gọi sau khi tiền hợp lệ và chứng từ đủ.

Yêu cầu:

1. Viết chữ ký BKM K1 đề xuất và ánh xạ tham số cho D-A/D-B.
2. Nêu tiền đề, đầu ra và ngoài miền.
3. Khi nào nên giữ bảng trực tiếp ở Decision thay vì tạo K1?
4. Nếu D-B truyền `amount` từ phiên bản cũ, vấn đề thuộc BKM hay lời gọi/dữ liệu? Giải thích cách phân tích.

### Bài 3 — So sánh bảng gốc và phân rã

Dữ kiện phiếu:

- P1: 0 đồng, chưa xét chứng từ.
- P2: 1.000,5 đồng, chưa xét chứng từ.
- P3: 12 triệu, thiếu chứng từ.
- P4: 19.999.999 đồng, đủ.
- P5: 20.000.000 đồng, đủ.
- P6: 25 triệu, chưa rõ chứng từ.

Yêu cầu:

- Cho kết quả D1/D2/D3/K1 cần có ở từng ca.
- Nêu hai ca nếu phân rã sai có thể gọi K1 ngoài tiền đề.
- Nêu cách kiểm tra tương đương với bảng tổng hợp có kênh WEB/API và VI/EN giả định.
- Nếu bảng gốc dùng F để ép một dòng “còn lại” cho P6, vì sao phân rã nên giữ trạng thái chưa xác định thay vì chọn cấp?

### Bài 4 — Tái sử dụng nhưng không che policy

K1 phân cấp đúng hai vùng `< 20 triệu` và `≥ 20 triệu`, policy U trong miền đủ điều kiện. Một nhóm dùng K1 trong D2 rồi bao quanh bằng bảng F có dòng đầu “mọi phiếu → giám đốc” và dòng sau “D1 = DU_DIEU_KIEN → dùng K1”.

Yêu cầu:

- Với phiếu 10 triệu đủ chứng từ, D2/K1 trả gì và bảng F bao quanh trả gì?
- Có thể nói toàn hệ thống đã dùng K1 đúng không? Vì sao?
- Viết cách sửa để không che K1 và không cho phiếu thiếu chứng từ dùng nó.
- Nêu dấu vết cần giữ để biết lỗi nằm ở bảng bao quanh, lời gọi hay K1.

### Bài 5 — Đánh giá kết quả và đo lường

Sau phân rã, nhóm báo: “Bảng từ 36 dòng còn 3 quyết định, nên sai cấp giảm 50% và chờ giảm 30%.” Một tập bốn phiếu đủ điều kiện có một phiếu đúng 20 triệu chọn sai rồi sửa; thêm một phiếu thiếu chứng từ vẫn bị chọn cấp. Q1 vào 08:00, bắt đầu 08:30; Q2 vào 08:10, chưa bắt đầu lúc 11:00.

Yêu cầu:

- Tính sai cấp lần đầu và nêu vi phạm khác.
- Tính chờ Q1 và tuổi chờ Q2.
- Chỉ ra vì sao số dòng ít hơn không đủ chứng minh hai mức giảm.
- Nêu dữ liệu/đường cơ sở/ca tích hợp cần trước khi kết luận phân rã tạo giá trị.

## 12. Gợi ý tự đối chiếu

### Bài 1

Có thể tách D1 điều kiện tiếp nhận (tiền/chứng từ), D2 cấp mục tiêu (ngưỡng), D3 mẫu thông điệp (mã kết quả/kênh/ngôn ngữ). Người nhận và ghi chú có thể là đầu ra/hành động của các phần khác; không tự nhét vào K1 cấp.

K1 phân cấp chỉ cần amount hợp lệ, tiền đề chứng từ đủ và phiên bản phù hợp. Kênh/ngôn ngữ không nên đưa vào nếu giả định không ảnh hưởng cấp. Nếu D1 trả BO_SUNG/CAN_XAC_MINH, cần giữ trạng thái, lý do, mã phiên bản và chủ/điểm tiếp nhận để người vận hành biết vì sao chưa chọn cấp.

### Bài 2

Chữ ký mẫu: `K1(amountTheoDong: số nguyên dương theo đồng) → {TRUONG_BO_PHAN, GIAM_DOC}` với tiền đề caller đã kiểm tra tiền/chứng từ cùng phiên bản. D-A truyền số tiền đã hợp lệ; D-B truyền `phiếu.amount` của phiên bản đang xét, không phiên bản cũ. Ngoài miền/thiếu giá trị không trả một cấp mặc định hợp lệ; xử lý theo hợp đồng nơi gọi.

Giữ bảng trực tiếp nếu chỉ dùng một lần, logic ngắn và việc tách không giúp thay đổi/tái sử dụng/kiểm chứng. Nếu D-B truyền phiên bản cũ, lỗi có thể nằm ở dữ liệu/ánh xạ/lời gọi; K1 vẫn làm đúng với tham số được truyền. Cần lần dấu phiên bản, điều kiện gọi và dữ liệu tại mỗi nơi, không vội quy lỗi cho BKM.

### Bài 3

P1/P2: D1 SAI_TIEN, không gọi K1. P3: D1 BO_SUNG, chưa D2/K1. P4: D1 DU_DIEU_KIEN, K1/D2 trả trưởng bộ phận. P5: D1 DU_DIEU_KIEN, K1/D2 trả giám đốc. P6: D1 CAN_XAC_MINH, chưa D2/K1.

P1/P2/P3/P6 là những ca phân rã sai có thể gọi K1 ngoài tiền đề nếu chỉ nhìn số tiền hoặc dòng “còn lại”. Kiểm tra tương đương bằng cách tạo ma trận các nhóm tiền/trạng thái/kênh/ngôn ngữ và so mã kết quả, cấp, mẫu; kiểm tra policy, phiên bản và hành động không tạo thêm tác động.

F với dòng “còn lại” không biến chứng từ chưa rõ thành đủ. Giữ CAN_XAC_MINH để biểu diễn chưa có căn cứ, có chủ xử lý và không chọn cấp ngoài quy tắc.

### Bài 4

K1 đúng với 10 triệu trả trưởng bộ phận. Nhưng bảng F có dòng đầu “mọi phiếu → giám đốc” phù hợp trước, nên đầu ra cuối có thể là giám đốc; K1 đúng nhưng bị che. Không thể nói toàn hệ thống dùng K1 đúng vì đầu ra thực tế của bảng bao quanh không sử dụng K1 đúng ý định.

Cách sửa: bỏ dòng rộng hoặc đặt/định nghĩa điều kiện chỉ cho trường hợp phù hợp theo nguồn; gọi D2/K1 sau D1 = DU_DIEU_KIEN và để kết quả D2 trực tiếp làm cấp. Không cho phiếu thiếu/chưa rõ chứng từ đi vào bảng cấp.

Dấu vết cần mã/phiên bản D1, điều kiện và kết quả, lời gọi K1/tham số, đầu ra K1, policy/bảng bao quanh, dòng phù hợp, cấp mục tiêu, cấp thực tế và các lần sửa. Nhờ đó phân biệt lỗi K1, lời gọi và policy F.

### Bài 5

Sai cấp lần đầu là `1/4 × 100% = 25%`; phiếu thiếu chứng từ bị chọn cấp là vi phạm đầu vào báo riêng, không nằm trong mẫu số đủ điều kiện. Q1 chờ 30 phút; Q2 còn mở, tuổi chờ 170 phút, không ghi 0.

Số dòng ít hơn chỉ mô tả cấu trúc/độ lặp, không đo sai cấp hoặc thời gian chờ. Có thể thay đổi nguồn lực, quy trình, dữ liệu hoặc hành động đồng thời; một bảng nhỏ vẫn có thể bị gọi sai.

Cần đường cơ sở cùng định nghĩa/chọn mẫu, ca ranh giới và thiếu/chưa rõ, bằng chứng phiên bản/lời gọi/hành động, dữ liệu cấp lần đầu và các mốc chờ, công việc còn mở, tải/nguồn lực và theo dõi trước/sau. Chỉ khi có phạm vi và bằng chứng tương thích mới bàn về mức cải thiện, không suy từ số dòng.

## 13. Những lỗi phân rã thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chia theo số dòng | Nhiều bảng hơn nhưng không hiểu hơn | Chia theo câu hỏi, đầu ra và độc lập thay đổi |
| Đóng gói cả phiếu vào BKM cấp | Hàm nhận quá nhiều dữ liệu, miền mơ hồ | Tham số tối thiểu, hợp đồng và tiền đề rõ |
| Dùng kết quả trung gian thiếu lý do | Không biết trả bổ sung hay làm rõ | Giữ trạng thái/lý do cần cho hành động |
| Bỏ đầu vào vì đã có kết luận tóm tắt | Quyết định sau không còn trường cần thiết | Kiểm tra biểu thức và cấu trúc đầu ra |
| Dùng F che dòng còn lại | Lỗi dữ liệu/trạng thái bị chọn cấp mặc định | Xử lý ngoài miền/chưa xác định rõ |
| Tách BKM nhưng chép logic cũ | Hai nơi lệch ngưỡng/phiên bản | Một nguồn logic dùng chung, danh sách nơi gọi và ca |
| Nối BKM không có lời gọi | Sơ đồ đẹp nhưng logic không dùng hàm | Khớp Knowledge Requirement với invocation/parameters |
| Cho rằng phân rã giữ thứ tự | Phiếu thiếu chứng từ vẫn gọi cấp | Liên kết với quy trình và điều kiện gọi |
| Đo giá trị bằng số dòng | Báo giảm chờ/sai cấp không có cơ sở | Định nghĩa chỉ số, đường cơ sở và bằng chứng hành động |

Phân rã tốt tạo ra những kết luận có tên, phụ thuộc và hợp đồng rõ, đồng thời bảo toàn nghĩa của bảng gốc trong miền được xác nhận. Tái sử dụng tri thức giúp một logic được quản lý và kiểm chứng chung; nó không cho phép bỏ điều kiện tiền → chứng từ → cấp, đổi phiên bản ngầm hoặc biến một đầu ra cấp thành quyền duyệt.