# Phân biệt dự kiến chi phí, phát sinh phải thu và tiền thực thu

> **Trọng tâm bài học:** Tách dự kiến theo phiên bản, phát sinh phải thu theo căn cứ đã xác nhận và tiền nhận/hoàn theo trạng thái giao dịch để giải thích chênh lệch viện phí. **Nguyên tắc cốt lõi:** Chỉ tiền đã phân bổ đúng dòng phí và đúng bên chịu phí mới làm giảm số còn phải thu; hủy dịch vụ hoặc duyệt hoàn không tự chứng minh tiền đã được hoàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại một sự kiện vào lớp dự kiến, phát sinh, nhận/hoàn tiền hoặc phân bổ mà không đồng nhất các lớp này.
2. Tính và đối chiếu G, A, R, C, U tại cùng thời điểm chốt, cho toàn lượt và riêng từng bên chịu phí.
3. Lập bảng sự kiện đầu-cuối cho ca nhận trước, ghi phí, thu một phần và hủy dịch vụ đã thu tiền, giữ đủ liên kết đảo/điều chỉnh.
4. Kiểm chứng các nhánh thông báo lặp, hồ sơ trùng và kết quả điều chỉnh không tự nhân đôi phí hoặc tiền nhận.
5. Thiết kế nhãn màn hình và tiêu chí nghiệm thu phân biệt tiền dư, công nợ bảo hiểm, yêu cầu hoàn và hoàn đã xác nhận trong phạm vi truy cập được giao.

## 1. Một lượt khám có thể có ba con số đều đúng

Trên màn hình vận hành của một cơ sở y tế, các giá trị sau có thể xuất hiện đồng thời:

- Dự kiến chi phí: 2.400 đơn vị tiền giả lập.
- Phát sinh phải thu thuần đã ghi nhận: 1.600 đơn vị.
- Tiền đã thực thu sau hoàn: 1.400 đơn vị.
- Còn phải thu: 200 đơn vị.

Đây không nhất thiết là sai lệch. Dự kiến mô tả một phương án dịch vụ tại một phiên bản nhất định; phát sinh phải thu phản ánh các khoản đã được ghi nhận theo quy tắc nghiệp vụ; tiền thực thu phản ánh những giao dịch nhận tiền đã được xác nhận. Còn phải thu là một số dư khác, không phải tên gọi thay thế cho cả ba đại lượng.

Điều BA cần làm rõ không chỉ là “tổng tiền bằng bao nhiêu”, mà là:

1. Con số này thuộc lớp dự kiến, phát sinh hay thu tiền?
2. Tính đến thời điểm nào, theo phiên bản nào?
3. Thuộc lượt khám, dịch vụ và bên chịu phí nào?
4. Đã xác nhận hay còn chờ xử lý?
5. Có thể truy ngược đến sự kiện làm thay đổi số tiền không?

**Phạm vi bài học:** phân tích nghiệp vụ viện phí, không trình bày kỹ thuật BA cơ bản. Toàn bộ mã đối tượng, tình huống, mức tiền và phân bổ bảo hiểm dưới đây đều giả lập. “Đơn vị tiền giả lập”, viết tắt là **ĐV**, không biểu thị bảng giá, thuế, mức hưởng hay nghĩa vụ thanh toán có thật. Bài không hướng dẫn chuyển tiền, không sử dụng hồ sơ thật, không đưa ra tư vấn kế toán pháp định, pháp lý, chẩn đoán hoặc điều trị.

## 2. Thống nhất nghĩa trước khi thiết kế trường “tổng tiền”

### 2.1. Dự kiến chi phí

Dự kiến chi phí là số tiền tính từ **phương án dịch vụ đang được xem xét**, số lượng dự kiến, phiên bản giá và các giả định về bên chịu phí.

Một bản dự kiến có thể được lập khi mới đặt lịch, trước khi hình thành lượt khám hoặc trước khi đủ căn cứ ghi nhận phát sinh phải thu. Nó phải thể hiện rõ:

- Phạm vi dịch vụ và các khoản chưa nằm trong dự kiến.
- Phiên bản giá được dùng để tính.
- Số lượng, đơn vị tính và quy tắc làm tròn của mô hình.
- Giả định về phần người bệnh và phần bên bảo hiểm chịu.
- Thời điểm lập, thời hạn áp dụng trong quy trình giả lập và trạng thái thay thế.
- Phần nào còn chờ xác nhận.

Dự kiến không tự chứng minh đã sử dụng dịch vụ, không tự tạo khoản nợ và không chứng minh có tiền đã vào quỹ. Đổi phương án dịch vụ có thể tạo bản dự kiến mới, nhưng không được sửa âm thầm bản đã từng được thông báo để làm mất lịch sử so sánh.

Ví dụ: dự kiến E-01-v1 bao gồm dịch vụ A, B, C với tổng 2.400 ĐV. Sau đó C bị hủy và phát sinh còn 1.600 ĐV. E-01-v1 vẫn là ảnh chụp đúng của phương án ban đầu; không cần ép nó bằng số phát sinh cuối cùng.

### 2.2. Phát sinh phải thu

Trong bài này, **phát sinh phải thu** là khoản phí đã được ghi nhận vào bảng theo dõi viện phí của lượt theo một điều kiện nghiệp vụ được phê duyệt trong mô hình giả lập.

Nó trả lời: “Những khoản nào đã được ghi nhận là cần thu, thu từ bên nào, căn cứ vào đâu?”

Cần tách:

- **Phát sinh tăng:** khoản mới được chấp nhận ghi nhận.
- **Điều chỉnh giảm:** khoản giảm có lý do, căn cứ và phê duyệt.
- **Phát sinh phải thu thuần:** tổng tăng trừ tổng giảm.
- **Còn phải thu:** phần phát sinh thuần chưa được tiền đã phân bổ bù trừ.

Phát sinh phải thu thuần không trở về 0 chỉ vì đã thu đủ tiền. Một khoản 600 ĐV đã được thanh toán đủ vẫn có phát sinh 600 ĐV, nhưng còn phải thu bằng 0.

Điều kiện ghi nhận không được BA tự suy ra từ một nút “hoàn tất”. Cần xác định rõ loại dịch vụ nào ghi nhận sau xác nhận thực hiện, loại nào có cơ chế ghi nhận trước trong quy trình giả lập và ai được phê duyệt điều đó. **Có lịch hẹn hoặc có chỉ định không mặc nhiên đồng nghĩa đã có khoản phải thu.**

Thuật ngữ ở đây phục vụ mô hình nghiệp vụ học tập, không xác lập thời điểm ghi nhận doanh thu hoặc nghĩa vụ theo chuẩn kế toán, quy định thuế hay hợp đồng thực tế.

### 2.3. Tiền thực thu

Tiền thực thu là số tiền có giao dịch nhận tiền **đã được xác nhận thành công theo bằng chứng được chấp nhận trong mô hình**.

Cần phân biệt các nhãn sau:

| Nhãn | Có được cộng vào thực thu đã xác nhận không? |
|---|---|
| Số tiền dự định thu | Không |
| Yêu cầu thu vừa tạo | Không |
| Giao dịch đang chờ kết quả | Không |
| Thông báo bên bảo hiểm dự kiến chi trả | Không |
| Giao dịch nhận tiền đã xác nhận | Có |
| Giao dịch thất bại hoặc bị hủy trước xác nhận | Không |
| Yêu cầu hoàn mới được duyệt | Chưa làm giảm thực thu sau hoàn |
| Giao dịch hoàn đã xác nhận | Làm giảm thực thu sau hoàn |

Để tránh nhãn “thực thu” mơ hồ, màn hình nên tách:

- Tổng nhận tiền đã xác nhận.
- Tổng hoàn tiền đã xác nhận.
- Tiền thực thu sau hoàn bằng chênh lệch hai số trên.

Một lượt có thể đã nhận tiền tạm ứng trước khi có phát sinh. Ngược lại, lượt đã phát sinh viện phí có thể chưa nhận đồng nào. Tiền thực thu không tự cho biết dịch vụ đã thực hiện, khoản phí đã được chấp nhận hay toàn bộ công nợ đã hết.

### 2.4. Phân bổ tiền: mắt xích không được bỏ qua

Nhận tiền và dùng khoản tiền đó để thanh toán một khoản phải thu là hai sự kiện khác nhau.

Ví dụ, người bệnh giả lập nộp trước 1.500 ĐV, nhưng phần phí đã xác nhận người bệnh chịu mới là 1.300 ĐV:

- Đã nhận: 1.500 ĐV.
- Đã phân bổ vào khoản phải thu của người bệnh: 1.300 ĐV.
- Còn tiền chưa phân bổ: 200 ĐV.

Không tự phân bổ 200 ĐV sang phần bảo hiểm còn nợ để làm màn hình hiện “đã thu đủ”. Người gửi tiền và bên có trách nhiệm chịu phí cần được ghi thành hai vai trò riêng. Trả thay chỉ được phản ánh khi có căn cứ và phê duyệt theo quy tắc giả lập.

## 3. Không đồng nhất hồ sơ người bệnh với tài khoản viện phí

Một người có thể có nhiều lịch hẹn, nhiều lượt và nhiều khoản phí. BA phải xác định đúng mức hạt dữ liệu:

| Đối tượng | Câu hỏi đối tượng trả lời | Không được tự suy ra |
|---|---|---|
| Hồ sơ người bệnh | Đối tượng định danh nào đang được tham chiếu? | Mỗi hồ sơ chỉ có một khoản viện phí |
| Lịch hẹn | Có lịch dự kiến cho thời gian, địa điểm, nguồn lực nào? | Đã tiếp nhận, đã thực hiện hoặc đã phải thu |
| Lượt khám | Đợt tương tác vận hành nào đang diễn ra? | Mọi chỉ định đều đã hoàn thành |
| Chỉ định dịch vụ | Dịch vụ nào đã được yêu cầu, thuộc lượt nào? | Dịch vụ đã thực hiện hoặc tiền đã thu |
| Kết quả | Đầu ra nào thuộc chỉ định, ở phiên bản nào? | Có kết quả là thu đủ hoặc sửa kết quả là thu thêm |
| Bản dự kiến | Phương án dịch vụ nào từng được định giá? | Đây là khoản công nợ đã xác nhận |
| Dòng phát sinh phải thu | Khoản phí nào đã được ghi nhận và bên nào chịu? | Đã có giao dịch nhận tiền |
| Giao dịch nhận/hoàn | Dòng tiền xác nhận nào thuộc phạm vi theo dõi? | Đã phân bổ đúng dòng phí |
| Phân bổ/đảo phân bổ | Khoản tiền nào đang bù cho khoản phí nào? | Mọi khoản tiền đều đã được dùng hết |

Trong các ví dụ sau:

- HS-G01: hồ sơ người bệnh giả lập.
- LH-G01: lịch hẹn.
- LK-G01: lượt khám.
- CD-A, CD-B, CD-C: ba chỉ định dịch vụ ký hiệu, không mô tả nội dung lâm sàng.
- TK-G01: phạm vi theo dõi viện phí của lượt.
- NB-G01: bên người bệnh chịu phí.
- BH-G01: bên bảo hiểm giả lập chịu phí.

Mã hồ sơ và mã tài khoản viện phí không được dùng thay nhau. Nếu hai hồ sơ trùng được hợp nhất sau rà soát và phê duyệt thủ công, các khoản phí vẫn phải giữ mã gốc, liên kết lượt gốc, giao dịch gốc và dấu vết chuyển tham chiếu. Hợp nhất định danh không phải sự kiện thu tiền và không phải lý do cộng các khoản tiền một lần nữa.

## 4. Ba dòng sự kiện độc lập nhưng liên kết được

```mermaid
flowchart TD
    L["Lịch hẹn và phương án dịch vụ"] --> E["Dự kiến theo phiên bản E-v1 và E-v2"]
    L --> V["Tiếp nhận và lượt khám"]
    V --> O["Chỉ định và sự kiện thực hiện"]
    O --> Q{"Đủ điều kiện ghi nhận phí?"}
    Q -->|Chưa| H["Theo dõi chờ, chưa tăng phải thu"]
    Q -->|Có| G["Ghi nhận phát sinh phải thu"]
    M["Nhận tiền đã xác nhận"] --> U["Tiền chưa phân bổ"]
    U --> A["Phân bổ vào khoản phải thu phù hợp"]
    G --> A
    A --> R["Tính số dư còn phải thu theo từng bên"]
    X["Điều chỉnh giảm được duyệt"] --> G
    X --> B["Đảo phân bổ liên quan nếu có"]
    B --> U
    U --> F["Hoàn đã xác nhận khi đủ căn cứ"]
```

Sơ đồ không quy định mọi dịch vụ phải tuân theo cùng một mốc ghi nhận. Nó cho thấy các sự kiện cần được tách:

1. Tạo hoặc thay thế dự kiến.
2. Ghi nhận hoặc điều chỉnh phát sinh.
3. Xác nhận nhận tiền.
4. Phân bổ hoặc đảo phân bổ.
5. Xác nhận hoàn tiền.

Hủy dịch vụ đã thu tiền thường tác động đến nhiều dòng sự kiện, không phải một phép đổi trạng thái chung. “Dịch vụ đã hủy”, “phí đã điều chỉnh” và “tiền đã hoàn” phải có thể mang trạng thái khác nhau trong giai đoạn xử lý.

## 5. Bộ công thức kiểm tra của mô hình giả lập

Các công thức sau chỉ dùng cho một phạm vi TK-G01 biệt lập, cùng ĐV, không có chuyển tiền giữa tài khoản, không xóa nợ và không có loại bù trừ khác ngoài các sự kiện đã nêu.

Ký hiệu tại cùng một thời điểm chốt:

| Ký hiệu | Nội dung |
|---|---|
| E | Tổng dự kiến của một phiên bản được chỉ định rõ |
| G | Phát sinh phải thu thuần = phát sinh tăng − điều chỉnh giảm |
| A | Tiền đã phân bổ thuần = tổng phân bổ − tổng đảo phân bổ |
| R | Còn phải thu |
| C | Tiền thực thu sau hoàn = nhận đã xác nhận − hoàn đã xác nhận |
| U | Tiền nhận chưa phân bổ còn được giữ trong phạm vi theo dõi |

Quan hệ kiểm tra:

```text
R = G - A
C = A + U

G = tổng phần chịu phí đã xác nhận của từng bên
R_của_mỗi_bên = G_của_bên_đó - A_của_bên_đó

E không phải số hạng để cộng vào G hoặc C.
```

Điều kiện của ví dụ là 0 ≤ A ≤ G, U ≥ 0 và phân bổ không vượt số tiền còn sẵn để phân bổ. Nếu điều chỉnh làm phát sinh tiền dư, trước hết phải đảo phần phân bổ liên quan để tiền trở về U; không để R âm rồi coi đó là cách duy nhất biểu diễn tiền chờ hoàn.

**Không dùng công thức rút gọn R = G − C khi có tiền chưa phân bổ.** Ví dụ G = 2.400, C = 1.900 nhưng A = 1.700, U = 200 thì R = 700, không phải 500. Có 200 ĐV đang giữ chưa phân bổ không đồng nghĩa bên còn nợ đã thanh toán thêm 200 ĐV.

Không gọi G là doanh thu hay C là lợi nhuận. Hai khái niệm đó nằm ngoài mô hình nghiệp vụ của bài.

Nếu phạm vi thực tế có thêm loại điều chỉnh, chuyển khoản nội bộ hoặc xóa nợ, người phân tích phải mô tả riêng sự kiện và công thức mở rộng, không âm thầm ép mọi trường hợp vào công thức trên.

## 6. Ví dụ hoàn chỉnh: dự kiến, nhận trước, ghi phí, thu một phần và hủy sau thu

### 6.1. Giả định được công bố trước

Ca giả lập chỉ có TK-G01 và hai bên chịu phí NB-G01, BH-G01. Không có thuế, phí giao dịch, lãi, chiết khấu hoặc số dư đầu kỳ. Số lượng mỗi dịch vụ là 1; toàn bộ phép tính bằng số nguyên ĐV, không phát sinh làm tròn.

Bản dự kiến E-01-v1 có ba dịch vụ:

| Dịch vụ ký hiệu | Dự kiến | NB dự kiến chịu | BH dự kiến chịu |
|---|---:|---:|---:|
| A | 600 | 600 | 0 |
| B | 1.000 | 400 | 600 |
| C | 800 | 300 | 500 |
| **Tổng** | **2.400** | **1.300** | **1.100** |

Ở giai đoạn dự kiến, hai cột phân bổ là giả định, chưa phải xác nhận chi trả. Đến mốc ghi phí của ca, kịch bản **giả định đã có đủ căn cứ nội bộ** xác nhận đúng cơ cấu NB/BH trong bảng. Không suy rộng các tỷ lệ này thành mức hưởng bảo hiểm thật.

A và B đã có sự kiện vận hành đủ điều kiện ghi phí. Riêng C chưa thực hiện nhưng thuộc cơ chế ghi nhận phí trước đã được phê duyệt riêng trong mô hình giả lập. C sẽ được hủy sau khi một phần tiền người bệnh đã phân bổ vào nó. Đây là điều kiện của bài tập, không phải quy định áp dụng chung cho cơ sở y tế.

### 6.2. Diễn biến theo sự kiện

| Mốc | Sự kiện | E-v1 | G | A | R | C | U |
|---|---|---:|---:|---:|---:|---:|---:|
| T0 | Lập dự kiến E-01-v1 | 2.400 | 0 | 0 | 0 | 0 | 0 |
| T1 | Xác nhận nhận trước từ NB 1.500 | 2.400 | 0 | 0 | 0 | 1.500 | 1.500 |
| T2 | Ghi phí A/B/C tổng 2.400; phân bổ tiền NB 1.300 | 2.400 | 2.400 | 1.300 | 1.100 | 1.500 | 200 |
| T3 | Xác nhận nhận từ BH 400; phân bổ hết vào B | 2.400 | 2.400 | 1.700 | 700 | 1.900 | 200 |
| T4 | Duyệt hủy C, điều chỉnh giảm 800, đảo phân bổ NB 300 của C | 2.400 | 1.600 | 1.400 | 200 | 1.900 | 500 |
| T5 | Duyệt yêu cầu hoàn NB 500, chưa xác nhận hoàn | 2.400 | 1.600 | 1.400 | 200 | 1.900 | 500 |
| T6 | Xác nhận hoàn NB 500 | 2.400 | 1.600 | 1.400 | 200 | 1.400 | 0 |

T2 gộp hai sự kiện để bảng dễ đọc; trong dữ liệu phải vẫn có bản ghi ghi phí riêng và bản ghi phân bổ riêng. T4 cũng cần liên kết các bản ghi điều chỉnh giảm và đảo phân bổ, tránh chỉ xử lý được một nửa rồi công bố số dư là đã chốt.

Tại T1, khoản nhận trước không phải bằng chứng đã có dịch vụ phát sinh. Tại T3, người bệnh có tiền dư 200 nhưng bảo hiểm vẫn còn phải trả 700. Không bù chéo tự động giữa hai bên.

### 6.3. Kiểm tra T3 theo từng bên

| Bên chịu phí | Phát sinh G | Đã phân bổ A | Còn phải thu R | Tiền chưa phân bổ U |
|---|---:|---:|---:|---:|
| NB-G01 | 1.300 | 1.300 | 0 | 200 |
| BH-G01 | 1.100 | 400 | 700 | 0 |
| **Tổng** | **2.400** | **1.700** | **700** | **200** |

Tiền BH 400 được gắn với phần BH chịu của B, không phải C. Vì vậy hủy C không phải hoàn tiền cho BH trong ca này. Phải xem **phân bổ thực tế**, không dùng tỷ lệ tổng tiền đã thu để đoán phần cần hoàn.

### 6.4. T4 thay đổi gì khi hủy C?

Dòng C có 800 ĐV gồm NB chịu 300 và BH chịu 500. Trước hủy:

- 300 của NB đã được thanh toán bằng tiền nhận trước.
- 500 của BH chưa được thanh toán.
- NB còn 200 tiền dư độc lập với dòng C.

Sau khi hủy được phê duyệt:

1. Ghi điều chỉnh giảm C: 800, gồm giảm phần NB 300 và phần BH 500.
2. Đảo phân bổ 300 từ tiền NB từng gắn vào C.
3. Tiền NB chưa phân bổ tăng từ 200 lên 500.
4. Phần BH còn phải thu giảm 500, từ 700 xuống 200.
5. Chưa có dòng tiền hoàn nên C vẫn bằng 1.900.

Không xóa dòng C cũ, phiếu nhận tiền cũ hoặc lịch sử phân bổ cũ. Trạng thái hiện hành được tính từ chuỗi sự kiện có liên kết.

### 6.5. Chốt sau T6

| Bên chịu phí | Phát sinh còn hiệu lực | Tiền thực thu sau hoàn | Đã phân bổ | Còn phải thu | Chưa phân bổ |
|---|---:|---:|---:|---:|---:|
| NB-G01 | 1.000 | 1.000 | 1.000 | 0 | 0 |
| BH-G01 | 600 | 400 | 400 | 200 | 0 |
| **Tổng** | **1.600** | **1.400** | **1.400** | **200** | **0** |

Kiểm tra:

```text
Phát sinh thuần = 2.400 - 800 = 1.600
Nhận đã xác nhận = 1.500 + 400 = 1.900
Hoàn đã xác nhận = 500
Thực thu sau hoàn = 1.900 - 500 = 1.400
Còn phải thu = 1.600 - 1.400 = 200
```

Dòng cuối chỉ được dùng phép trừ G − C vì U đã bằng 0 và không có loại bù trừ khác. Nhãn kết thúc đúng là **người bệnh đã đủ; bảo hiểm còn phải thu 200**, không phải “lượt đã thanh toán đủ”.

### 6.6. Sản phẩm thiết kế và lý do lựa chọn

Bộ đầu ra của ca gồm bảng diễn biến T0–T6, bảng phân chia trách nhiệm sau T6 và các quy tắc nghiệm thu dưới đây. Để truy nguyên bảng tổng, sổ sự kiện giả lập cần giữ các tham chiếu tối thiểu sau; đây là mô tả học tập, không phải lệnh thực hiện giao dịch:

| Bản ghi giả lập | Nội dung và liên kết phải giữ |
|---|---|
| E-01-v1 | Bản dự kiến 2.400 ĐV; gắn LH-G01/LK-G01 và ba dòng A/B/C; không bị ghi đè khi hủy C |
| PH-A, PH-B, PH-C | Ba dòng phát sinh 600/1.000/800; gắn CD-A/CD-B/CD-C, căn cứ ghi phí và cơ cấu NB/BH đã xác nhận |
| NH-NB-01, NH-BH-01 | Hai khoản nhận đã xác nhận 1.500 từ NB và 400 từ BH; mỗi mã duy nhất trong nguồn xác nhận giả lập |
| PB-NB-A/B/C, PB-BH-B | Phân bổ NB 600/400/300 vào A/B/C; BH 400 vào B; mỗi bản ghi dẫn về khoản nhận và dòng phát sinh tương ứng |
| DC-C-01, DP-NB-C-01 | Giảm PH-C 800 theo quyết định hủy; đảo đúng PB-NB-C 300, không đảo khoản BH 400 của B |
| YC-HOAN-01, HOAN-NB-01 | Yêu cầu hoàn 500 gồm 200 tiền dư từ trước và 300 được giải phóng khi hủy; chỉ bản hoàn đã xác nhận mới làm giảm C và U |

Các điểm phân tích quyết định:

1. **Giữ dự kiến như một phiên bản riêng** để giải thích vì sao E-v1 = 2.400 trong khi G cuối ca = 1.600. Nếu thay E-v1 bằng số cuối ca, người kiểm tra mất căn cứ đối chiếu phương án đã từng thông báo.
2. **Phân bổ tới dòng phí và bên chịu phí** để biết 400 BH thuộc B, không thuộc C. Nhờ đó việc hủy C giảm công nợ BH 500 nhưng không suy ra phải hoàn tiền BH.
3. **Liên kết điều chỉnh với đảo phân bổ** để giải phóng đúng 300 NB của C và tránh R âm. Số dư chỉ được công bố đã chốt khi nhóm xử lý T4 hoàn tất nhất quán.
4. **Tách phê duyệt hoàn khỏi xác nhận hoàn**, đồng thời giữ 500 trong U nhưng đánh dấu đang giữ ở T5. Cách này tránh vừa phân bổ lại vừa hoàn cùng một khoản, và không báo sai đã hoàn khi mới duyệt.

### 6.7. Tiêu chí nghiệm thu và nhánh ngoại lệ

| Mã | Given: dữ kiện trước | When: sự kiện | Then: đầu ra kiểm chứng |
|---|---|---|---|
| AC-01 | Chỉ có E-01-v1 = 2.400 | Xem tóm tắt tại T0 | G = A = R = C = U = 0; màn hình ghi rõ dự kiến, không ghi đã phải thu |
| AC-02 | T3 có G = 2.400, A = 1.700, C = 1.900, U = 200 | Nhóm điều chỉnh C và đảo phân bổ được hoàn tất tại T4 | G = 1.600, A = 1.400, R = 200 thuộc BH; C = 1.900, U = 500 thuộc tiền NB; truy ngược được DC-C-01 và DP-NB-C-01 |
| AC-03 | YC-HOAN-01 được duyệt, 500 được giữ trong U | Chưa có xác nhận HOAN-NB-01 thành công | C vẫn 1.900, U vẫn 500; số sẵn để phân bổ từ khoản này bằng 0; nhãn là chờ xác nhận hoàn |
| AC-04 | T5 chưa hoàn tiền | Có xác nhận hoàn hợp lệ 500 đúng yêu cầu | C = 1.400, U = 0, R = 200 BH; liên kết bản hoàn tới yêu cầu và khoản nhận nguồn được giữ |
| AC-05 | HOAN-NB-01 đã xác nhận và được tính một lần | Nhận lại cùng mã nguồn, mã giao dịch, số tiền và trạng thái | Không giảm C/U lần nữa; lưu dấu thông báo lặp phục vụ kiểm tra |

**Nhánh ngoại lệ độc lập từ T5:** nếu phản hồi hoàn là thất bại hoặc chưa xác định, không tính đó là khoản hoàn đã xác nhận. C = 1.900, U = 500, R = 200; khoản giữ không tự được giải phóng khi chưa có kết luận theo quy trình giả lập. Người có quyền kiểm tra đối chiếu trạng thái và bằng chứng tối thiểu, không tạo yêu cầu hoàn mới chỉ vì chậm phản hồi. Nếu cùng mã giao dịch nhưng thông báo khác số tiền, chuyển kiểm tra xung đột thay vì ghi đè hoặc cộng/trừ tiếp. Nhánh này không cộng vào T6 của luồng thành công.

## 7. Những tình huống làm ba lớp số tiền lệch nhau hợp lệ

### 7.1. Đặt trùng lịch nhưng chưa tiếp nhận

Hai lịch LH-G01 và LH-G02 được phát hiện trùng. Cơ sở xác minh và hủy một lịch theo quy trình vận hành.

- Có thể có hai bản dự kiến cho hai phương án, nhưng không được cộng cả hai thành viện phí của một lượt.
- Hủy lịch không tự xóa giao dịch nhận trước.
- Nếu chưa có phí được ghi nhận, G vẫn bằng 0.
- Nếu có nhận trước, khoản tiền còn nằm ở U cho đến khi có quyết định phân bổ hoặc hoàn hợp lệ.
- Nếu đã tạo trùng một dòng phí do sự kiện bị gửi lặp, phải xử lý như sai sót ghi nhận với liên kết đảo/điều chỉnh, không che bằng cách xóa lịch.

Khóa chống ghi trùng nên gắn với sự kiện phát sinh và mã dòng nguồn, không chỉ mã người bệnh, vì một người có thể có nhiều dịch vụ hợp lệ.

### 7.2. Phát hiện hai hồ sơ của cùng một người

Chỉ hợp nhất sau khi người có thẩm quyền xác minh, phê duyệt và lưu vết. Trước khi chốt hợp nhất, đối chiếu:

- Lượt nào thực sự khác nhau và lượt nào là bản ghi trùng.
- Dòng phí nào có chung sự kiện nguồn.
- Giao dịch nhận tiền nào đã xác nhận và mã đối soát nào là duy nhất.
- Phân bổ nào cần giữ nguyên, điều chỉnh hoặc chuyển tham chiếu có phê duyệt.

Không cộng bản tổng hợp trước hợp nhất với bản tổng hợp sau hợp nhất. Một giao dịch nhận 1.500 ĐV vẫn chỉ đóng góp 1.500 ĐV dù giao dịch xuất hiện trong lịch sử của hai mã hồ sơ.

### 7.3. Điều chỉnh kết quả có lưu phiên bản

Kết quả KQ-G01-v2 thay thế v1 phải giữ liên kết đến cùng chỉ định phù hợp, lý do sửa và người xác nhận theo quy trình. Chỉ riêng việc có phiên bản kết quả mới:

- Không tự phát sinh thêm phí.
- Không tự hủy phí cũ.
- Không tự đổi bên chịu phí.
- Không tự đánh dấu đã hoàn tiền.

Nếu có quyết định nghiệp vụ riêng làm thay đổi khoản phí, phải tạo sự kiện tài chính riêng, dẫn chiếu quyết định đó và giữ lịch sử liên quan. Nhân viên viện phí không cần xem nội dung kết quả ngoài phần định danh/trạng thái tối thiểu phục vụ nhiệm vụ.

### 7.4. Bên bảo hiểm thay đổi kết quả xác nhận trách nhiệm

Dự kiến bảo hiểm chịu, trách nhiệm đã xác nhận và tiền bảo hiểm đã chuyển là ba thông tin khác nhau.

Nếu một phần đang tranh chấp hoặc chờ xác minh, phải thể hiện riêng phần đó. Không tự chuyển khoản bảo hiểm chưa trả sang người bệnh chỉ để hết công nợ bảo hiểm. Mọi thay đổi bên chịu phí trong mô hình phải có căn cứ, phê duyệt, phiên bản trước/sau và thông tin cần thông báo trong phạm vi được phép.

Chuyển trách nhiệm chịu phí không làm tiền thực thu tăng hoặc giảm. Nếu cơ cấu mới khiến một bên đã trả dư, phải xử lý phân bổ lại/tiền dư bằng sự kiện được phê duyệt, không sửa số tiền giao dịch gốc.

### 7.5. Thông báo nhận tiền bị gửi lại

Cùng mã giao dịch xác nhận được gửi hai lần không được tạo hai khoản thu.

Quy tắc nghiệp vụ cần xác định:

- Mã duy nhất có phạm vi theo nguồn nào.
- Cách nhận diện thông báo lặp.
- Trường hợp mã trùng nhưng số tiền hoặc trạng thái khác nhau phải chuyển kiểm tra.
- Cách xử lý thông báo đến muộn mà không làm mất thứ tự hiệu lực.

Không cộng tiền chỉ vì xuất hiện hai dòng thông báo. Chỉ cộng các giao dịch nghiệp vụ duy nhất đã được xác nhận trong phạm vi chốt.

## 8. Dữ liệu tối thiểu để giải thích mọi chênh lệch

Không cần một trường “tong_tien” dùng cho tất cả. Có thể mô tả các nhóm thông tin sau ở mức nghiệp vụ:

| Nhóm | Dữ liệu cần truy nguyên |
|---|---|
| Dự kiến | Mã/phiên bản, lượt hoặc lịch liên quan, dòng dịch vụ, số lượng, đơn vị, phiên bản giá, giả định bên chịu phí, tổng, trạng thái và bản thay thế |
| Phát sinh | Mã dòng, sự kiện nguồn, chỉ định, lượt, khoản tăng/giảm, bên chịu phí, căn cứ, phiên bản quy tắc, người và thời điểm phê duyệt |
| Nhận/hoàn tiền | Mã giao dịch duy nhất theo nguồn, bên gửi/nhận trong mô hình, số tiền, ĐV, trạng thái xác nhận, thời điểm hiệu lực, bằng chứng đối chiếu tối thiểu |
| Phân bổ | Mã giao dịch tiền nguồn, mã dòng phải thu, bên chịu phí, số phân bổ, số đảo, sự kiện trước bị đảo, người phê duyệt |
| Điều chỉnh | Lý do, bản ghi gốc, quyết định liên quan, trước/sau, người tạo và người duyệt |
| Truy vết | Thời điểm sự kiện có hiệu lực, thời điểm hệ thống tiếp nhận, chủ thể thao tác, phạm vi truy cập, liên kết lịch sử |

Hai thời điểm cần phân biệt:

- **Thời điểm hiệu lực nghiệp vụ:** sự kiện được tính vào kỳ theo dõi nào trong mô hình.
- **Thời điểm ghi nhận trên hệ thống:** hệ thống biết về sự kiện khi nào.

Nếu sự kiện đến muộn, báo cáo đã công bố phải có cách nhận biết phiên bản điều chỉnh. Không lặng lẽ sửa số cũ rồi khiến người xem không giải thích được vì sao bản hôm trước khác bản hôm nay.

Các tên trường và trạng thái trong bài là mô hình giảng dạy, không phải cấu trúc FHIR bắt buộc hay một hệ thống sổ kế toán hoàn chỉnh.

## 9. Phân quyền theo đúng nhiệm vụ viện phí

| Vai trò giả lập | Có thể thực hiện | Không mặc nhiên được làm |
|---|---|---|
| Tiếp nhận | Xem dự kiến được phép công bố; liên kết đúng hồ sơ, lịch và lượt | Xác nhận tiền đã thu, tự đổi bên chịu phí |
| Bộ phận dịch vụ | Cập nhật sự kiện thực hiện/hủy trong phạm vi được giao | Sửa giao dịch thu hoặc xóa công nợ |
| Nhân viên viện phí | Lập bảng phát sinh từ căn cứ hợp lệ; xem số dư cần xử lý | Tự duyệt mọi điều chỉnh do chính mình lập |
| Nhân viên thu | Ghi nhận trạng thái giao dịch và phân bổ trong quyền được cấp | Sửa lịch sử giá, sửa kết quả hoặc tự xóa dòng phí |
| Đối chiếu bảo hiểm | Theo dõi phần BH dự kiến, đã xác nhận, đã nhận, còn phải thu | Xem nội dung kết quả không cần cho nhiệm vụ; tự đẩy nợ sang NB |
| Người phê duyệt | Duyệt điều chỉnh/hoàn trong hạn mức giả lập | Thay người tạo sự kiện gốc hoặc xóa lịch sử |
| Người kiểm tra | Xem chuỗi sự kiện, đối chiếu và nhật ký theo phạm vi | Thực hiện nhận/hoàn tiền chỉ vì được quyền xem |

Quyền sửa dự kiến không phải quyền sửa phát sinh. Quyền duyệt hoàn không phải bằng chứng đã hoàn thành giao dịch hoàn. Quyền xem số tiền không mặc nhiên cho phép xem toàn bộ hồ sơ người bệnh.

Báo cáo xuất ra cần giới hạn đúng lượt, bên chịu phí và giai đoạn người nhận được phép xem. Dùng định danh giả lập khi kiểm thử; không lấy hồ sơ thật để minh họa.

## 10. Thiết kế màn hình để không tạo hiểu nhầm

Một màn hình tóm tắt TK-G01 nên hiển thị các ô riêng:

1. Dự kiến đang xem: 2.400 ĐV, E-01-v1, đã có dịch vụ bị hủy sau dự kiến.
2. Phát sinh phải thu thuần: 1.600 ĐV.
3. Nhận đã xác nhận: 1.900 ĐV.
4. Hoàn đã xác nhận: 500 ĐV.
5. Thực thu sau hoàn: 1.400 ĐV.
6. Tiền chưa phân bổ: 0 ĐV.
7. Còn phải thu: 200 ĐV, toàn bộ thuộc BH-G01.

Kèm bảng chi tiết theo bên chịu phí và đường dẫn truy ngược đến dòng dịch vụ/sự kiện. Nhãn “đã thanh toán” cần chỉ rõ thanh toán cái gì:

- Một dòng dịch vụ.
- Phần người bệnh chịu.
- Phần bảo hiểm chịu.
- Toàn tài khoản viện phí.

Các trạng thái cảnh báo hữu ích gồm “dự kiến chưa xác nhận bên chịu phí”, “nhận tiền chờ xác nhận”, “tiền dư chưa phân bổ”, “đã duyệt hoàn nhưng chưa hoàn” và “chưa hoàn tất đối chiếu”. Không gộp chúng thành một trạng thái “xong”.

Nếu chọn khoảng thời gian báo cáo, phải nói rõ đang xem **biến động trong kỳ** hay **số dư tại thời điểm chốt**. Tổng tiền nhận trong ngày không thể so trực tiếp với tổng phát sinh lũy kế của lượt để kết luận thiếu hoặc thừa.

## 11. Quy tắc nghiệm thu nghiệp vụ tiêu biểu

| Tình huống | Kết quả mong đợi trong mô hình |
|---|---|
| Chỉ tạo dự kiến 2.400, chưa có sự kiện khác | E = 2.400; G = A = R = C = U = 0 |
| Nhận trước 1.500, chưa ghi phí | C = U = 1.500; G = A = R = 0 |
| Thông báo giao dịch nhận tiền còn chờ | Chưa tăng C; hiển thị riêng trạng thái chờ |
| Nhận tiền đã xác nhận được gửi lặp cùng định danh | Chỉ một giao dịch góp vào C |
| T3 của ca xuyên suốt | G = 2.400; A = 1.700; R = 700; C = 1.900; U = 200 |
| Hủy C được duyệt tại T4 | Giảm G 800; đảo A 300; R còn 200; U tăng lên 500; C chưa đổi |
| Chỉ duyệt yêu cầu hoàn 500 | Chưa giảm C và U; khoản 500 có thể bị giữ để tránh phân bổ/hoàn lần nữa |
| Hoàn 500 đã xác nhận | C giảm 500; U giảm 500; R vẫn 200 |
| Sửa phiên bản kết quả, chưa có quyết định đổi phí | E/G/A/R/C/U không tự thay đổi |
| Hợp nhất hai mã hồ sơ sau phê duyệt | Không nhân đôi khoản thu hoặc dòng phải thu; truy vết được mã trước/sau |

Khi khoản tiền đã được giữ cho yêu cầu hoàn, đó vẫn là một phần của U cho đến lúc hoàn được xác nhận; cần thêm thuộc tính “đang giữ” để chặn dùng hai lần. “Sẵn để phân bổ” có thể nhỏ hơn U.

Đối với một nhóm sự kiện liên quan như T4, kết quả phục vụ người dùng phải nhất quán. Nếu hệ thống chưa hoàn tất điều chỉnh và đảo phân bổ, hiển thị đang xử lý/chờ đối chiếu thay vì công bố số dư là đã chốt.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chép tổng dự kiến thành số phải thu | Nhầm phương án với phát sinh đã có căn cứ; dịch vụ chưa thực hiện hoặc phần chịu phí chưa xác nhận cũng bị coi là nợ | Liên kết dự kiến với phát sinh nhưng giữ riêng phiên bản. E-v1 = 2.400 không ngăn G cuối ca chỉ còn 1.600 sau hủy C |
| Cộng số BH đã chấp nhận vào tiền thực thu | Nhầm xác nhận trách nhiệm với giao dịch nhận tiền; báo cáo báo đã nhận dù chưa có bằng chứng | Tách phần BH dự kiến, đã xác nhận chịu, đã nhận tiền, đã phân bổ và còn phải thu. T3: BH chịu 1.100, mới nhận và phân bổ 400, còn 700 |
| Dùng tiền nhận trước để tăng phát sinh hoặc gọi đó là doanh thu | Nhầm dòng tiền với phí dịch vụ và khái niệm kế toán ngoài phạm vi bài; báo sai phí khi chưa có dịch vụ đủ căn cứ | Tại T1 chỉ tăng C và U lên 1.500; G = A = R = 0. Không suy ra doanh thu từ các ký hiệu của mô hình này |
| Hủy dịch vụ hoặc duyệt hoàn là lập tức giảm thực thu | Bỏ qua phần chưa trả, phân bổ nhiều bên và trạng thái giao dịch; hệ thống ghi đã hoàn khi tiền chưa được xác nhận hoàn | Giảm phí, đảo phân bổ đúng dòng, xác định tiền dư rồi xử lý yêu cầu hoàn riêng. T5: C vẫn 1.900; chỉ T6 mới giảm còn 1.400 |
| Chỉ khớp tổng toàn lượt hoặc dùng R = G − C mọi lúc | Không thấy tiền dư NB đang bị dùng bù phần BH hoặc tiền của dòng khác; công nợ từng bên bị che | Đối chiếu tổng, từng bên, từng dòng và khoản nhận nguồn. T3 dùng R = G − A = 700, không dùng G − C = 500 |
| Sửa trực tiếp số tổng để báo cáo khớp | Bỏ qua sự kiện gốc và phiên bản trước; không giải thích được chênh lệch giữa hai lần xuất báo cáo | Lập điều chỉnh có lý do, căn cứ, người duyệt và tham chiếu bản gốc; tính lại số tổng từ lịch sử thay vì ghi đè |

## Bài thực hành

Các bài dưới đây độc lập, không cộng vào ca TK-G01 hoặc cộng chéo cho nhau. Tất cả số tiền là ĐV giả lập. Với Bài 1, 2 và 4, không có số dư hay loại bù trừ khác ngoài dữ kiện đã nêu; riêng Bài 3 cố ý không cung cấp đầy đủ số dư để kiểm tra giới hạn kết luận.

### Bài 1. Người bệnh có tiền dư nhưng bảo hiểm còn nợ

Phát sinh thuần 1.000 ĐV gồm NB chịu 400 và BH chịu 600. Khoản nhận từ NB 500 đã xác nhận và phân bổ 400; khoản nhận từ BH 200 đã xác nhận và phân bổ đủ 200. Chưa có hoàn tiền.

**Đầu ra:** lập một bảng G, A, R, C, U cho NB, BH và tổng; giải thích vì sao dùng G − C làm R sẽ sai và đặt nhãn kết thúc đúng cho từng bên.

### Bài 2. Hủy một dòng đã được trả đủ

Một dòng 300 ĐV thuộc phần NB chịu đã có khoản nhận xác nhận và phân bổ đủ 300. Không có dòng khác hoặc số dư khác. Quyết định hủy và điều chỉnh giảm toàn bộ đã được duyệt. Xét tiếp ba mốc: điều chỉnh và đảo phân bổ hoàn tất; yêu cầu hoàn 300 được duyệt và giữ tiền nhưng chưa xác nhận hoàn; khoản hoàn 300 được xác nhận thành công.

**Đầu ra:** lập bảng G, A, R, C, U tại cả ba mốc; chỉ ra bản ghi nào cần liên kết bản gốc và phần nào không còn sẵn để phân bổ ở mốc giữa.

### Bài 3. Hồ sơ trùng và kết quả điều chỉnh

Hai mã hồ sơ được xác minh cùng thuộc một người giả lập. Trong cả hai màn hình có tham chiếu đến cùng mã giao dịch nhận tiền 700 ĐV thuộc cùng nguồn, đã xác nhận một lần. Đề nghị hợp nhất đang chờ người có thẩm quyền phê duyệt. Một kết quả sau đó có phiên bản v2 thay thế v1, không có quyết định điều chỉnh phí. Dữ kiện không cho tổng phát sinh hoặc phân bổ.

**Đầu ra:** viết bốn quy tắc nghiệm thu: trước phê duyệt hợp nhất, sau phê duyệt hợp nhất, khi công bố kết quả v2 và khi nhân viên viện phí xem lịch sử. Nêu tác động tăng/giảm tiền do từng sự kiện; chỉ ra các số dư không thể tính từ dữ kiện hiện có, thay vì tự giả định bằng 0.

### Bài 4. Thiết kế bảng sự kiện và chặn thông báo lặp

TK-D01 là ca mới: dự kiến E-D-v1 = 900, sau đổi phương án có E-D-v2 = 800, chỉ v2 đang áp dụng. Phát sinh duy nhất đủ căn cứ là 800 gồm NB chịu 300 và BH chịu 500. Nhận NB 350 đã xác nhận, phân bổ 300; nhận BH 200 đã xác nhận, phân bổ đủ 200. Không có hoàn. Sau đó xuất hiện ba thông báo: nhận NB 350 có đúng cùng nguồn/mã/số tiền/trạng thái với khoản đã tính; thông báo dự định nhận BH 100 còn chờ; và thông báo cùng nguồn/mã khoản BH 200 nhưng ghi 250, chưa có kết luận xác minh.

**Đầu ra:** lập bảng sự kiện chỉ rõ thông báo nào không tăng C và vì sao; tính bảng số dư theo bên sau khi tiếp nhận thông báo, không ghi đè khoản đã xác nhận; đề xuất bốn nhãn màn hình và ba tiêu chí Given–When–Then về dự kiến, trùng giao dịch và xung đột số tiền.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.**

| Bên | G | A | R | C | U |
|---|---:|---:|---:|---:|---:|
| NB | 400 | 400 | 0 | 500 | 100 |
| BH | 600 | 200 | 400 | 200 | 0 |
| Tổng | 1.000 | 600 | 400 | 700 | 100 |

R = G − A = 400, toàn bộ thuộc BH. G − C = 300 sai vì đã trừ cả 100 tiền NB chưa phân bổ. Nhãn đúng là “NB đã đủ, còn dư 100 chờ xử lý theo căn cứ; BH còn phải thu 400”, không bù chéo tự động để giảm nợ BH.

**Bài 2.**

| Mốc | G | A | R | C | U |
|---|---:|---:|---:|---:|---:|
| Đã giảm phí và đảo phân bổ | 0 | 0 | 0 | 300 | 300 |
| Đã duyệt yêu cầu hoàn, chưa xác nhận hoàn | 0 | 0 | 0 | 300 | 300 |
| Hoàn được xác nhận thành công | 0 | 0 | 0 | 0 | 0 |

Điều chỉnh dẫn tới dòng phí cũ; đảo phân bổ dẫn tới phân bổ và khoản nhận gốc; yêu cầu hoàn và bản hoàn liên kết với nhau cùng khoản nhận nguồn. Ở mốc giữa, U vẫn 300 nhưng đang giữ toàn bộ, nên phần sẵn để phân bổ từ khoản này bằng 0. Phê duyệt chưa chứng minh đã hoàn tiền nên không thể ghi C = 0 sớm.

**Bài 3.**

1. Given đề nghị hợp nhất chưa duyệt, When người dùng xem hồ sơ, Then giữ trạng thái chờ rà soát, không tự hợp nhất hoặc cộng hai tham chiếu 700 thành 1.400. Hai tham chiếu không tạo hai giao dịch nhận độc lập.
2. Given đã có phê duyệt hợp nhất, When chuyển tham chiếu, Then giữ mã trước/sau, người duyệt và các liên kết lượt/phí/giao dịch gốc; khoản nhận 700 chỉ được tính một lần. Hợp nhất không tự tăng hoặc giảm G, A, R, C, U.
3. Given v2 thay thế v1 mà chưa có quyết định đổi phí, When công bố v2, Then giữ quan hệ phiên bản, lý do và người xác nhận, không tự phát sinh hoặc hủy phí, đổi bên chịu phí hay hoàn tiền. Bản thân thay đổi phiên bản không làm đổi các số tiền.
4. Given nhân viên viện phí chỉ được giao đối chiếu, When mở lịch sử, Then chỉ thấy định danh/trạng thái tối thiểu và liên kết được phép, không mặc nhiên thấy nội dung kết quả. Nhật ký truy cập cần giữ theo phạm vi được giao.

Chỉ biết khoản nhận duy nhất 700; không đủ dữ kiện tính G, A, R, U hoặc tổng C toàn tài khoản nếu còn giao dịch chưa được mô tả. Không coi thiếu dữ kiện là số dư bằng 0. Nếu phát hiện phí trùng từ cùng sự kiện nguồn, phải kiểm tra và xử lý riêng có lưu vết.

**Bài 4.**

| Thông báo mới | Xử lý trong bảng sự kiện | Tác động vào C |
|---|---|---:|
| NB 350 lặp đúng khoản đã xác nhận | Giữ một giao dịch nghiệp vụ; ghi dấu tiếp nhận lặp | 0 |
| BH 100 còn chờ | Theo dõi riêng, chưa đủ bằng chứng nhận tiền | 0 |
| BH 250 dùng mã nguồn của khoản 200 | Đưa vào hàng chờ xác minh xung đột; giữ giá trị xác nhận cũ, không ghi đè | 0 |

| Bên | G | A | R | C | U |
|---|---:|---:|---:|---:|---:|
| NB | 300 | 300 | 0 | 350 | 50 |
| BH | 500 | 200 | 300 | 200 | 0 |
| Tổng | 800 | 500 | 300 | 550 | 50 |

Bảng là số dư từ các sự kiện không tranh chấp đã xác nhận; vẫn gắn cảnh báo chưa hoàn tất đối chiếu, không coi vụ xung đột đã được giải quyết. Dự kiến đang áp dụng là 800 của v2, không cộng v1 + v2 thành 1.700. Bốn nhãn có thể là “Dự kiến v2: 800”, “Phát sinh: 800”, “Thực thu sau hoàn: 550, trong đó chưa phân bổ 50” và “Còn phải thu BH: 300, đang chờ xác minh thông báo xung đột”.

Ba tiêu chí mẫu: (1) Given v2 thay v1, When xem dự kiến hiện hành, Then hiển thị 800 và cho tra cứu v1 ở lịch sử, không cộng hai bản; (2) Given NB 350 đã được tính, When cùng thông báo được nhận lại, Then C vẫn 550; (3) Given BH 200 đã xác nhận, When xuất hiện thông báo cùng mã nhưng 250, Then C/A không tự thay đổi, hiển thị xung đột và chỉ người có quyền được xử lý theo căn cứ. Tách các trạng thái này ngăn thông báo hệ thống làm sai số dư nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có thể có tiền đã nhận nhưng chưa có phát sinh phải thu?
2. Vì sao xác nhận bên bảo hiểm chịu một khoản không đủ để ghi tăng C?
3. Điều kiện nào trong mô hình cho phép dùng R = G − C thay cho R = G − A?
4. Tại sao duyệt yêu cầu hoàn có thể làm số sẵn để phân bổ giảm nhưng C và U chưa giảm?
5. Vì sao phải kiểm tra từng bên chịu phí ngay cả khi tổng tiền nhận bằng tổng phát sinh?
6. Nếu sự kiện điều chỉnh đến muộn sau khi đã xuất báo cáo, cần giữ hai loại thời điểm nào và người xem phải nhận biết điều gì?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. **Nhận trước và phát sinh có điều kiện độc lập.** Khoản nhận trước được xác nhận làm tăng C và U; chỉ khi có căn cứ ghi phí riêng mới tăng G. Việc có tiền chưa chứng minh có dịch vụ đủ điều kiện ghi phí.
2. **Trách nhiệm chịu phí khác tiền đã nhận.** Xác nhận BH có thể làm rõ cơ cấu G, nhưng C chỉ tăng từ giao dịch nhận đã xác nhận theo bằng chứng của mô hình; không dùng phản hồi chấp nhận thay cho bằng chứng đó.
3. **Khi U = 0 và vẫn trong phạm vi không có chuyển tiền, xóa nợ hay loại bù trừ khác.** Vì C = A + U nên chỉ lúc này C = A; nếu còn tiền chưa phân bổ, lấy G − C sẽ làm thấp số còn phải thu.
4. **Khoản đang giữ vẫn là tiền chưa phân bổ.** Thuộc tính giữ chặn dùng lại khoản tiền nhưng không chứng minh tiền đã rời phạm vi theo dõi; chỉ hoàn xác nhận mới giảm C và U.
5. **Tiền có thể chưa phân bổ hoặc thuộc bên khác.** NB trả dư không tự xóa nợ BH; tổng bằng nhau vẫn có thể che khoản còn phải thu ở một bên và khoản chưa phân bổ ở bên kia. Cần kiểm tra đúng bên, dòng phí và giao dịch nguồn.
6. **Giữ thời điểm hiệu lực nghiệp vụ và thời điểm hệ thống tiếp nhận.** Báo cáo phải cho nhận biết thời điểm chốt, phiên bản trước/sau điều chỉnh và liên kết sự kiện đến muộn, thay vì lặng lẽ đổi số đã công bố khiến người xem không giải thích được chênh lệch.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi số tổng được gắn nhãn dự kiến, G, A, R, C hoặc U; dự kiến ghi rõ mã/phiên bản và không cộng các bản thay thế.
- [ ] Hồ sơ, lịch hẹn, lượt, chỉ định, kết quả, dòng phí và tài khoản theo dõi được giữ thành các đối tượng riêng, có liên kết kiểm tra được.
- [ ] Mỗi dòng G có căn cứ ghi nhận, phần từng bên chịu và liên kết điều chỉnh; không suy ra phải thu chỉ từ việc có lịch hoặc chỉ định.
- [ ] Chỉ các khoản nhận/hoàn duy nhất đã xác nhận trong phạm vi mới góp vào C; trường hợp chờ, thất bại, lặp và xung đột được kiểm thử riêng.
- [ ] Tại cùng thời điểm chốt, R = G − A và C = A + U khớp cho tổng và từng bên trong các giả định đã nêu; không bù chéo NB/BH tự động.
- [ ] Hủy dòng đã thu có điều chỉnh giảm và đảo phân bổ liên kết bản gốc; số dư không được gắn đã chốt khi nhóm xử lý còn dở.
- [ ] Yêu cầu hoàn được duyệt nhưng chưa xác nhận không làm giảm C/U; số đang giữ và số sẵn để phân bổ được phân biệt, tránh dùng hai lần.
- [ ] Hồ sơ trùng chỉ được hợp nhất sau xác minh/phê duyệt; kiểm thử không nhân đôi phí hoặc khoản nhận khi chuyển tham chiếu.
- [ ] Thay phiên bản kết quả không tự đổi phí/tiền; quyền viện phí chỉ thấy định danh và trạng thái tối thiểu cần cho nhiệm vụ.
- [ ] Báo cáo nêu rõ số dư tại thời điểm chốt hay biến động trong kỳ, có thời điểm hiệu lực/tiếp nhận và phiên bản điều chỉnh khi sự kiện đến muộn.
- [ ] Toàn bộ ví dụ dùng mã và ĐV giả lập; không trình bày mức hưởng, thuế, nghĩa vụ thanh toán thật, thao tác chuyển tiền hoặc hướng dẫn lâm sàng.

## Kết luận

Một tài khoản viện phí cần kể được ba câu chuyện khác nhau: **đã từng dự kiến gì, đã ghi nhận khoản phải thu nào, và đã thực sự nhận/hoàn bao nhiêu tiền**. Phân bổ tiền nối hai câu chuyện sau, nhưng không xóa ranh giới giữa chúng.

Giữ đúng mã hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả; truy vết đến từng dòng phí, từng bên chịu phí và từng giao dịch nguồn. Khi đó chênh lệch không còn là con số cần “sửa cho khớp”, mà là một trạng thái nghiệp vụ có căn cứ để giải thích và xử lý.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để đối chiếu ranh giới khái niệm, không quy định các công thức ĐV hoặc quy tắc phân bổ của ca giả lập:

- [HL7 FHIR R4 — ChargeItem, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/chargeitem.html): tra cứu dữ liệu hành chính về sản phẩm/dịch vụ dự kiến hoặc cung cấp làm đầu vào cho xử lý viện phí; bản thân ChargeItem không phải giao dịch tài chính. Điều này giúp tránh suy luận có chỉ định/dịch vụ là đã có tiền.
- [HL7 FHIR R4 — Invoice, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/invoice.html): tra cứu chứng từ viện phí có dòng dịch vụ, số lượng và giá. Chứng từ tính phí không được dùng thay bằng chứng nhận tiền trong mô hình bài học; khái niệm Invoice không phải hướng dẫn lập hóa đơn thuế tại một quốc gia.
- [HL7 FHIR R4 — PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html): tra cứu liên kết khoản thanh toán với các khoản cần đối chiếu; phân biệt phản hồi xác nhận/duyệt từ bên bảo hiểm với việc đã thanh toán. Phân bổ và đối chiếu là công việc riêng, không chỉ so hai số tổng.

Các tài nguyên FHIR có vòng đời, thuộc tính và phạm vi riêng. Bảng theo dõi trong bài không phải ánh xạ FHIR một-một. Nếu một hệ thống lựa chọn dùng FHIR, cần xác định phiên bản, hồ sơ triển khai và quy ước trao đổi riêng trước khi thiết kế chi tiết.
