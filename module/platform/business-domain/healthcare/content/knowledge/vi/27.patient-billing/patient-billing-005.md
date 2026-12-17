# Tách giá gốc, giảm trừ, thuế áp dụng và số phải thanh toán

> **Trọng tâm bài học:** Tách từng dòng giá gốc, giảm trừ và thành phần giả lập để giải thích nghĩa vụ cuối cùng cùng phần từng bên chịu. **Nguyên tắc cốt lõi:** Thay đổi nghĩa vụ và biến động tiền là hai lớp độc lập; phải kiểm chứng số dư theo từng bên, phiên bản và giao dịch nguồn trước khi kết luận còn phải thu hay có khoản giữ thừa.

## Mục tiêu học tập

1. Lập bảng tính phí theo dòng, phân biệt giá trước giảm, giảm trừ, giá sau giảm và thành phần thuế giả lập.
2. Tách nghĩa vụ thanh toán thành phần người bệnh, bảo hiểm và bên khác mà không trừ quyền lợi hai lần.
3. Tính số còn phải thu và số đang giữ thừa theo từng bên chi trả.
4. Mô tả hủy dịch vụ đã thu tiền bằng điều chỉnh nghĩa vụ và giao dịch hoàn riêng biệt.
5. Đề xuất dữ liệu, trạng thái và điều kiện kiểm chứng để các bộ phận tiếp nhận, viện phí, bảo hiểm và đối soát dùng cùng một số liệu.

> **Phạm vi:** Bài học thuộc nghiệp vụ viện phí của `BUSINESS_DOMAIN_HEALTHCARE`, tập trung vào cách phân tích bảng tính phí, trách nhiệm chi trả và đối soát tiền trong cơ sở y tế. Mọi mã, chính sách và số tiền dưới đây đều giả lập. Thành phần mang nhãn “thuế” chỉ là đầu vào của một chính sách kiểm thử, không mô tả thuế suất, đối tượng chịu thuế, nghĩa vụ kê khai hay quy định thực tế. Bài không hướng dẫn chẩn đoán, điều trị hoặc thực hiện thanh toán thật.

## 1. Bối cảnh và phạm vi bài toán viện phí

Câu hỏi “người bệnh còn phải trả bao nhiêu?” không thể trả lời chỉ bằng một con số tổng viện phí. Trước hết cần biết:

- Dịch vụ nào thực sự được tính phí, với số lượng và phiên bản giá nào?
- Khoản nào làm giảm giá dịch vụ, khoản nào chỉ chuyển trách nhiệm từ người bệnh sang bên chi trả khác?
- Thành phần thuế giả lập đã được xác định chưa, được cộng riêng hay đã nằm trong giá đầu vào?
- Tổng nghĩa vụ sau điều chỉnh là bao nhiêu và từng bên chịu bao nhiêu?
- Đã nhận tiền thành công bao nhiêu, đã hoàn tiền thành công bao nhiêu, còn công nợ hay khoản phải hoàn nào?

Ví dụ, “được bảo hiểm chịu 300.000” không đồng nghĩa với “giảm giá 300.000”, và “đã thu 500.000” không đồng nghĩa với “giá dịch vụ là 500.000”. Nếu gộp những khái niệm này vào cùng một cột giảm trừ, cơ sở không thể giải thích được số dư của người bệnh, bên bảo hiểm và quỹ thu.

## 2. Xác định đúng đối tượng được tính phí

Một hồ sơ người bệnh có thể liên quan đến nhiều lịch hẹn và nhiều lượt khám. Bảng tính phí phải giữ đúng liên kết, thay vì tìm mọi dịch vụ theo tên người bệnh rồi cộng chung.

| Đối tượng | Ý nghĩa trong bài toán tính phí | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể nhận dịch vụ và liên kết dữ liệu vận hành | Một hồ sơ không chỉ có một khoản phải thanh toán suốt đời |
| Lịch hẹn | Giữ chỗ theo thời gian, cơ sở và nguồn lực | Có lịch hẹn không tự động phát sinh khoản thu dịch vụ |
| Lượt khám/lượt phục vụ | Ngữ cảnh vận hành thực tế để tập hợp dịch vụ | Hai lượt cùng ngày không mặc nhiên là một lượt |
| Chỉ định/yêu cầu dịch vụ | Ghi nhận dịch vụ được yêu cầu và trạng thái thực hiện | Có chỉ định không đồng nghĩa đã đủ điều kiện tính phí |
| Kết quả | Đầu ra có phiên bản của một dịch vụ phù hợp | Sửa kết quả không tự động có nghĩa tăng hoặc giảm phí |
| Dòng tính phí | Đơn vị tính nghĩa vụ tiền, liên kết với nguồn phát sinh | Không thay thế hồ sơ người bệnh, chỉ định hoặc kết quả |
| Bút toán thanh toán | Biến động tiền được ghi nhận thành công | Không dùng để sửa lại giá gốc của dịch vụ |

Chính sách nội bộ phải xác định rõ sự kiện nào tạo dòng tính phí: xác nhận thực hiện, xác nhận bàn giao hay một mốc nghiệp vụ khác. Bài này không áp đặt một mốc cho mọi dịch vụ. Chưa có quyết định chính sách thì dữ liệu còn ở trạng thái chờ xác định, không được tự ghi thành khoản phải thu cuối cùng.

### 2.1. Trùng lịch, trùng hồ sơ và điều chỉnh kết quả

- **Đặt trùng lịch:** hai lịch hẹn trùng nhau không đủ để kết luận đã phục vụ hai lần. Đối chiếu lượt và nguồn phát sinh trước khi tạo thêm dòng phí.
- **Hồ sơ trùng:** nếu hai mã hồ sơ được xác định là cùng người, việc gộp phải được người có thẩm quyền phê duyệt và lưu vết. Gộp định danh không xóa phí, không tự động hợp nhất công nợ và không chuyển tiền giữa hai lượt.
- **Điều chỉnh kết quả:** lưu phiên bản trước, phiên bản thay thế và lý do. Nếu phát sinh điều chỉnh phí thì phải có quyết định riêng liên kết với phiên bản liên quan; không tính tiền lại chỉ vì nhận thêm một thông điệp kết quả.

Các kiểm soát này giúp tránh lỗi đầu vào mà một công thức cộng tiền đúng vẫn không phát hiện được.

## 3. Bộ khái niệm tiền cần tách riêng

Trong bài, “giá gốc” là **thành tiền trước giảm trừ của dòng dịch vụ**, không phải chi phí vốn của cơ sở, cũng không phải giá cuối cùng sau các khoản bổ sung.

| Ký hiệu | Khái niệm | Cách hiểu |
|---|---|---|
| `q_i` | Số lượng được tính phí | Có đơn vị tính và quy tắc quy đổi cụ thể |
| `p_i` | Đơn giá trước giảm trừ | Lấy từ phiên bản danh mục giá đã được chọn |
| `G_i` | Thành tiền trước giảm trừ | Kết quả tính từ số lượng và đơn giá |
| `D_i` | Giảm trừ được duyệt | Làm giảm nghĩa vụ giá của dòng, có lý do và căn cứ |
| `N_i` | Giá trị sau giảm trừ | `G_i - D_i` |
| `T_i` | Thành phần thuế giả lập | Do chính sách kiểm thử trả về, không suy từ quy định thật |
| `A_i` | Nghĩa vụ cuối của dòng | Trong chế độ cộng riêng: `N_i + T_i` |
| `L_{i,b}` | Phần bên `b` chịu | Phân bổ nghĩa vụ dòng cho người bệnh, bảo hiểm hoặc bên khác |
| `R_b` | Tiền nhận ròng của bên `b` | Tiền đã nhận thành công trừ tiền đã hoàn thành công |

Phải ghi rõ “giá gốc” trên giao diện có đang mang nghĩa này hay không. Nếu một hệ thống dùng cùng nhãn cho đơn giá danh mục và hệ thống khác dùng cho thành tiền trước giảm, việc tích hợp phải ánh xạ theo định nghĩa, không chỉ theo tên cột.

### 3.1. Bốn nhóm không được nhập chung

1. **Giảm giá/giảm trừ:** làm giảm giá trị phải trả cho dịch vụ theo quyết định được duyệt.
2. **Quyền lợi bên bảo hiểm hoặc tổ chức chịu:** chuyển một phần nghĩa vụ sang bên khác. Tổng nghĩa vụ dịch vụ không vì vậy mà giảm lần nữa.
3. **Tiền đã thu, tạm ứng đã phân bổ:** làm giảm số còn phải thu của bên tương ứng, không làm giảm giá dịch vụ.
4. **Hoàn tiền:** làm giảm số tiền cơ sở đang giữ; không tự nó hủy nghĩa vụ tính phí.

Một khoản tiền nộp trước nhưng chưa được phân bổ phải ở vùng số dư riêng. Không vừa trừ khoản đó ở cấp tổng người bệnh, vừa ghi nhận như tiền thu của từng lượt.

## 4. Chuỗi tính tiền có thể giải thích được

Bài sử dụng **chế độ giá chưa chứa thành phần thuế giả lập, thành phần này cộng riêng**. Với mỗi dòng đủ điều kiện tính phí:

```text
G_i = ROUND_MONEY(q_i × p_i)
D_i = tổng giảm trừ được duyệt, sau phân bổ và làm tròn
N_i = G_i - D_i
T_i = MOCK_POLICY(ngữ cảnh dòng, phiên bản chính sách)
A_i = N_i + T_i

A = tổng A_i của các dòng có hiệu lực, kể cả điều chỉnh có dấu
L_b = tổng phần nghĩa vụ của bên b
Tổng L_b = A
```

`MOCK_POLICY` là dữ liệu tình huống học tập. Bài không cung cấp thuế suất thật, không kết luận dịch vụ nào có hay không có thuế và không thay thế việc xác định chính sách thực tế bởi người có thẩm quyền.

### 4.1. Giá đã bao gồm một thành phần khác

Đầu vào phải có thuộc tính cho biết cấu trúc giá. Nếu giá đã chứa thành phần `T`, không được lại cộng `T` một lần nữa. Muốn tách riêng phải có quy tắc tách do chính sách được phê duyệt cung cấp. Không được tự lấy một tỷ lệ phỏng đoán để suy ngược.

Các dòng không biết cấu trúc giá phải được đánh dấu chờ xác minh. Không gán ngầm về chế độ cộng riêng để hệ thống “chạy được”.

### 4.2. Không đánh đồng số không với chưa xác định

Tối thiểu phân biệt:

- `RESOLVED_AMOUNT`: chính sách giả lập đã trả về số tiền xác định, kể cả số không.
- `NOT_EVALUATED`: chưa chạy được chính sách hoặc thiếu dữ kiện.
- `REVIEW_REQUIRED`: có xung đột cấu trúc giá hoặc phiên bản chính sách.

`T_i = 0` khi đã giải quyết không có nghĩa tương đương với `T_i = null` do chưa đánh giá. Một bảng tạm tính có thể hiển thị phần đã biết, nhưng không nên mang nhãn chốt cuối hoặc được dùng làm căn cứ hoàn tiền tự động khi thành phần bắt buộc còn chưa xác định.

### 4.3. Thứ tự giảm trừ phải có quy tắc

Nếu có nhiều giảm trừ, yêu cầu nghiệp vụ phải chỉ ra:

- Khoản nào được kết hợp, khoản nào loại trừ nhau?
- Giảm ở cấp dòng hay cấp cả lượt?
- Có giới hạn tổng giảm không?
- Khoản được duyệt sau tính trên giá ban đầu hay phần còn lại?
- Khi hủy một dòng, giảm trừ cấp lượt có được phân bổ lại không?

Không chỉ lưu “đã giảm 80.000”. Cần lưu các khoản thành phần, phê duyệt, thứ tự áp dụng và giá trị đã phân bổ. Với một dòng mới thông thường, ví dụ trong bài yêu cầu `0 ≤ D_i ≤ G_i`. Dòng điều chỉnh âm phải theo loại nghiệp vụ riêng, không lách ràng buộc này bằng cách nhập số lượng âm vào màn hình lập phí mới.

## 5. Chính sách giả lập dùng trong ca xuyên suốt

### 5.1. Dữ kiện vận hành

- Hồ sơ giả lập: `PAT-F01`.
- Lịch hẹn: `APT-F01`; lượt phục vụ: `ENC-F01`.
- Ba yêu cầu dịch vụ độc lập: `ORD-A`, `ORD-B`, `ORD-C`.
- Bảng tính phí: `BILL-F01`, danh mục giá: `PRICE-DEMO-v1`.
- Chính sách giảm trừ: `DEDUCT-DEMO-v1`.
- Chính sách thành phần thuế giả lập: `MOCK-T-v1`.
- Quy tắc chia trách nhiệm: `PAYER-DEMO-v1`.
- Đơn vị tiền trong ví dụ: **đồng giả lập**, chỉ dùng số nguyên. Dấu chấm phân tách hàng nghìn.

Tên dịch vụ dưới đây chỉ là nhãn vận hành trong bài, không hàm ý chỉ định hoặc quy trình chuyên môn. Để tập trung vào viện phí, giả định ba yêu cầu đều đã được xác nhận đủ điều kiện tính phí theo chính sách nội bộ giả lập.

### 5.2. Bảng tính theo dòng

`MOCK-T-v1` cấp trực tiếp số tiền `7.000`, `0` và `3.000` cho ba dòng. Đây là các hằng số kiểm thử tùy ý, không phải kết quả áp một thuế suất. Không dùng chúng để suy ra cách tính cho dịch vụ thực tế hoặc dòng khác.

| Dòng | Dịch vụ giả lập | SL | Đơn giá | Giá gốc `G` | Giảm `D` | Sau giảm `N` | Thuế giả lập `T` | Nghĩa vụ `A` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | Phục vụ tại điểm tiếp nhận | 1 | 500.000 | 500.000 | 50.000 | 450.000 | 7.000 | 457.000 |
| B | Xử lý bộ hồ sơ vận hành | 2 bộ | 150.000 | 300.000 | 30.000 | 270.000 | 0 | 270.000 |
| C | Cung cấp bản sao tài liệu được phép | 1 | 200.000 | 200.000 | 0 | 200.000 | 3.000 | 203.000 |
| **Tổng** | | | | **1.000.000** | **80.000** | **920.000** | **10.000** | **930.000** |

Phép kiểm tra đầu tiên:

```text
1.000.000 - 80.000 = 920.000
920.000 + 10.000 = 930.000
457.000 + 270.000 + 203.000 = 930.000
```

Đối với bản sao tài liệu, thẩm quyền nhận bản sao vẫn được kiểm tra bằng quy trình truy cập dữ liệu riêng. Có dòng phí không cấp quyền đọc hoặc nhận tài liệu.

## 6. Chia trách nhiệm: giá dịch vụ và phần từng bên chịu

Theo `PAYER-DEMO-v1`, bên bảo hiểm giả lập chịu tổng cộng `300.000` của dòng A; người bệnh chịu phần còn lại của dòng A và toàn bộ B, C. Đây là phân bổ tổng nghĩa vụ đã bao gồm thành phần giả lập theo quy tắc tình huống, không phải kết luận về quyền lợi bảo hiểm thật.

| Dòng | Nghĩa vụ | Người bệnh chịu | Bảo hiểm chịu | Bên khác |
|---|---:|---:|---:|---:|
| A | 457.000 | 157.000 | 300.000 | 0 |
| B | 270.000 | 270.000 | 0 | 0 |
| C | 203.000 | 203.000 | 0 | 0 |
| **Tổng** | **930.000** | **630.000** | **300.000** | **0** |

Hai đẳng thức phải cùng đúng:

```text
Nghĩa vụ của dòng = tổng phần từng bên chịu trên dòng đó
Nghĩa vụ của bảng = tổng phần từng bên chịu trên toàn bảng
```

Không tính `930.000 - 300.000 = 630.000` rồi gọi `630.000` là tổng doanh thu hoặc tổng giá dịch vụ. `630.000` ở đây chỉ là **phần người bệnh chịu**. `300.000` còn lại vẫn có một bên chịu trách nhiệm.

### 6.1. Trạng thái quyền lợi khác với tiền đã nhận

Phân biệt ít nhất:

- **Dự kiến:** chưa đủ căn cứ chốt phần bên chi trả chịu.
- **Đã xác nhận nghĩa vụ theo tình huống:** có căn cứ đưa vào bảng phân bổ.
- **Đã gửi đối soát/yêu cầu thanh toán:** đã chuyển xử lý nhưng chưa có tiền.
- **Đã nhận tiền:** có bút toán nhận tiền thành công.

Không tô trạng thái “đã thanh toán” cho phần bảo hiểm chỉ vì bảng đã ghi `300.000` bên bảo hiểm chịu. Nếu sau này có tranh chấp, từ chối hoặc điều chỉnh quyền lợi, việc chuyển nghĩa vụ sang bên khác cũng cần quyết định và phiên bản mới; không âm thầm cộng vào khoản người bệnh phải trả.

## 7. Từ nghĩa vụ đến số còn phải thu

Đối với từng bên chi trả `b`, dùng cùng đơn vị tiền và cùng phạm vi bảng/lượt:

```text
R_b = tổng tiền nhận thành công được phân bổ cho bên b
      - tổng tiền hoàn thành công cho bên b

Balance_b = L_b - R_b
Còn phải thu_b = MAX(Balance_b, 0)
Đang giữ thừa_b = MAX(-Balance_b, 0)
```

Số đang giữ thừa chưa đương nhiên là số được phép hoàn ngay. Cần xác định người nhận, căn cứ, hạn mức, phê duyệt và xem khoản đó đã được chuyển trừ hoặc hoàn ở giao dịch khác chưa.

### 7.1. Tình trạng thu trước khi hủy dịch vụ

Giả định đã có hai giao dịch thành công:

- `PAY-NB-01`: nhận `500.000` từ người bệnh.
- `PAY-BH-01`: nhận `200.000` từ bên bảo hiểm giả lập.

Không có tiền hoàn hoặc tiền tạm ứng chưa phân bổ trong ví dụ này.

| Bên | Nghĩa vụ `L` | Đã nhận ròng `R` | Còn phải thu | Đang giữ thừa |
|---|---:|---:|---:|---:|
| Người bệnh | 630.000 | 500.000 | 130.000 | 0 |
| Bảo hiểm | 300.000 | 200.000 | 100.000 | 0 |
| **Tổng** | **930.000** | **700.000** | **230.000** | **0** |

Bảng thông báo cho người bệnh có thể ghi “Phần của bạn còn phải trả: 130.000”. Báo cáo công nợ toàn lượt phải vẫn thể hiện `230.000`, gồm `100.000` của bên bảo hiểm. Hai con số khác nhau là đúng vì chúng trả lời hai câu hỏi khác nhau.

### 7.2. Không bù chéo giữa các bên

Một bên nộp thừa không làm biến mất công nợ của bên khác. Nếu có nghiệp vụ chuyển số dư, phải xác nhận quyền chuyển, đối tượng nhận và bút toán liên kết. Không tự động lấy tiền của người bệnh để xóa số bên bảo hiểm còn thiếu chỉ nhằm làm tổng số dư bằng không.

## 8. Hủy dịch vụ sau khi đã thu: điều chỉnh tiền phải thu khác với hoàn tiền

Sau đó, dòng C được duyệt hủy trước khi cung cấp tài liệu. Quy trình giả lập cho phép đảo nguyên dòng C, gồm giá trị sau giảm `200.000` và thành phần `T` giả lập `3.000`.

Đây là **quyết định của ca kiểm thử**, không phải quy tắc xử lý thuế hoặc chứng từ thật. Với tình huống khác, chính sách cần trả về điều chỉnh riêng và chuyển người có thẩm quyền xử lý nếu chưa xác định được.

### 8.1. Bước 1: điều chỉnh nghĩa vụ, chưa hoàn tiền

Tạo `ADJ-C-01`, tham chiếu dòng C gốc và quyết định hủy. Không xóa dòng C khỏi lịch sử.

```text
Điều chỉnh giá gốc:       -200.000
Điều chỉnh giảm trừ:             0
Điều chỉnh sau giảm:     -200.000
Điều chỉnh T giả lập:      -3.000
Điều chỉnh nghĩa vụ:      -203.000
```

Tổng sau điều chỉnh:

```text
G mới = 1.000.000 - 200.000 = 800.000
D mới = 80.000
N mới = 720.000
T mới = 7.000
A mới = 727.000
```

Dòng C trước đây do người bệnh chịu toàn bộ, nên phần người bệnh chịu giảm từ `630.000` xuống `427.000`. Phần bảo hiểm giữ nguyên `300.000`.

| Bên | Nghĩa vụ mới | Nhận ròng trước hoàn | Còn phải thu | Đang giữ thừa |
|---|---:|---:|---:|---:|
| Người bệnh | 427.000 | 500.000 | 0 | 73.000 |
| Bảo hiểm | 300.000 | 200.000 | 100.000 | 0 |
| **Tổng** | **727.000** | **700.000** | **100.000** | **73.000** |

Không được ghi tổng công nợ chỉ còn `27.000` rồi bỏ mất hai số `100.000` và `73.000`. Chênh lệch ròng `27.000` không cho biết đang phải thu ai và đang giữ thừa của ai.

Điểm dễ nhầm: hủy nghĩa vụ `203.000` không có nghĩa hoàn tiền `203.000`. Người bệnh trước đó mới trả `500.000`; sau hủy họ còn nghĩa vụ `427.000`, nên số dư thừa chỉ là `73.000`. Phần `130.000` còn lại của điều chỉnh làm hết khoản trước đó chưa thu, không phải tiền đã nằm trong quỹ để hoàn.

### 8.2. Bước 2: xử lý yêu cầu hoàn và ghi nhận kết quả

Tạo yêu cầu hoàn `REF-REQ-01` trị giá `73.000`, gắn với người nhận đã xác minh và số dư đang giữ thừa. Khi yêu cầu mới được duyệt hoặc gửi đi, tiền nhận ròng vẫn là `700.000`; chưa được coi là đã hoàn.

Chỉ khi có kết quả thành công mới ghi `REF-NB-01 = 73.000`:

```text
Nhận ròng người bệnh = 500.000 - 73.000 = 427.000
Nhận ròng bảo hiểm = 200.000
Nhận ròng toàn lượt = 627.000

Nghĩa vụ = 727.000
Còn phải thu = 100.000 từ bên bảo hiểm
Đang giữ thừa = 0
```

Nếu hoàn thất bại hoặc chưa rõ kết quả, giữ yêu cầu ở trạng thái tương ứng; không tự tạo một lần hoàn mới khi chưa kiểm tra giao dịch cũ. Tình huống bài học chỉ mô tả yêu cầu dữ liệu và đối soát, không thực hiện giao dịch tiền thật.

### 8.3. Sổ biến động tối giản

Dấu trong hai cột cuối có nghĩa riêng: cột nghĩa vụ tăng/giảm khoản phải chịu; cột tiền nhận ròng tăng khi nhận tiền và giảm khi hoàn thành công.

| Sự kiện | Tham chiếu | Bên chịu/chi trả | Đổi nghĩa vụ | Đổi tiền nhận ròng |
|---|---|---|---:|---:|
| Lập phí ban đầu | `BILL-F01-v1` | NB 630.000; BH 300.000 | +930.000 | 0 |
| Nhận tiền NB thành công | `PAY-NB-01` | NB | 0 | +500.000 |
| Nhận tiền BH thành công | `PAY-BH-01` | BH | 0 | +200.000 |
| Đảo dòng C được duyệt | `ADJ-C-01` | NB | -203.000 | 0 |
| Yêu cầu hoàn được duyệt | `REF-REQ-01` | NB | 0 | 0 |
| Hoàn NB thành công | `REF-NB-01` | NB | 0 | -73.000 |
| **Tổng hiện hành** | | | **727.000** | **627.000** |

Bảng phí và sổ tiền trả lời hai câu hỏi khác nhau. Việc nhìn chúng cạnh nhau giúp nhận ra ngay trường hợp đã điều chỉnh giá nhưng chưa hoàn tiền hoặc đã hoàn tiền nhưng thiếu căn cứ giảm nghĩa vụ.

## 9. Số lượng, phân bổ và làm tròn

Chính sách tiền trong hệ thống phải chỉ rõ đơn vị lưu, độ chính xác trung gian, mốc làm tròn và cách xử lý phần dư. Không dùng số hiển thị đã làm tròn để tính lại một lớp công thức khác mà không có quy tắc.

### 9.1. Một cách quy định cho ca giả lập

- Lưu số tiền đã chốt theo đơn vị nguyên của đồng giả lập.
- Số lượng có đơn vị nghiệp vụ; nếu quy đổi thì lưu cả giá trị gốc và hệ số quy đổi đã dùng.
- Tính thành tiền rồi làm tròn theo từng dòng theo quy tắc đã duyệt.
- Giảm trừ cấp lượt phải phân bổ hết xuống các dòng đủ điều kiện.
- Tổng bảng bằng tổng các dòng đã chốt, không tính lại từ số tổng trung gian khác.
- Điều chỉnh đảo toàn dòng dùng đúng các số đã ghi ở phiên bản gốc, không dùng giá và chính sách hiện hành để tính lại lịch sử.

Với số lượng phân đoạn, quy tắc cần chỉ rõ có cho phép nhập không. Không tự làm tròn số lượng dịch vụ từ `1,5` thành `2` rồi gọi đó là làm tròn tiền.

### 9.2. Ví dụ phần dư phân bổ

Một khoản giảm trừ giả lập `10` đơn vị cần chia đều cho ba dòng có cùng trọng số. Không thể ghi mỗi dòng `3` rồi làm mất `1` đơn vị. Có thể quy định trước:

1. Tính phần thô bằng số thập phân chính xác.
2. Ghi phần nguyên cho mỗi dòng.
3. Phân bổ các đơn vị dư theo phần lẻ lớn nhất.
4. Nếu bằng nhau, dùng thứ tự dòng ổn định đã công bố.

Kết quả có thể là `4`, `3`, `3`; tổng phải bằng `10`. Đây chỉ là một thuật toán giả lập có thể chọn, không phải quy tắc bắt buộc cho mọi cơ sở. Khi hủy, phải xác định đang đảo phân bổ gốc hay tái phân bổ theo một quyết định mới, không âm thầm thay số ở các dòng còn lại.

## 10. Dữ liệu tối thiểu để truy vết số tiền

Không cần sao chép nội dung kết quả chuyên môn vào bảng viện phí. Chỉ lưu tham chiếu đủ để kiểm tra nguồn phát sinh và điều kiện tính phí.

| Nhóm dữ liệu | Trường cần xem xét |
|---|---|
| Liên kết nghiệp vụ | Mã hồ sơ, lượt, yêu cầu dịch vụ, cơ sở, dòng nguồn và mã dòng tính phí |
| Phiên bản giá | Mã dịch vụ, đơn vị tính, số lượng, đơn giá, phiên bản giá, mốc chọn phiên bản |
| Giảm trừ | Mã khoản giảm, phạm vi, số tiền, người duyệt, căn cứ và kết quả phân bổ |
| Thành phần giả lập | Chế độ giá, mã/phiên bản `MOCK-T`, trạng thái đánh giá, số tiền trả về |
| Trách nhiệm chi trả | Bên chịu, số tiền chịu, trạng thái xác nhận và căn cứ phiên bản |
| Thu/hoàn | Mã giao dịch, bên nộp/nhận, số tiền, trạng thái, phân bổ, tham chiếu giao dịch gốc |
| Điều chỉnh | Loại điều chỉnh, dòng bị điều chỉnh, các thành phần có dấu, lý do và phê duyệt |
| Lưu vết | Người thao tác, thời điểm, phiên bản trước/sau, mã yêu cầu chống lặp |

Dòng đã chốt cần giữ ảnh chụp chính sách hoặc dữ liệu tham chiếu đủ để tái hiện. Nếu chỉ lưu mã danh mục đang thay đổi mà không có phiên bản, báo cáo cũ có thể tự đổi số khi giá mới được ban hành trong hệ thống.

### 10.1. Chống ghi nhận lặp và tranh chấp phiên bản

- Cùng một sự kiện nguồn gửi lại không tạo thêm một dòng tính phí.
- Cùng một phản hồi thanh toán gửi lại không cộng tiền nhận hai lần.
- Điều chỉnh đã áp dụng không được áp dụng lại khi tải lại màn hình.
- Hai yêu cầu hoàn đồng thời phải cùng kiểm tra số dư còn có thể hoàn và khoản đang được giữ cho yêu cầu khác.
- Nếu bảng đã đổi trong lúc người dùng đang duyệt giảm trừ, yêu cầu tải phiên bản mới hoặc kiểm tra lại; không ghi đè bằng số cũ.

Kiểm soát chống lặp dựa trên mã nghiệp vụ và phiên bản, không chỉ dựa vào việc “hai số tiền giống nhau”. Hai dịch vụ hợp lệ có thể có cùng giá.

## 11. Phân quyền theo trách nhiệm vận hành

| Vai trò | Quyền phù hợp trong thiết kế minh họa | Ranh giới |
|---|---|---|
| Tiếp nhận | Xem số người bệnh cần nộp cho lượt được giao, xác minh liên kết hồ sơ/lượt | Không tự sửa giá, duyệt giảm hay xem toàn bộ kết quả chuyên môn |
| Nhân sự lập phí | Lập dòng từ nguồn hợp lệ, giải thích thành phần tính tiền | Không tự duyệt ngoại lệ do chính mình tạo |
| Người duyệt giảm/điều chỉnh | Xem căn cứ và duyệt trong phạm vi được giao | Không xóa lịch sử hoặc duyệt ngoài hạn mức |
| Thu ngân | Ghi nhận kết quả thu/hoàn theo quyền và chứng từ vận hành | Không đổi nghĩa vụ để làm khớp quỹ |
| Nhân sự bảo hiểm | Xử lý phần bên bảo hiểm và trạng thái đối soát được giao | Không tự chuyển khoản bị từ chối sang người bệnh |
| Đối soát/kiểm soát | So sánh bảng phí, phân bổ nghĩa vụ và sổ tiền | Không cần mặc định quyền đọc mọi nội dung hồ sơ |
| Người bệnh/người được ủy quyền | Xem bảng giải thích và phần phải trả được phép cung cấp | Không được xem dữ liệu của người khác hoặc thông tin nội bộ vượt phạm vi |

Phê duyệt hủy dịch vụ, phê duyệt điều chỉnh phí và phê duyệt hoàn tiền có thể là ba quyết định liên kết nhưng không đồng nghĩa. Lưu đủ người duyệt, phạm vi, lý do và kết quả; thu hồi quyền truy cập không được xóa dấu vết các quyết định đã thực hiện.

## 12. Luồng vận hành và các nhánh ngoại lệ

```mermaid
flowchart TD
    A["Nguồn dịch vụ đủ điều kiện"] --> B["Chọn phiên bản giá và đơn vị tính"]
    B --> C["Tính giá gốc và giảm trừ"]
    C --> D["Đánh giá thành phần giả lập"]
    D --> E{"Đủ dữ kiện và nhất quán?"}
    E -- Không --> F["Giữ tạm tính và chuyển kiểm tra"]
    E -- Có --> G["Chốt nghĩa vụ theo phiên bản"]
    G --> H["Chia phần từng bên chịu"]
    H --> I["Đối chiếu tiền nhận và tiền hoàn thành công"]
    I --> J["Hiển thị phải thu và số giữ thừa theo bên"]
    J --> K{"Có điều chỉnh được duyệt?"}
    K -- Có --> L["Ghi dòng điều chỉnh có tham chiếu"]
    L --> H
    K -- Không --> M["Theo dõi đối soát còn mở"]
```

Một số nhánh cần đặc tả riêng:

- **Thiếu giá hoặc thành phần giả lập chưa xác định:** chưa chốt cuối, phân công người xử lý; không tự gán không đồng.
- **Giảm trừ vượt giá gốc:** chặn hoặc chuyển duyệt theo loại ngoại lệ rõ ràng; không cho số âm lọt qua dưới dạng dịch vụ mới.
- **Chưa xác nhận bên chi trả:** ghi dự kiến riêng; không thông báo phần còn lại cho người bệnh như một nghĩa vụ đã chắc chắn.
- **Hủy một phần số lượng:** xác định phần được hủy và khoản giảm được đảo; không mặc định chia đều nếu chính sách gốc không chia đều.
- **Phản hồi thu/hoàn chưa rõ:** giữ trạng thái đang đối soát; không coi thất bại chỉ vì hết thời gian chờ và không tạo lặp giao dịch.
- **Sửa kết quả nhưng không có quyết định tài chính:** giữ nghĩa vụ hiện tại, liên kết phiên bản kết quả mới khi cần; không tự lập phí lần hai.

## 13. Sản phẩm mẫu: đặc tả kiểm chứng BILL-F01

### 13.1. Đầu vào, luồng đầu-cuối và đầu ra bàn giao

Đầu vào là bộ mã và chính sách ở mục 5: hồ sơ `PAT-F01`, lịch `APT-F01`, lượt `ENC-F01`, ba nguồn `ORD-A/B/C` và bảng `BILL-F01`. Dùng đúng các phiên bản giá, giảm trừ, `MOCK-T-v1` và phân bổ bên chịu đã nêu; không suy thêm thuế suất hay quyền lợi thật. Bộ phận lập phí xác nhận nguồn, tính ba dòng và chốt nghĩa vụ; nhân sự bảo hiểm xác nhận phân bổ; thu ngân ghi hai kết quả nhận tiền giả lập thành công. Sau đó người có thẩm quyền duyệt hủy C, người phụ trách phí ghi `ADJ-C-01`, luồng hoàn riêng xác minh người nhận và duyệt `REF-REQ-01`; chỉ phản hồi thành công mới ghi `REF-NB-01`.

Đầu ra bàn giao gồm bảng thành phần ở mục 5, bảng bên chịu ở mục 6, sổ biến động ở mục 8 và bộ tiêu chí dưới đây. Ảnh chụp cuối phải có đủ: `BILL-F01-v2` nối về `BILL-F01-v1`, tổng `G=800.000`, `D=80.000`, `N=720.000`, `T=7.000`, `A=727.000`; NB chịu/nhận ròng `427.000/427.000`, BH chịu/nhận ròng `300.000/200.000`; còn phải thu BH `100.000`, giữ thừa `0`. Kết thúc ca hủy và hoàn không có nghĩa lượt đã hết công nợ: phần BH vẫn mở để đối soát. Lưu liên kết C → `ADJ-C-01` → `REF-REQ-01` → `REF-NB-01` cùng người duyệt, lý do và mã chống lặp; không xóa dòng C.

Ba điểm thiết kế cần giữ khi hiện thực hóa:

1. **Đóng băng đầu vào đã chốt:** lưu phiên bản và các hằng số `MOCK-T` để tái hiện đúng `930.000` rồi `727.000`; đổi danh mục không được tính lại quá khứ.
2. **Tách nghĩa vụ, trách nhiệm và tiền:** điều chỉnh C giảm phần NB `203.000`, nhưng chỉ tạo dư `73.000`; hoàn đúng giá hủy sẽ vượt số cơ sở đang giữ thừa. BH không được hưởng hay gánh phần hoàn của NB.
3. **Tách quyết định và kết quả thực hiện:** phê duyệt hoàn chưa làm giảm tiền ròng. Mỗi sự kiện thành công chỉ ghi một lần, gắn phiên bản và giao dịch gốc để xử lý thông điệp lặp hoặc chưa rõ kết quả.

### 13.2. Tiêu chí nghiệm thu và nhánh ngoại lệ

Đây là kiểm chứng yêu cầu nghiệp vụ trên dữ liệu mô phỏng, không phải kiểm toán hay phê duyệt thuế thực tế. Mỗi hàng dùng trạng thái trước sự kiện tương ứng trong luồng đầu-cuối, trừ hàng nêu rõ nhánh độc lập.

| Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|
| Lập ba dòng A, B, C với đúng phiên bản | Giá gốc 1.000.000; giảm 80.000; sau giảm 920.000; T giả lập 10.000; nghĩa vụ 930.000 |
| Chia trách nhiệm theo tình huống | NB 630.000; BH 300.000; tổng bằng 930.000 |
| Nhận NB 500.000 và BH 200.000 thành công | NB còn 130.000; BH còn 100.000; tiền nhận ròng 700.000 |
| Gửi lại thông điệp nhận NB cũ | Tiền nhận vẫn 500.000 từ NB, không thành 1.000.000 |
| Duyệt đảo dòng C | Nghĩa vụ 727.000; NB chịu 427.000; BH chịu 300.000 |
| Chưa hoàn sau khi đảo C | NB giữ thừa 73.000; BH còn thiếu 100.000; tiền nhận ròng vẫn 700.000 |
| Chỉ duyệt yêu cầu hoàn 73.000 | Chưa giảm tiền nhận ròng; lưu khoản hoàn đang xử lý |
| Hoàn thành công 73.000 | Nhận ròng 627.000; còn phải thu BH 100.000; không giữ thừa |
| Nhận lại thông điệp hoàn cũ | Không hoàn thêm hoặc giảm tiền nhận ròng lần nữa |
| Thay `MOCK-T-v1` bằng phiên bản mới trong danh mục | Bảng đã chốt không đổi nếu chưa có điều chỉnh được duyệt |
| Có hai lịch hẹn trùng nhưng chỉ một nguồn dịch vụ thực tế | Không tạo hai dòng phí chỉ vì có hai lịch hẹn |
| Gộp hồ sơ đã được duyệt | Giữ tham chiếu và số dư của từng bảng, không tự xóa hoặc bù công nợ |
| Nhánh độc lập: T của C còn `NOT_EVALUATED` trước chốt | Giữ bảng tạm tính, chỉ rõ dòng thiếu dữ kiện và chuyển người phụ trách; không dùng tổng tạm làm căn cứ hoàn |
| Nhánh độc lập: tiếp nhận yêu cầu sửa đơn giá hoặc tự duyệt hoàn | Từ chối do sai quyền; không đổi bảng phí/sổ tiền và lưu sự kiện bị từ chối theo chính sách kiểm soát |
| Kết quả dịch vụ được sửa từ phiên bản 1 sang 2, chưa có quyết định tài chính | Giữ cả hai phiên bản kết quả và lý do, nối tham chiếu cần thiết; nghĩa vụ và tiền ròng không đổi |

Đẳng thức kiểm tra theo từng bên:

```text
L_b - R_b = Còn phải thu_b - Đang giữ thừa_b
```

Đẳng thức tổng dùng để phát hiện lệch số, nhưng không thay thế việc kiểm tra từng bên và từng dòng. Hai sai lệch ngược chiều có thể triệt tiêu trong tổng.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi phần BH chịu là giảm giá | Giảm cả nghĩa vụ lẫn công nợ BH, thiếu nguồn thanh toán | Đặt quyền lợi ở bảng phân bổ trách nhiệm |
| Trừ tiền đã nộp vào giá sau giảm | Giá dịch vụ thay đổi theo tiến độ nộp tiền | Giữ bảng phí riêng, trừ ở số dư thanh toán |
| Cộng lại T vào giá đã bao gồm | Tăng nghĩa vụ hai lần | Lưu chế độ giá; nếu đầu vào đã gồm T thì không chạy nhánh cộng riêng, chưa có quy tắc tách thì chuyển kiểm tra |
| Gán T chưa biết thành 0 | Chốt cuối từ dữ kiện chưa đủ | Giữ `NOT_EVALUATED`, chặn chốt cuối và gán người xử lý; chỉ số 0 đã `RESOLVED_AMOUNT` mới được dùng |
| Hoàn đúng giá dòng bị hủy | Có thể hoàn cả phần chưa từng thu | Tính số dư theo bên sau điều chỉnh; ca C chỉ dư `73.000`, không hoàn `203.000`; trừ cả khoản đã giữ cho yêu cầu khác |
| Xóa dòng phí đã hủy | Mất lý do thay đổi và liên kết với giao dịch thu cũ | Giữ C và ghi `ADJ-C-01` có dấu, tham chiếu dòng gốc cùng lý do/người duyệt |
| Đánh dấu hoàn khi vừa gửi yêu cầu | Sổ báo đã ra tiền dù chưa có kết quả | Giữ trạng thái chờ/đối soát; chỉ cập nhật tiền ròng một lần khi kết quả thành công gắn đúng mã giao dịch |
| Chỉ lưu tổng phải trả | Không giải thích được giá, giảm, T và chia bên chịu | Lưu cấu phần theo dòng cùng phiên bản |
| Dùng giá mới để tính lại hoàn của dòng cũ | Không khớp số đã chốt và số đã thu | Bám phiên bản gốc, thêm điều chỉnh được duyệt nếu cần |
| Bù công nợ toàn hồ sơ sau gộp | Trộn lượt, người nộp và bên chịu | Giữ phạm vi bảng/lượt; chuyển số dư phải là nghiệp vụ riêng |

## 15. Bài thực hành

Mỗi bài dưới đây là một ca riêng, không cộng số với `BILL-F01` hoặc với bài khác. Các thành phần T vẫn là hằng số giả lập được cho sẵn, không phải thuế suất.

### Bài 1: tách phí và công nợ

Một dòng có số lượng `3`, đơn giá `120.000`, giảm trừ đã duyệt toàn dòng `30.000`, thành phần T giả lập cộng riêng `5.000`. Bảo hiểm được xác nhận chịu `100.000` trong nghĩa vụ cuối; người bệnh chịu phần còn lại. Đã nhận thành công từ người bệnh `180.000`, chưa nhận từ bảo hiểm; không có tiền hoàn hay tạm ứng khác.

Hãy tính giá gốc, giá sau giảm, nghĩa vụ cuối, phần từng bên chịu và số còn phải thu của mỗi bên. Giải thích vì sao không trừ `100.000` bảo hiểm vào cột giảm trừ.

<details>
<summary>Tự đối chiếu bài 1</summary>

- Giá gốc: `3 × 120.000 = 360.000`.
- Sau giảm: `360.000 - 30.000 = 330.000`.
- Nghĩa vụ: `330.000 + 5.000 = 335.000`.
- Bảo hiểm chịu `100.000`; người bệnh chịu `235.000`.
- Người bệnh còn `235.000 - 180.000 = 55.000`; bảo hiểm còn `100.000`.
- Tổng còn phải thu `155.000`; nghĩa vụ `335.000 = 180.000 + 155.000`.
- `100.000` chỉ đổi bên chịu trách nhiệm, không làm giảm nghĩa vụ của dịch vụ.

</details>

### Bài 2: hủy sau khi thu một phần

Một ca riêng có nghĩa vụ ban đầu `600.000`, toàn bộ người bệnh chịu, đã thu thành công `450.000`. Một điều chỉnh được duyệt giảm nghĩa vụ `220.000`, đã bao gồm mọi cấu phần giả lập liên quan. Không còn khoản điều chỉnh nào khác.

Hãy tính nghĩa vụ mới, số đang giữ thừa trước hoàn và số có thể đưa vào yêu cầu hoàn nếu đã đáp ứng mọi điều kiện phê duyệt. Sau khi hoàn thành công đúng số đó, tiền nhận ròng là bao nhiêu? Vì sao không hoàn `220.000`?

<details>
<summary>Tự đối chiếu bài 2</summary>

- Nghĩa vụ mới `600.000 - 220.000 = 380.000`.
- Đã nhận ròng trước hoàn `450.000`, giữ thừa `70.000`.
- Có thể lập yêu cầu hoàn `70.000` trong giả định đã đủ mọi điều kiện, không phải `220.000`.
- Khi chỉ duyệt hoặc gửi yêu cầu, tiền ròng vẫn là `450.000`.
- Khi hoàn thành công `70.000`, tiền nhận ròng còn `380.000`; không còn phải thu hoặc giữ thừa.
- `150.000` của điều chỉnh đã xóa phần chưa thu trước đó; chỉ `70.000` trở thành tiền giữ thừa.

</details>

### Bài 3: không bù chéo các bên

Một ca riêng đã chốt: người bệnh chịu `400.000`, bảo hiểm chịu `250.000`. Đã nhận người bệnh `430.000`, bảo hiểm `150.000`; chưa có hoàn tiền. Không có thỏa thuận chuyển số dư giữa hai bên.

Hãy lập số dư theo bên, tổng khoản phải thu và tổng số đang giữ thừa. Một màn hình chỉ hiển thị “còn thiếu 70.000” đã bỏ mất thông tin gì?

<details>
<summary>Tự đối chiếu bài 3</summary>

- Người bệnh: `400.000 - 430.000 = -30.000`, đang giữ thừa `30.000`.
- Bảo hiểm: `250.000 - 150.000 = 100.000`, còn phải thu `100.000`.
- Tổng phải thu `100.000`; tổng giữ thừa `30.000`.
- Chênh lệch ròng `70.000` không phải số cần thu từ người bệnh và không thay thế được hai số dư theo bên.
- Cần xử lý số giữ thừa của người bệnh và công nợ bảo hiểm theo hai luồng phù hợp, không tự bù chéo.

</details>

### Bài 4: phân bổ phần dư và chặn hoàn đồng thời

Ca độc lập `BILL-X04` có ba dòng H1, H2, H3; mỗi dòng một đơn vị giá `100` đồng giả lập. Giảm trừ cấp bảng là `10`, chia theo trọng số bằng nhau `1:1:1` rồi phân bổ phần dư theo phần lẻ lớn nhất; khi bằng nhau ưu tiên H1 → H2 → H3. `MOCK-T-X04` trả sẵn T cộng riêng lần lượt `2`, `0`, `1`, không tính theo tỷ lệ. Chỉ NB chịu và đã nhận thành công `300`.

H1 sau đó được duyệt đảo toàn dòng, gồm đúng giảm trừ và T đã chốt; không phân bổ lại giảm trừ của H2/H3. Sau điều chỉnh, yêu cầu R1 trị giá `70` đã được duyệt và giữ số dư cho hoàn nhưng chưa có kết quả. R2 mới yêu cầu hoàn `60`. Chính sách mô phỏng: phải giữ số dư cho từng yêu cầu đang xử lý; yêu cầu mới vượt số còn sẵn bị từ chối ở kiểm tra số dư; không tự đổi số tiền yêu cầu; nhận lặp phản hồi thành công không tạo bút toán mới. Giả định mọi điều kiện về người nhận/phê duyệt khác đều đạt.

**Yêu cầu đầu ra:** lập bảng G/D/N/T/A của ba dòng và tổng ban đầu; tính nghĩa vụ sau đảo H1; tính số đang giữ thừa và số còn sẵn sau khi giữ cho R1; quyết định đối với R2; tính lại tiền nhận ròng và số còn giữ thừa khi R1 thành công. Viết ít nhất bốn tiêu chí Given–When–Then kiểm thử phân bổ, tiền đang chờ, giới hạn hoàn và phản hồi lặp.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Dòng | G | D | N | T cho sẵn | A |
|---|---:|---:|---:|---:|---:|
| H1 | 100 | 4 | 96 | 2 | 98 |
| H2 | 100 | 3 | 97 | 0 | 97 |
| H3 | 100 | 3 | 97 | 1 | 98 |
| Tổng | 300 | 10 | 290 | 3 | 293 |

Giảm `4/3/3` bảo toàn tổng `10` theo thứ tự xử lý phần dư. Đảo H1 bằng `G=-100, D=-4, N=-96, T=-2, A=-98`, nên còn `G=200, D=6, N=194, T=1, A=195`. NB đã nộp `300`, đang giữ thừa `105`; R1 giữ `70`, nên còn `35` chưa bị giữ. Từ chối R2 `60` ở lần kiểm tra số dư theo chính sách đã cho; không tự gửi hoàn và không tự sửa R2 thành `35`. Một yêu cầu mới tối đa `35` chỉ có thể tiếp tục sau khi kiểm tra lại dữ kiện/phiên bản.

Khi R1 thành công, tiền nhận ròng còn `300-70=230`, giữ thừa `230-195=35` và giải phóng đúng khoản giữ `70` của R1. Không trừ `70` lần nữa khỏi số `35` vì số tiền đã được phản ánh ở tiền ròng.

1. **Given** ba dòng và quy tắc ưu tiên trên, **When** phân bổ giảm `10`, **Then** D là `4/3/3`, tổng A `293`; không mất một đơn vị phần dư.
2. **Given** nghĩa vụ sau đảo `195`, tiền nhận `300`, **When** R1 được duyệt và giữ `70`, **Then** tiền ròng vẫn `300`, giữ thừa `105`, còn sẵn cho yêu cầu khác `35`; phê duyệt chưa làm ra tiền.
3. **Given** khoản giữ R1 còn hiệu lực, **When** R2 xin `60`, **Then** không cho gửi hoàn vì `60>35`, ghi lý do và giữ nguyên số yêu cầu.
4. **Given** R1 chờ kết quả, **When** nhận thành công đúng mã R1 lần đầu, **Then** chỉ thêm một bút toán hoàn `70`, tiền ròng `230`, giữ thừa `35`, khoản giữ R1 không còn hiệu lực.
5. **Given** R1 đã thành công, **When** cùng mã phản hồi được gửi lại, **Then** không thêm bút toán; tiền ròng/giữ thừa vẫn `230/35` vì một kết quả không được áp dụng hai lần.

</details>

## 16. Câu hỏi tự kiểm tra

1. Trong bài này, giá gốc khác gì với đơn giá, giá sau giảm và tiền đã thu?
2. Vì sao một dòng `T = 0` đã đánh giá khác với dòng chưa xác định T?
3. Khoản bên bảo hiểm chịu làm thay đổi giá dịch vụ hay chỉ đổi bên chịu trách nhiệm?
4. Hủy một dòng đã tính phí cần tác động lên những sổ nào, và vào thời điểm nào?
5. Tại sao không thể kết luận hết công nợ chỉ từ tổng tiền nhận ròng của mọi bên?
6. Khi sửa kết quả hoặc gộp hồ sơ trùng, điều gì ngăn hệ thống tự lập phí hoặc hoàn tiền lặp?

<details>
<summary>Gợi ý trả lời</summary>

1. Đơn giá là giá trên một đơn vị; giá gốc là thành tiền trước giảm của dòng; giá sau giảm loại phần giảm được duyệt; tiền đã thu là biến động thanh toán độc lập.
2. Số không đã đánh giá là một kết quả chính sách; chưa xác định là thiếu kết quả và chưa đủ căn cứ chốt cuối.
3. Quyền lợi phân bổ trách nhiệm. Chỉ giảm giá thực sự mới đi vào giảm trừ của dịch vụ.
4. Quyết định điều chỉnh thay nghĩa vụ và phân bổ bên chịu; tiền ròng chỉ thay khi có thu hoặc hoàn thành công. Yêu cầu hoàn đang xử lý chưa làm ra tiền.
5. Một bên có thể nộp thừa trong khi bên khác còn thiếu; cộng tổng có thể che mất cả công nợ lẫn nghĩa vụ xử lý số dư thừa.
6. Liên kết nguồn phát sinh ổn định, phiên bản, mã chống lặp, phê duyệt độc lập và việc không suy diễn thay đổi tài chính chỉ từ thay đổi hồ sơ/kết quả.

</details>

## 17. Checklist nghiệm thu

- [ ] “Giá gốc”, “giảm trừ”, “phần bên chịu”, “đã thu” và “còn phải thu” có định nghĩa không chồng lấn.
- [ ] Mọi dòng phí liên kết đúng lượt, yêu cầu dịch vụ và nguồn phát sinh; không tính lặp từ lịch hẹn hay kết quả gửi lại.
- [ ] Đơn vị, số lượng, đơn giá, cấu trúc giá và phiên bản đều rõ.
- [ ] Thứ tự giảm trừ, phân bổ cấp lượt và cách xử lý phần dư đã được quyết định.
- [ ] Thành phần thuế trong tài liệu kiểm thử là giả lập; không dùng nó làm kết luận cho giao dịch thực tế.
- [ ] Dữ kiện chưa xác định không bị đổi ngầm thành số không.
- [ ] Tổng phần từng bên chịu khớp nghĩa vụ sau điều chỉnh.
- [ ] Số tiền nhận ròng chỉ dùng thu/hoàn thành công, không dùng yêu cầu còn chờ.
- [ ] Số còn phải thu và số đang giữ thừa được trình bày theo từng bên, không bù chéo mặc định.
- [ ] Hủy dịch vụ, điều chỉnh phí và hoàn tiền có căn cứ, trạng thái và phê duyệt riêng.
- [ ] Phiên bản cũ, giao dịch gốc và lý do thay đổi vẫn truy được.
- [ ] Quyền xem dữ liệu viện phí không mặc nhiên cấp quyền đọc kết quả hoặc toàn bộ hồ sơ.

**Điểm chốt:** Giải thích được số phải thanh toán nghĩa là đi ngược được từ số dư theo bên về tiền đã nhận ròng, nghĩa vụ được phân bổ, từng dòng giá sau giảm và chính sách đã dùng. Không sửa một lớp số liệu để che chênh lệch ở lớp khác.

## 18. Tài liệu tham khảo

Các nguồn dưới đây là đặc tả HL7 FHIR R4 dùng để tra cứu mô hình trao đổi dữ liệu. Chúng không quy định giá, thuế, quyền lợi bảo hiểm, công thức hoàn hoặc thủ tục chứng từ thực tế tại Việt Nam. Các trạng thái nội bộ, mã giả lập và công thức của bài là lựa chọn thiết kế cho ca kiểm thử, không phải một triển khai FHIR hoàn chỉnh.

1. [HL7 FHIR R4 — ChargeItem: Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/chargeitem.html)
   Tra cứu nguồn phát sinh tính phí, liên kết ngữ cảnh và ranh giới giữa dữ liệu dịch vụ với giao dịch tiền; dùng khi xác định một thông điệp nguồn có được tạo dòng phí mới hay không.
2. [HL7 FHIR R4 — Invoice: lineItem.priceComponent](https://hl7.org/fhir/R4/invoice.html)
   Tra cứu cấu phần giá trên dòng và tổng bảng, gồm loại giá cơ sở, giảm và thành phần mang nhãn thuế; mô hình trường không xác định mức áp dụng hay cách tính thuế thực tế.
3. [HL7 FHIR R4 — Account: Scope and Usage; Background and Context](https://hl7.org/fhir/R4/account.html)
   Tra cứu vai trò tập hợp khoản phí, bên chịu trách nhiệm và phạm vi của hệ thống lập phí; phép tính số dư và phân bổ trong bài vẫn cần chính sách nội bộ riêng.
4. [HL7 FHIR R4 — PaymentReconciliation: Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html)
   Tra cứu thông tin đối soát khoản tiền bên chi trả và liên kết phân bổ; phân biệt kết quả xác nhận quyền lợi với bằng chứng đã nhận tiền, không dùng thay cho mọi loại sổ thu/hoàn nội bộ.
