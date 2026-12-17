# Thực hành cấp một phần rồi hủy phần còn lại bằng đơn giả lập

> **Trọng tâm bài học:** Đối soát riêng ba lớp lượng lịch sử, phí đã ghi nhận và tiền có xác nhận để chứng minh phần nào thực sự khớp chứng cứ. **Nguyên tắc cốt lõi:** Khóa theo đúng đối tượng, phiên bản và dòng; giữ lịch sử nguồn, phân biệt sự kiện truyền lại với sự kiện mới và không bù chéo trách nhiệm giữa các bên.

> **Phạm vi bài thực hành:** Chỉ đối soát bản chụp dữ liệu lịch sử đã được nguồn có thẩm quyền phê duyệt. Các lượng trong bài là **đơn vị trừu tượng U**, không đại diện thuốc, viên, liều, hàm lượng, quy cách hay vật tư thật. Người học không thực hiện cấp phát, chia tách, lựa chọn thuốc, sửa đơn hoặc quyết định ngừng sử dụng. Cụm “cấp một phần rồi hủy phần còn lại” trong tiêu đề chỉ là tên tình huống nghiệp vụ cần kiểm chứng trên chứng từ đã có.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu nguồn và kết quả khi xác định phạm vi đối soát.
2. Lập bảng lượng U chỉ đóng góp một lần cho mỗi sự kiện nghiệp vụ đồng nhất, đồng thời giữ đủ các lượt nhận làm chứng cứ.
3. Tính trách nhiệm cuối, thu ròng và chênh lệch theo từng bên từ chứng từ giả lập đã được cung cấp.
4. Kiểm chứng riêng kết luận lượng, phí và tiền; chỉ rõ chỉ tiêu chưa thể chốt khi thiếu hoặc xung đột chứng cứ.
5. Thiết kế báo cáo chỉ đọc và tiêu chí nghiệm thu có truy nguyên phiên bản, giới hạn dữ liệu theo người được xem.

## 1. Bài toán vận hành

Trong phân hệ cấp phát thuốc, một hồ sơ có thể được hiển thị là đã đóng nhưng dữ liệu đối soát vẫn cần trả lời ba câu hỏi khác nhau:

1. Bao nhiêu U đã được chứng từ lịch sử xác nhận?
2. Bao nhiêu U thuộc phần còn lại đã có xác nhận đóng từ nguồn phê duyệt?
3. Phí cuối cùng, số tiền thực thu và số còn phải thu của từng bên có khớp nhau không?

Một nhãn trạng thái duy nhất không trả lời được cả ba câu hỏi. Chẳng hạn, “đã đóng phần còn lại” không có nghĩa là mọi chứng từ trước đó bị xóa; “đã có chứng từ hoàn” không có nghĩa là nguồn thanh toán đã xác nhận tiền hoàn thành công.

Bài này thuộc phân tích nghiệp vụ vận hành cơ sở y tế. Kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS, nên phần thực hành tập trung vào ranh giới dữ liệu y tế, chứng cứ nguồn, trách nhiệm thanh toán và quyền đọc báo cáo. Tất cả mã, số lượng và tiền bên dưới đều giả lập; không dùng để suy ra quyết định chuyên môn, quyền lợi bảo hiểm thực tế hoặc yêu cầu pháp lý.

### Sản phẩm người học cần lập

- Một bảng đối soát lượng U theo từng phiên bản của đối tượng nguồn.
- Một bảng phân biệt giá trị ghi nhận, điều chỉnh, thực thu, thực hoàn và còn phải thu.
- Một kết luận nêu rõ phần đã đủ chứng cứ và phần còn thiếu.
- Một danh sách ngoại lệ có mã chứng từ, không chứa hướng dẫn thao tác cấp phát.

Mọi sản phẩm đều ở chế độ **chỉ đọc dữ liệu đầu vào**. Không có bước ghi vào hệ thống nghiệp vụ, phát lệnh thay đổi trạng thái hay thực hiện giao dịch tiền.

## 2. Phân biệt các đối tượng trước khi tính

| Đối tượng | Mã giả lập | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|---|
| Hồ sơ người bệnh | PT-SIM-012 | Khóa liên kết đã khử định danh | Không phải lịch hẹn hoặc đơn |
| Lịch hẹn | AP-SIM-012 | Thông tin hành chính về một lần hẹn | Có lịch hẹn không chứng minh đã phát sinh lượt khám |
| Lượt khám | ENC-SIM-012 | Ngữ cảnh hành chính của bộ chứng từ | Không chứng minh đã có kết quả chuyên môn |
| Đơn/yêu cầu nguồn giả lập | RQ-SIM-012, phiên bản v1 | Đối tượng đã được nguồn khác phê duyệt; nội dung chuyên môn không được cung cấp | Không cho phép người học sửa, chia hoặc thực hiện đơn |
| Chứng từ xác nhận lịch sử | EV-SIM-010 | Chứng cứ nguồn về 5 U đã được ghi nhận | Không chứng minh việc sử dụng thuốc |
| Chứng từ đóng phần còn lại | EV-SIM-020 | Chứng cứ nguồn về 7 U ở trạng thái đóng đã phê duyệt | Không phải quyết định ngừng thuốc hoặc xóa chứng từ cũ |
| Tài khoản phí | ACC-SIM-012 | Nơi tham chiếu các dòng phí, điều chỉnh và thanh toán | Số dư không tự cho biết tiền đã về |
| Kết quả chuyên môn | Không có trong dữ liệu | Đối tượng khác với chứng từ cấp phát | Không được tạo kết quả hoặc suy ra kết quả từ trạng thái đối soát |

Việc một người bệnh có nhiều lịch hẹn, lượt khám hoặc đơn không làm các đối tượng đó trở thành một. Trong bài, tất cả phép cộng phải khóa theo **RQ-SIM-012/v1 và dòng L1**. Không cộng chứng từ chỉ vì cùng PT-SIM-012.

Nếu phát hiện hồ sơ trùng, lịch hẹn trùng hoặc tham chiếu sai lượt khám, báo cáo chỉ ghi ngoại lệ và bằng chứng. Không tự gộp hồ sơ, đổi khóa người bệnh hoặc thay quan hệ chứng từ để làm cân số. Tương tự, bài này không có dữ liệu kết quả để thực hành điều chỉnh kết quả; mọi liên hệ đến phiên bản chỉ phục vụ truy nguyên chứng từ hành chính.

## 3. Hợp đồng dữ liệu của bài

### 3.1. Lượng U và trạng thái nguồn

Nguồn cung cấp ba loại dữ kiện trừu tượng:

| Tên trong bài | Nội dung đã được cung cấp | Vai trò đối soát |
|---|---|---|
| BASE_APPROVED | Bản chụp gốc có lượng nền 12 U | Mẫu số của bảng lượng |
| PART_RECORDED_APPROVED | Chứng từ lịch sử có 5 U được chấp nhận trong phạm vi bài | Thành phần lượng đã ghi nhận |
| REMAINDER_CLOSED_APPROVED | Chứng từ lịch sử có 7 U đã được nguồn xác nhận đóng | Thành phần lượng đóng còn lại |

Đây là nhãn nội bộ của **bộ dữ liệu học tập**, không phải mã trạng thái chuẩn FHIR và không phải hướng dẫn chuyển trạng thái hệ thống cấp phát. Từ “approved” chỉ có nghĩa là bộ đề đã cho bằng chứng nguồn tương ứng; không thể dùng nhãn này để thay thế quy trình phê duyệt thực tế.

Người học chỉ tính trên đúng chứng từ có đủ khóa tham chiếu và bằng chứng đã nêu. Lượng thiếu bằng chứng được trình bày là **chưa đủ dữ liệu**, không tự đặt bằng 0 hoặc gán sang nhóm đã đóng.

### 3.2. Giả định giới hạn

- Bài chỉ có một dòng trừu tượng L1, một phiên bản v1 và một đơn vị U. Không có chuyển đổi đơn vị.
- Không có lô hàng, tồn kho, thuốc thật, liều dùng, phương thức sử dụng hay quy tắc thay thế.
- Không có thuế, chiết khấu, phụ phí hoặc chênh lệch làm tròn.
- Mức định giá giả lập là 25.000 đồng/U; đây là hệ số của bài toán phí, không phải giá thuốc.
- Bảng phân bổ đã phê duyệt ALLOC-SIM-v1 quy định người bệnh chịu 40%, bên chi trả B chịu 60%. Không diễn giải tỷ lệ này thành chính sách bảo hiểm.
- Bên B là một bên thanh toán mô phỏng. Có khoản phải thu từ B không đồng nghĩa quyền lợi bảo hiểm thật đã được chấp nhận.
- Chỉ dùng khoản thu hoặc hoàn có bằng chứng xác nhận thành công trong bảng tiền.
- Các mốc T0, T1, T2, T3 là thứ tự tương đối của dữ liệu giả lập, không phải lịch hẹn hoặc thời gian thực hiện chuyên môn.

Không đưa thêm giả định về điều trị để giải thích tại sao có phần còn lại. Lý do chuyên môn nằm ngoài dữ liệu và ngoài mục tiêu học tập.

## 4. Bộ dữ liệu thực hành chính

### 4.1. Bản chụp nền

| Thuộc tính | Giá trị |
|---|---|
| Bộ đối soát | RECON-SIM-012 |
| Khóa liên kết | PT-SIM-012 / ENC-SIM-012 |
| Đối tượng nguồn | RQ-SIM-012/v1 |
| Dòng | L1 |
| Đơn vị trừu tượng | U |
| Lượng nền đã phê duyệt | 12 U |
| Bằng chứng nền | BASE-SIM-012 |
| Trạng thái nguồn nền | BASE_APPROVED |
| Tài khoản phí | ACC-SIM-012 |
| Phiên bản phân bổ | ALLOC-SIM-v1 |
| Đơn giá mô phỏng | 25.000 đồng/U |

AP-SIM-012 chỉ dùng để minh họa ranh giới lịch hẹn. Bảng lượng và tiền không lấy AP-SIM-012 làm khóa định danh chính.

### 4.2. Nhật ký chứng từ lịch sử nhận được

| Thứ tự nhận | Nguồn | event_id | Đối tượng/dòng | Nhãn đã phê duyệt | Lượng U | Bằng chứng |
|---|---|---|---|---|---:|---|
| T1 | SRC-SIM-A | EV-SIM-010 | RQ-SIM-012/v1/L1 | PART_RECORDED_APPROVED | 5 | APPR-SIM-010 |
| T2 | SRC-SIM-A | EV-SIM-020 | RQ-SIM-012/v1/L1 | REMAINDER_CLOSED_APPROVED | 7 | APPR-SIM-020 |
| T3 | SRC-SIM-A | EV-SIM-010 | RQ-SIM-012/v1/L1 | PART_RECORDED_APPROVED | 5 | APPR-SIM-010 |

Dòng T3 có cùng khóa nguồn, cùng event_id và cùng toàn bộ nội dung với T1. Bộ đề xác nhận đây là bản truyền lại của **cùng một sự kiện nghiệp vụ**, không phải một chứng từ độc lập.

Giữ cả ba dòng nhận trong bằng chứng tiếp nhận. Bảng tổng hợp nghiệp vụ chỉ đóng góp lượng một lần cho EV-SIM-010. Quy tắc này dành riêng cho dữ liệu sự kiện nghiệp vụ của bài; không dùng để xóa những bản ghi audit hợp lệ do các hệ thống khác nhau cùng tạo.

### 4.3. Chứng từ phí đã có trong dữ liệu

| Mã chứng từ | Loại dữ kiện lịch sử | Tổng đồng | Người bệnh | Bên B | Tham chiếu |
|---|---|---:|---:|---:|---|
| CHG-SIM-001 | Giá trị nền đã ghi nhận | 300.000 | 120.000 | 180.000 | BASE-SIM-012, ALLOC-SIM-v1 |
| ADJ-SIM-001 | Điều chỉnh giảm đã phê duyệt | -175.000 | -70.000 | -105.000 | EV-SIM-020, CHG-SIM-001, APPR-FIN-001 |

ADJ-SIM-001 là dữ kiện đã có và đã phê duyệt của bài, không phải yêu cầu người học tạo điều chỉnh. Không xóa CHG-SIM-001 hoặc ghi đè 300.000 thành 125.000 rồi bỏ mất lịch sử.

### 4.4. Bằng chứng tiền thực tế mô phỏng

| Mã giao dịch | Bên liên quan | Loại | Số tiền đồng | Trạng thái được cung cấp | Bằng chứng |
|---|---|---|---:|---|---|
| PAY-SIM-A | Người bệnh | Thu | 120.000 | Thành công | RECEIPT-SIM-A |
| PAY-SIM-B | Bên B | Thu | 60.000 | Thành công | RECEIPT-SIM-B |
| REF-SIM-A | Người bệnh | Hoàn | 70.000 | Thành công | REFCONF-SIM-A |

Không có giao dịch tiền nào khác trong ca chính. Đặc biệt, không được xem phần giảm trách nhiệm 105.000 đồng của B là 105.000 đồng tiền hoàn cho B.

## 5. Cách đọc và đối soát bộ chứng cứ

Đây là trình tự phân tích báo cáo, không phải trình tự vận hành cấp phát:

1. **Xác định phạm vi:** Ghi rõ bộ đối soát, phiên bản nguồn, dòng L1, đơn vị U và điểm chốt dữ liệu sau T3.
2. **Kiểm tra liên kết:** Đối chiếu các khóa trên chứng từ với bản chụp nền. Nếu sai phiên bản, đưa vào ngoại lệ trước khi tính.
3. **Nhận diện truyền lại:** Tách ba lượt nhận thành hai sự kiện nghiệp vụ duy nhất, đồng thời giữ bằng chứng lượt nhận T3.
4. **Tổng hợp lượng:** Tính riêng lượng đã ghi nhận, lượng đóng còn lại và chênh lệch chưa giải thích.
5. **Đối soát phí:** Đọc cả giá trị nền lẫn điều chỉnh được phê duyệt. Phân bổ theo đúng ALLOC-SIM-v1.
6. **Đối soát tiền:** So khoản thu, hoàn thành công với trách nhiệm cuối của từng bên.
7. **Kết luận theo từng lớp:** Không gộp “lượng khớp”, “phí khớp” và “tiền khớp” thành một nhãn đã xong.

Sơ đồ dưới đây chỉ mô tả luồng đọc bằng chứng:

```mermaid
flowchart TD
    A["Bản chụp nền và chứng từ lịch sử chỉ đọc"] --> B["Kiểm tra khóa và phiên bản"]
    B --> C{"Đủ bằng chứng phù hợp?"}
    C -->|Không| X["Báo cáo ngoại lệ, không suy trạng thái"]
    C -->|Có| D["Nhận diện sự kiện truyền lại"]
    D --> E["Bảng lượng U"]
    D --> F["Bảng phí và điều chỉnh"]
    F --> G["Đối chiếu thu, hoàn và còn phải thu"]
    E --> H["Kết luận đối soát theo từng lớp"]
    G --> H
```

### 5.1. Phương trình lượng

Với phạm vi đã khóa:

```text
Q_nền = Q_đã_ghi_nhận + Q_đóng_còn_lại + Q_chưa_giải_thích

12 = 5 + 7 + 0  (U)
```

Trong ca này, hai nhóm 5 U và 7 U đã được bộ đề xác nhận không chồng lấn. Nếu dữ liệu khác không có xác nhận đó, phương trình cân không đủ để chứng minh các phần không trùng nhau.

Ba điểm cần diễn giải đúng:

- Q_chưa_giải_thích bằng 0 chỉ nói bộ dữ liệu đủ lượng trong phạm vi bài.
- Q_đóng_còn_lại bằng 7 không làm Q_đã_ghi_nhận trở về 0.
- Tổng lượng của mọi lượt nhận bằng 17 không phải tổng lượng nghiệp vụ; lượt truyền lại không tạo thêm 5 U.

Không tự tính “phần cần cấp tiếp” và không dùng chênh lệch để phát sinh bất kỳ hành động cấp phát nào.

### 5.2. Phương trình giá trị và trách nhiệm

```text
Giá trị nền         = 12 × 25.000 = 300.000 đồng
Giảm đã phê duyệt   =  7 × 25.000 = 175.000 đồng
Giá trị cuối        = 300.000 - 175.000 = 125.000 đồng

Người bệnh chịu cuối = 125.000 × 40% = 50.000 đồng
Bên B chịu cuối      = 125.000 × 60% = 75.000 đồng
```

Phép nhân 7 × 25.000 dùng để kiểm chứng ADJ-SIM-001 đã được cung cấp. Nó không trao quyền tạo bút toán điều chỉnh hoặc quyết định hoàn tiền.

| Bên chịu phí | Trách nhiệm nền | Điều chỉnh đã có | Trách nhiệm cuối |
|---|---:|---:|---:|
| Người bệnh | 120.000 | -70.000 | 50.000 |
| Bên B | 180.000 | -105.000 | 75.000 |
| Tổng | 300.000 | -175.000 | 125.000 |

Phần điều chỉnh của một bên không tự chuyển sang bên còn lại. Không áp dụng tỷ lệ hoặc biểu phí mới cho dữ liệu lịch sử khi chưa có chứng cứ phiên bản phù hợp.

### 5.3. Phương trình tiền

Trong ca chính không có trả thừa còn treo hoặc khoản bù trừ khác:

```text
Tiền thu ròng từng bên = Thu thành công - Hoàn thành công
Còn phải thu từng bên  = Trách nhiệm cuối - Tiền thu ròng

Người bệnh: thu ròng = 120.000 - 70.000 = 50.000
            còn phải thu = 50.000 - 50.000 = 0

Bên B:      thu ròng = 60.000 - 0 = 60.000
            còn phải thu = 75.000 - 60.000 = 15.000

Tổng tiền thu ròng = 120.000 + 60.000 - 70.000 = 110.000
125.000 = 110.000 + 15.000
```

“Còn phải thu 15.000 đồng từ B” là kết quả đối soát phí mô phỏng. Nó không phải hướng dẫn đòi tiền người bệnh, không phải cam kết bên bảo hiểm thật sẽ thanh toán và không có nghĩa toàn tài khoản đã tất toán.

Nếu công thức cho ra số âm trong ca khác, trình bày là **chênh lệch thu vượt trách nhiệm** cần phân loại. Không ép số âm thành 0 hoặc tự kết luận tiền đã được hoàn.

## 6. Sản phẩm mẫu: báo cáo đối soát đầu-cuối

**Bối cảnh và đầu vào:** Người phân tích được giao bản chụp RECON-SIM-012 ở mục 4 để lập báo cáo chỉ đọc sau T3. Nguồn đã cung cấp bằng chứng phê duyệt cho các chứng từ lượng và phí; các khoản tiền có xác nhận như bảng 4.4. Đầu ra gồm bảng lượng, bảng tiền theo từng bên, kết luận và danh sách giới hạn, không phát sinh lệnh nghiệp vụ.

### 6.1. Các điểm đối chiếu trong ca mẫu

1. Có bao nhiêu lượt nhận và bao nhiêu sự kiện nghiệp vụ duy nhất? Vì sao không cộng đủ ba dòng lượng?
2. Điền bảng gồm lượng nền, lượng đã ghi nhận, lượng đóng còn lại và lượng chưa giải thích.
3. Chứng từ EV-SIM-020 có làm mất hiệu lực EV-SIM-010 không? Cần giữ những tham chiếu nào để truy nguyên?
4. Điền trách nhiệm cuối, thực thu, thực hoàn và còn phải thu của từng bên.
5. Vì sao không thể gọi 175.000 đồng là “tổng tiền đã hoàn”?
6. Với dữ liệu đã cho, có thể kết luận lượng đã khớp và tiền đã tất toán hay không?
7. Báo cáo cho người bệnh và báo cáo cho bên B nên khác nhau ở những trường nào?
8. Nếu chỉ thấy một nhãn màn hình “đã đóng” nhưng không có EV-SIM-020, kết luận nào phải để ngỏ?

Không trả lời bằng thao tác sửa đơn, cấp phần còn thiếu, thay thuốc hoặc hủy sử dụng. Đầu ra chỉ là bảng đối chiếu và nhận định về chứng cứ.

### 6.2. Bảng lượng hoàn chỉnh

| Chỉ tiêu | Kết quả | Căn cứ |
|---|---:|---|
| Lượt nhận | 3 | T1, T2, T3 |
| Sự kiện nghiệp vụ duy nhất | 2 | EV-SIM-010 và EV-SIM-020 |
| Lượng nền | 12 U | BASE-SIM-012 |
| Lượng đã ghi nhận | 5 U | EV-SIM-010, chỉ đóng góp một lần |
| Lượng đóng còn lại | 7 U | EV-SIM-020 |
| Lượng chưa giải thích | 0 U | 12 - 5 - 7 |

Giữ EV-SIM-010 cùng bằng chứng APPR-SIM-010. EV-SIM-020 tham chiếu phần còn lại của RQ-SIM-012/v1/L1; nó không phải bằng chứng đảo ngược 5 U trước đó. Không có chứng từ nào trong bài cho phép xóa lịch sử này.

### 6.3. Bảng tiền hoàn chỉnh

| Bên | Trách nhiệm cuối | Thu thành công | Hoàn thành công | Thu ròng | Còn phải thu |
|---|---:|---:|---:|---:|---:|
| Người bệnh | 50.000 | 120.000 | 70.000 | 50.000 | 0 |
| Bên B | 75.000 | 60.000 | 0 | 60.000 | 15.000 |
| Tổng | 125.000 | 180.000 | 70.000 | 110.000 | 15.000 |

175.000 đồng là **giảm giá trị ghi nhận** theo chứng từ ADJ-SIM-001. Tiền hoàn thành công chỉ là 70.000 đồng. 105.000 đồng giảm trách nhiệm B chủ yếu làm giảm số phải thu so với nền; nó không có bằng chứng chi tiền cho B.

### 6.4. Kết luận và nhánh thiếu chứng cứ

> Tại điểm chốt sau T3, RECON-SIM-012 đối soát RQ-SIM-012/v1/L1 có 12 U nền, gồm 5 U đã ghi nhận và 7 U có chứng từ đóng phần còn lại đã phê duyệt. Một lượt truyền lại không được cộng thêm lượng. Giá trị cuối 125.000 đồng gồm người bệnh chịu 50.000 đồng và B chịu 75.000 đồng. Tiền thu ròng 110.000 đồng; còn phải thu B 15.000 đồng. Lượng và phí trong phạm vi đã cho khớp chứng cứ; tài khoản chưa tất toán. Báo cáo không kết luận về việc sử dụng thuốc hoặc kết quả chuyên môn.

Nếu thiếu EV-SIM-020, không thể xác nhận 7 U thuộc nhóm đã đóng dù nhãn màn hình ghi “đã đóng”. Có thể trình bày phần chênh lệch 7 U chưa được giải thích bằng chứng trong bộ đối soát, không suy ra cần thực hiện thêm nghiệp vụ.

### 6.5. Điểm phân tích thiết kế và tiêu chí nghiệm thu

- **Khóa phạm vi theo RQ-SIM-012/v1/L1, không theo người bệnh:** Cùng PT-SIM-012 có thể có nhiều ngữ cảnh hành chính, nên khóa quá rộng dễ cộng nhầm chứng từ. Báo cáo luôn mang cả phiên bản và đơn vị U.
- **Giữ lớp tiếp nhận riêng lớp tổng hợp:** Ba lượt nhận được giữ để truy nguyên, nhưng EV-SIM-010 chỉ đóng góp một lần. Khi nội dung cùng khóa khác nhau, phải báo xung đột thay vì áp dụng quy tắc truyền lại.
- **Tách lượng, phí và tiền:** EV-SIM-020 chỉ là bằng chứng đóng 7 U; ADJ-SIM-001 mới là bằng chứng giảm giá trị. REFCONF-SIM-A mới hỗ trợ kết luận tiền hoàn đã thành công, nên không dùng một loại chứng cứ để xác nhận cả ba lớp.
- **Báo cáo theo bên và quyền xem:** Số phải thu 15.000 đồng thuộc B không được chuyển sang người bệnh. Mỗi bản xuất chỉ chứa dữ kiện thuộc phạm vi chia sẻ đã cho phép.

| Mã | Given: dữ kiện có sẵn | When: phép kiểm tra chỉ đọc | Then: kết quả báo cáo phải đạt |
|---|---|---|---|
| AC-01 | T1 và T3 cùng nguồn, cùng mã, cùng phiên bản/dòng và toàn bộ nội dung | Tổng hợp lượt nhận và sự kiện | 3 lượt nhận, 2 sự kiện duy nhất; EV-SIM-010 chỉ đóng góp 5 U một lần |
| AC-02 | Bản chụp 12 U; hai nhóm 5 U và 7 U được xác nhận không chồng lấn | Đối chiếu lượng | 12 = 5 + 7 + 0; giữ cả hai chứng từ và mã phê duyệt, không xóa lịch sử 5 U |
| AC-03 | CHG-SIM-001, ADJ-SIM-001 và ALLOC-SIM-v1 đầy đủ | Đối chiếu phí theo bên | Giá trị cuối 125.000 đồng; người bệnh chịu 50.000 đồng, B chịu 75.000 đồng |
| AC-04 | Chỉ các giao dịch thành công trong bảng 4.4 | Đối chiếu tiền | Thu ròng 110.000 đồng; còn phải thu riêng B 15.000 đồng; không gắn nhãn tất toán |
| AC-05 | Không có EV-SIM-020 dù màn hình ghi đã đóng | Rà chứng cứ lượng | Không xác nhận nhóm đóng 7 U; nêu thiếu chứng cứ và giữ nguyên đầu vào, không suy hành động cần thực hiện |
| AC-06 | Đại diện B có phạm vi xem phần trách nhiệm của B | Rà bản xuất dành cho B | Chỉ hiển thị phần B và tham chiếu tối thiểu được phép, không đính kèm toàn hồ sơ hoặc toàn bộ nhật ký nội bộ |

## 7. Ngoại lệ cần thể hiện trong báo cáo

| Dấu hiệu | Sai lệch nếu bỏ qua | Cách thể hiện trong kết quả chỉ đọc |
|---|---|---|
| Cùng event_id, nội dung giống hệt | Đếm hai lần cùng lượng | Một đóng góp nghiệp vụ, nhiều lượt nhận có truy nguyên |
| Cùng event_id, nội dung khác nhau | Tự chọn một sự thật không có căn cứ | Gắn ngoại lệ xung đột, chưa chốt chỉ tiêu liên quan |
| Sai phiên bản RQ-SIM-012 | Cộng nhầm lịch sử giữa các bản | Tách nhóm sai tham chiếu; không sửa khóa |
| Không cùng đơn vị U | Cộng lượng không so sánh được | Không tổng hợp lượng khác đơn vị |
| Tổng lượng vượt nền | Có thể chồng lấn hoặc sai tham chiếu | Nêu phần chênh lệch, không tự giảm một dòng |
| Có chứng từ đóng nhưng thiếu điều chỉnh phí | Báo nhầm tài khoản đã giảm phí | Tách kết luận lượng khỏi kết luận phí |
| Hoàn ở trạng thái chờ | Báo nhầm tiền đã ra khỏi tài khoản | Tách chờ hoàn và hoàn thành công |
| Có khoản điều chỉnh nhưng thiếu bên chịu | Phân bổ giảm nhầm người bệnh hoặc B | Không tự chia lại; ghi thiếu dữ liệu phân bổ |
| Màn hình ghi “đã đóng”, không có chứng cứ nguồn | Tin nhãn tổng hợp thay vì dữ liệu gốc | Để mở phần kết luận liên quan |
| Nghi hồ sơ trùng hoặc liên kết sai lượt khám | Đối soát sang đối tượng khác | Nêu ngoại lệ định danh, không tự gộp hồ sơ |

Nếu nguồn có bản sửa chứng từ, báo cáo cần chỉ rõ phiên bản cũ, phiên bản mới và quan hệ thay thế đã được cung cấp. Không đổi giá trị gốc mà không còn cách truy lại. Quy tắc này nói về bằng chứng và phiên bản chứng từ, không hướng dẫn sửa kết quả chuyên môn.

## 8. Quyền truy cập và trách nhiệm xem xét

Trong bài, không vai trò nào có quyền thực hiện cấp phát hoặc thay đổi đơn thông qua báo cáo. Quyền dưới đây chỉ là quyền xem dữ liệu đối soát mô phỏng:

| Vai trò mô phỏng | Nội dung được xem theo nhiệm vụ | Giới hạn |
|---|---|---|
| Người phân tích đối soát | Khóa đã khử định danh, phiên bản, lượng U, tham chiếu chứng từ và tổng phí | Không cần tên, chẩn đoán hoặc nội dung đơn thật |
| Người rà soát chứng cứ nguồn | Mã phê duyệt, quan hệ phiên bản và thông tin nguồn trong phạm vi được cấp | Không suy quyền sửa dữ liệu từ quyền xem |
| Người đối soát viện phí | Dòng phí, phân bổ, khoản thu/hoàn, chênh lệch và liên kết chứng cứ tối thiểu | Không cần dữ liệu chuyên môn ngoài mục đích |
| Người bệnh trong báo cáo dành riêng | Phần trách nhiệm, thu, hoàn và chênh lệch liên quan đến mình | Không xem dữ liệu người bệnh khác hoặc toàn bộ nhật ký nội bộ |
| Đại diện B trong báo cáo dành riêng | Phần trách nhiệm của B và bằng chứng thuộc phạm vi chia sẻ đã cho phép | Không mặc định được xem toàn hồ sơ hoặc toàn bộ giao dịch người bệnh |

Báo cáo cho người bệnh có thể hiển thị 50.000 đồng trách nhiệm cuối, 120.000 đồng đã thu và 70.000 đồng hoàn thành công. Báo cáo B tập trung vào 75.000 đồng trách nhiệm cuối, 60.000 đồng đã thanh toán và 15.000 đồng còn phải thu. Việc chia sẻ phải theo phạm vi được cho phép trong hệ thống, không dựa riêng vào việc hai bên cùng có mặt trên tài khoản phí.

Nhật ký truy cập cần phân biệt **ai đã xem báo cáo** với **nguồn nào đã tạo hoặc xác nhận chứng từ**. Một lần xem dữ liệu không phải phê duyệt thay đổi phí. Chỉ tổng hợp được số đúng cũng chưa chứng minh người xem có quyền đọc dữ liệu gốc.

## 9. Mẫu đầu ra đối soát

Một bản kết quả đủ dùng cho ca này nên có các mục sau:

| Nhóm | Nội dung cần có |
|---|---|
| Phạm vi | RECON-SIM-012; RQ-SIM-012/v1/L1; U; sau T3 |
| Chứng cứ lượng | BASE-SIM-012; EV-SIM-010; EV-SIM-020; mã phê duyệt tương ứng |
| Truyền lại | T3 là lượt nhận lại cùng nội dung EV-SIM-010 |
| Kết quả lượng | 12 U nền = 5 U đã ghi nhận + 7 U đóng còn lại |
| Chứng cứ phí | CHG-SIM-001; ADJ-SIM-001; APPR-FIN-001; ALLOC-SIM-v1 |
| Kết quả phí | 125.000 đồng; người bệnh 50.000; B 75.000 |
| Chứng cứ tiền | PAY-SIM-A; PAY-SIM-B; REF-SIM-A và các bằng chứng thành công |
| Kết quả tiền | Thu ròng 110.000; còn phải thu B 15.000 |
| Ngoại lệ | Không có ngoại lệ chưa giải thích trong dữ liệu ca chính; vẫn nêu tài khoản chưa tất toán |
| Giới hạn kết luận | Không kết luận về sử dụng thuốc, kết quả chuyên môn hoặc quyền lợi bảo hiểm thực tế |

Người đọc phải lần ngược được một con số tổng hợp về chứng từ, phiên bản và bên chịu tương ứng. Không đưa dữ liệu định danh hoặc nội dung chuyên môn không cần thiết vào báo cáo chỉ để làm báo cáo có vẻ đầy đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng cả T1, T2, T3 thành 17 U | Nhầm lượt nhận với sự kiện nghiệp vụ, khiến lượng vượt nền 5 U | Giữ ba lượt nhận trong chứng cứ; bảng nghiệp vụ chỉ cộng EV-SIM-010 và EV-SIM-020 một lần mỗi mã sau khi xác nhận nội dung đồng nhất |
| Chọn bản nhận sau khi cùng mã có nội dung 5 U và 6 U | Dùng thứ tự nhận thay bằng chứng phiên bản, có thể chốt nhầm dữ liệu | Ghi ngoại lệ xung đột cùng khóa; để chỉ tiêu bị ảnh hưởng chưa chốt, không tự chọn giá trị làm cân tổng |
| Gọi 175.000 đồng giảm phí là 175.000 đồng đã hoàn | Nhầm điều chỉnh trách nhiệm với dòng tiền, làm sai báo cáo thanh toán | Tách cột điều chỉnh -175.000 đồng khỏi hoàn thành công 70.000 đồng và tham chiếu riêng ADJ-SIM-001 / REFCONF-SIM-A |
| Tính khoản hoàn chờ xác nhận vào tiền đã ra | Bỏ qua trạng thái nguồn của giao dịch, khiến thu ròng bị giảm sớm | Chỉ trừ hoàn thành công; giữ khoản chờ ở cột riêng và ghi chênh lệch thu vượt trách nhiệm nếu có |
| Bù khoản thu vượt của người bệnh cho số B còn phải thu | Chỉ nhìn số tổng tài khoản, che sai lệch từng bên | Lập một dòng mỗi bên; hiển thị đồng thời chênh lệch thu vượt người bệnh và còn phải thu B, không tự tạo bù trừ |
| Ghi đè giá trị nền 300.000 đồng bằng 125.000 đồng | Muốn đơn giản hóa sổ đọc nhưng làm mất dấu điều chỉnh | Giữ nền 300.000, điều chỉnh -175.000 và giá trị cuối 125.000 thành ba trường có tham chiếu phiên bản |
| Kết luận tất toán chỉ vì 12 = 5 + 7 hoặc gửi toàn hồ sơ cho B | Nhầm kết luận lượng với kết luận tiền, và nhầm trách nhiệm chi trả với quyền xem | Kết luận riêng ba lớp; ca chính còn phải thu B 15.000 đồng. Rà bản xuất theo quyền đã cho phép, chỉ giữ trường tối thiểu cho người nhận |

## Bài thực hành

Bốn bài dưới đây là **bốn bộ dữ liệu độc lập**. Không cộng số liệu giữa các bài hoặc vào ca chính. Chỉ tạo bảng đối chiếu, danh sách ngoại lệ và kết luận chỉ đọc; mọi trạng thái phê duyệt là dữ kiện lịch sử đã cung cấp, không phải nhiệm vụ thực hiện đơn hoặc giao dịch.

### Bài 1. Tách lượt nhận khỏi sự kiện trong VAR-0

**Đầu vào:** VAR-0 có đối tượng trừu tượng RQ-V0/v1/L1, đơn vị U, nền đã phê duyệt 8 U. Nguồn SRC-V0 cung cấp EV-V0-01 về 3 U đã ghi nhận và EV-V0-02 về 5 U đóng còn lại; cả hai có bằng chứng phê duyệt tương ứng APPR-V0-01, APPR-V0-02. Hai nhóm đã được xác nhận không chồng lấn. Ba lượt nhận lần lượt là EV-V0-01, EV-V0-02, EV-V0-01; lượt thứ ba giống hệt lượt thứ nhất về mọi nội dung. Không có dữ liệu phí hoặc tiền.

**Đầu ra:** Lập bảng số lượt nhận, số sự kiện duy nhất, lượng nền / đã ghi nhận / đóng còn lại / chưa giải thích; nêu cách giữ dấu lượt truyền lại và một kết luận không thể đưa ra từ bộ dữ liệu này.

### Bài 2. Có xác nhận lượng nhưng thiếu chứng từ phí trong VAR-A

**Đầu vào:** Bộ dữ liệu độc lập VAR-A có cùng các giá trị số như mục 4, nhưng **không cung cấp ADJ-SIM-001 và APPR-FIN-001**. Các dữ kiện lượng và bằng chứng thu, hoàn vẫn có. Đây là bản chụp riêng, không phải cập nhật của ca chính.

**Đầu ra:** Lập bảng ba lớp lượng / phí / tiền với cột đã đủ chứng cứ và cột chưa thể khẳng định; tính giá trị kỳ vọng theo giả định học tập và thu ròng có xác nhận. Viết một câu phân biệt giá trị tính được với giá trị đã được sổ phí xác nhận, không tự tạo chứng từ bù.

### Bài 3. Chưa có xác nhận hoàn thành công trong VAR-B

**Đầu vào:** Bộ dữ liệu độc lập VAR-B giống ca chính về lượng và phí. Riêng REF-SIM-A có trạng thái **chờ xác nhận**, không có REFCONF-SIM-A. Không có khoản hoàn thành công nào khác, không có khoản bù trừ đã được cung cấp.

**Đầu ra:** Lập bảng theo từng bên gồm trách nhiệm cuối, thu thành công, hoàn thành công, chờ hoàn, thu ròng, còn phải thu và chênh lệch thu vượt trách nhiệm. Kiểm tra phương trình tiền có tách thu vượt; không gộp hai bên thành một số dư để che sai lệch.

### Bài 4. Thiết kế kết luận cho xung đột chứng cứ trong VAR-C

**Đầu vào:** Bộ dữ liệu độc lập VAR-C có bản chụp nền 12 U và EV-SIM-020 là 7 U. Có hai bản nhận cùng nguồn SRC-SIM-A, cùng event_id EV-SIM-010, cùng phiên bản/dòng nhưng một bản ghi 5 U, bản kia ghi 6 U; không có bằng chứng sửa phiên bản. Các dữ kiện phí và tiền được cung cấp riêng giống ca chính, không có chứng từ liên kết để giải quyết xung đột lượng này.

**Đầu ra:** Thiết kế một dòng sổ ngoại lệ có khóa, hai giá trị, chỉ tiêu bị ảnh hưởng, chứng cứ còn thiếu và giới hạn kết luận. Viết hai tiêu chí Given–When–Then cho quy tắc truyền lại và quy tắc xung đột; giải thích vì sao không chọn một giá trị chỉ để cân tổng. Không phát lệnh sửa nguồn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có 3 lượt nhận nhưng 2 sự kiện duy nhất. Bảng lượng: nền 8 U, đã ghi nhận 3 U, đóng còn lại 5 U, chưa giải thích 0 U; 8 = 3 + 5 + 0. Giữ cả ba lượt nhận làm chứng cứ, tham chiếu lượt thứ ba tới cùng EV-V0-01 nhưng không cộng thêm 3 U. Không kết luận về tất toán hoặc số tiền đã hoàn vì VAR-0 không có chứng từ phí và tiền.

**Bài 2.** Lượng 12 = 5 + 7 vẫn khớp với chứng cứ lượng. Giá trị kỳ vọng theo hệ số của đề là 125.000 đồng, nhưng thiếu ADJ-SIM-001 và APPR-FIN-001 nên chưa khẳng định sổ phí đã giảm từ 300.000 đồng xuống mức đó. Thu ròng có xác nhận vẫn là 120.000 + 60.000 - 70.000 = 110.000 đồng. Chưa đủ bộ chứng cứ để xác nhận bảng phí và công nợ cuối, dù phép tính kỳ vọng có thể thực hiện được. Báo cáo ghi thiếu liên kết điều chỉnh tài chính, không tự tạo bút toán.

**Bài 3.** Hoàn chờ xác nhận không được tính là hoàn thành công:

| Bên | Trách nhiệm cuối | Thu thành công | Hoàn thành công | Chờ hoàn | Thu ròng | Còn phải thu | Thu vượt trách nhiệm |
|---|---:|---:|---:|---:|---:|---:|---:|
| Người bệnh | 50.000 | 120.000 | 0 | 70.000 | 120.000 | 0 | 70.000 |
| B | 75.000 | 60.000 | 0 | 0 | 60.000 | 15.000 | 0 |
| Tổng | 125.000 | 180.000 | 0 | 70.000 | 180.000 | 15.000 | 70.000 |

Phương trình có tách chênh lệch: 180.000 + 15.000 - 70.000 = 125.000 đồng. Hai cột còn phải thu và thu vượt thể hiện riêng từng bên; không phải ép số âm thành 0 rồi bỏ mất chênh lệch. Không dùng 70.000 đồng đang chờ xác nhận để báo đã hoàn, hoặc lấy phần thu vượt người bệnh để che 15.000 đồng B còn phải thu.

**Bài 4.** Dòng ngoại lệ có thể ghi: SRC-SIM-A / EV-SIM-010 / RQ-SIM-012/v1/L1; hai giá trị 5 U và 6 U; chỉ tiêu lượng đã ghi nhận và lượng chưa giải thích chưa chốt; thiếu chứng cứ phiên bản sửa hoặc xác nhận nguồn giải quyết xung đột. Giữ cả hai bản nhận và đánh dấu bảng lượng bị ảnh hưởng; không chọn 5 vì 5 + 7 cân 12, cũng không chọn 6 vì nhận sau. Phí / tiền chỉ được mô tả theo chứng từ riêng đã có, không dùng chúng làm bằng chứng giải quyết xung đột lượng và không tuyên bố toàn bộ bộ đối soát nhất quán.

- Given hai lượt nhận cùng khóa và toàn bộ nội dung đồng nhất, When tổng hợp đối soát, Then một đóng góp nghiệp vụ và nhiều lượt nhận có truy nguyên.
- Given cùng khóa nhưng nội dung 5 U và 6 U khác nhau mà không có chứng cứ phiên bản sửa, When tổng hợp đối soát, Then ghi ngoại lệ xung đột và để chỉ tiêu lượng liên quan chưa chốt, không tự chọn bản sau.

Các tiêu chí này kiểm tra cách đọc chứng cứ, không tự cấp quyền sửa hoặc thực thi nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Khi hai chứng từ cùng PT-SIM-012 nhưng khác lượt khám hoặc phiên bản yêu cầu, có thể cộng chung chỉ vì cùng người bệnh không? Vì sao?
2. Vì sao phương trình tổng lượng cân bằng chưa đủ để chứng minh hai nhóm lượng không chồng lấn?
3. Một bản ghi nguồn gốc phiên bản và một nhật ký ai đã xem báo cáo khác nhau ở điểm nào?
4. Đóng phần còn lại có tự chứng minh chứng từ 5 U trước đó bị đảo ngược hoặc dữ liệu kết quả chuyên môn đã thay đổi không?
5. Cột chênh lệch âm trong phép tính trách nhiệm trừ thu ròng gợi ý điều gì cần trình bày, thay vì tự kết luận đã hoàn?
6. Đại diện một bên chịu phí có mặc nhiên được nhận toàn hồ sơ và nhật ký nội bộ không? Quy tắc nào áp dụng khi chọn trường cho bản xuất?
7. Tại sao việc dùng U trừu tượng và báo cáo chỉ đọc vẫn cần được ghi rõ trong sản phẩm học tập này?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không. Người bệnh chỉ là một liên kết hành chính; phạm vi còn phải khớp đối tượng nguồn, phiên bản, dòng và đơn vị. Cộng theo người bệnh dễ gộp các ngữ cảnh nghiệp vụ khác nhau.
2. Hai nhóm có thể vừa trùng nhau vừa bỏ sót phần khác mà tổng vẫn cân. Vì vậy ca chính cần cả xác nhận không chồng lấn của nguồn, không chỉ phép cộng 5 + 7 = 12.
3. Nguồn gốc phiên bản nói dữ liệu được tạo hoặc sửa trong bối cảnh nào, liên quan nguồn và chủ thể nào; nhật ký truy cập nói về sự kiện xem hoặc sử dụng dữ liệu. Một lần xem không phải phê duyệt phiên bản hoặc xác nhận thanh toán.
4. Không. Chứng từ đóng phần còn lại thuộc nhóm 7 U; không có chứng từ đảo ngược 5 U, và kết quả chuyên môn là đối tượng khác không được cung cấp trong bài. Suy sang các đối tượng đó sẽ vượt chứng cứ.
5. Cần nêu chênh lệch thu vượt trách nhiệm và kiểm tra chứng từ liên quan. Số âm của phép trừ không phải xác nhận tiền đã được hoàn, nên không được bỏ chênh lệch hoặc báo một giao dịch chưa có bằng chứng thành công.
6. Không. Chọn dữ kiện tối thiểu theo mục đích, phạm vi được cấp và người nhận; báo cáo B chỉ dùng phần trách nhiệm của B cùng bằng chứng được phép chia sẻ. Cùng chịu phí không tạo quyền xem toàn hồ sơ.
7. Chúng xác định đây là bài kiểm chứng chứng từ giả lập, không mô tả thuốc, liều hoặc thao tác thực hiện đơn. Đầu ra chỉ xác nhận tính nhất quán dữ liệu trong phạm vi bài, không dùng để suy ra quyết định chuyên môn hoặc hành động thực tế.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ mã bộ đối soát, đối tượng nguồn, phiên bản, dòng, đơn vị U và điểm chốt sau T3.
- [ ] Tách hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu và kết quả; không cộng chứng từ chỉ vì cùng người bệnh.
- [ ] Giữ 3 lượt nhận nhưng chỉ 2 sự kiện duy nhất của ca chính; T3 không cộng thêm 5 U.
- [ ] Kiểm tra nội dung đồng nhất trước khi xác định truyền lại; cùng khóa khác nội dung phải có ngoại lệ.
- [ ] Thể hiện 12 = 5 + 7 + 0 U cùng xác nhận hai nhóm không chồng lấn và mã phê duyệt nguồn.
- [ ] Giữ nền 300.000 đồng, điều chỉnh -175.000 đồng và giá trị cuối 125.000 đồng có liên kết truy nguyên.
- [ ] Tách trách nhiệm cuối người bệnh 50.000 đồng và B 75.000 đồng theo ALLOC-SIM-v1.
- [ ] Chỉ trừ hoàn thành công; ca chính hoàn 70.000 đồng, không báo giảm phí 175.000 đồng là tiền đã hoàn.
- [ ] Kiểm tra thu ròng 110.000 đồng, còn phải thu riêng B 15.000 đồng và kết luận chưa tất toán.
- [ ] Giữ các biến thể độc lập; trường hợp chờ hoàn hiển thị riêng chờ / thành công và chênh lệch từng bên, không bù chéo.
- [ ] Bản xuất chỉ có trường phù hợp quyền xem; không đính kèm dữ liệu định danh, nội dung chuyên môn hoặc toàn nhật ký ngoài phạm vi.
- [ ] Kết luận nêu phần thiếu / xung đột chứng cứ nếu có; không phát lệnh cấp phát, sửa đơn, chuyển trạng thái nguồn hoặc giao dịch tiền.

## Ghi nhớ

Kết quả quan trọng của thực hành là chứng minh được **lượng nào thuộc chứng từ nào, phần phí nào thuộc bên nào và số tiền nào thực sự có xác nhận**, trong khi giữ nguyên giới hạn chỉ đọc và lịch sử dữ liệu.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cách hiểu về dữ liệu và dấu vết. Bộ mã, U, tỷ lệ, số tiền và phép đối soát trong bài là mô hình học tập riêng, không phải quy tắc cấp phát hoặc quy tắc thanh toán do FHIR quy định.

- [HL7 FHIR R4 Account](https://hl7.org/fhir/R4/account.html): mô tả tài khoản trong quan hệ với phí và trách nhiệm thanh toán. Phép tính phân bổ, số dư của bài là giả định nội bộ, không phải công thức chuẩn hóa bởi tài nguyên này.
- [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo việc ghi nhận nguồn gốc và hoạt động tạo hoặc sửa một phiên bản dữ liệu. Trong bài, điều này giúp phân biệt chứng từ gốc với chứng cứ của bản điều chỉnh.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký liên quan đến an ninh và truy cập. AuditEvent và Provenance phục vụ các góc nhìn khác nhau; không thay thế chứng từ phí và không tự xác nhận tiền thu/hoàn.

