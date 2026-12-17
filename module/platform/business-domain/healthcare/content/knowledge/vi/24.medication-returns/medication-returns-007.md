# Hoàn tiền cho người đã thanh toán và đối chiếu bên chịu chi phí

> **Trọng tâm bài học:** Đối chiếu khoản điều chỉnh với trách nhiệm của từng bên và nguồn thu đã xác nhận, để tách số phải hoàn khỏi số chỉ làm giảm công nợ. **Nguyên tắc cốt lõi:** Mỗi nghĩa vụ hoàn phải truy về đúng nguồn thu, căn cứ người nhận và phiên bản phân bổ; khoản đang chờ xác nhận vẫn là nghĩa vụ mở, không được coi là hoàn xong.

## Mục tiêu học tập

- Phân biệt bốn vai trò: người bệnh, bên chịu chi phí, chủ thể nguồn thu và người nhận hoàn được xác minh.
- Tính được trách nhiệm mới, thu ròng, phải thu và phải hoàn của từng tiểu khoản bằng phương trình đối chiếu.
- Lập bảng phân bổ nghĩa vụ hoàn tới từng chứng từ nguồn, giữ đúng tổng điều chỉnh đã duyệt.
- Kiểm chứng số đang giữ chỗ, thông điệp kết quả lặp và điều kiện chốt nghĩa vụ mà không ghi nhận hoàn trùng.
- Thiết kế tiêu chí nghiệm thu về quyền truy cập, lịch sử phiên bản và trạng thái hoàn tách khỏi trạng thái công nợ.

## 1. Phạm vi của bài học

Trong nghiệp vụ hoàn trả thuốc, việc có một khoản điều chỉnh giảm không đồng nghĩa toàn bộ khoản đó phải được hoàn bằng tiền cho người bệnh. Một phần có thể làm giảm công nợ bảo hiểm; một phần thuộc tổ chức tài trợ đã thanh toán; phần còn lại mới là khoản phải hoàn về nguồn thanh toán gốc của cá nhân.

Bài học chỉ phân tích **sổ theo dõi tài chính giả lập** sau khi đã có đầu vào điều chỉnh được phê duyệt. Không hướng dẫn tiếp nhận hàng hoàn thực tế, quyết định điều kiện hoàn trả, sử dụng lại hàng, chẩn đoán, điều trị hay thực hiện thanh toán. Không có tên thuốc, dữ liệu cá nhân, tài khoản hoặc giao dịch thật. Các con số, vai trò và quy tắc phân bổ dưới đây đều là giả định học tập, không phải quy định kế toán, pháp luật hay chính sách bảo hiểm áp dụng ngoài đời.

Điểm bắt đầu là một hồ sơ điều chỉnh tài chính hợp lệ trong môi trường mô phỏng. Điểm kết thúc là bảng đối chiếu có thể truy ngược từng số tiền về chứng từ nguồn. Các nguyên tắc BA cơ bản được coi là đã có; trọng tâm ở đây là quan hệ nghiệp vụ y tế và viện phí.

## 2. Bốn vai trò không được đồng nhất

| Vai trò | Câu hỏi nghiệp vụ | Ví dụ giả lập |
|---|---|---|
| Người bệnh/người hưởng quyền lợi | Khoản chi phí thuộc lượt nào của ai? | `NB-G01` |
| Bên chịu chi phí | Sau phân bổ đã duyệt, ai chịu bao nhiêu? | Tiểu khoản người bệnh, tổ chức tài trợ, bảo hiểm |
| Người/đơn vị đã thanh toán | Tiền thu gốc thực sự đến từ nguồn nào? | Người đại diện `ND-G01` thanh toán thay người bệnh |
| Người nhận hoàn được xác minh | Khoản hoàn được phép gắn với chủ thể nào theo căn cứ đã duyệt? | `ND-G01`, không tự động là `NB-G01` |

Người xuất hiện tại quầy, người đứng tên hồ sơ và người giữ bản sao chứng từ không tự động có quyền nhận hoàn. Tương tự, một tổ chức bảo hiểm có trách nhiệm 900.000 đồng nhưng mới thanh toán 800.000 đồng thì còn công nợ 100.000 đồng, không phải đương nhiên được nhận lại tiền vì trách nhiệm của họ vừa giảm.

Trong mô hình bài này, **tiểu khoản trách nhiệm** là phần số dư được theo dõi riêng cho một bên chịu chi phí trên cùng hồ sơ viện phí. Một khoản thu của người đại diện có thể được phân bổ vào tiểu khoản người bệnh, nhưng vẫn giữ nguyên thông tin nguồn tiền và người nộp để đối chiếu hoàn. Đây là hai trục dữ liệu khác nhau.

### 2.1. Giữ đúng quan hệ với các đối tượng y tế

| Đối tượng | Vai trò trong truy vết | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Xác định chủ thể hưởng dịch vụ và các mã định danh liên quan | Hồ sơ được gộp không làm người giữ hồ sơ mới thành người nhận hoàn |
| Lịch hẹn | Cung cấp ngữ cảnh đăng ký | Hủy hoặc trùng lịch hẹn không chứng minh đã thu tiền hai lần |
| Lượt khám | Nhóm các hoạt động và khoản phí theo đợt phục vụ | Không phải chính chứng từ thu |
| Chỉ định/đơn nguồn | Liên kết dòng nghiệp vụ phát sinh khoản phí | Một chỉ định bị hủy chưa đủ để kết luận có tiền phải hoàn |
| Kết quả và phiên bản kết quả | Giữ ngữ cảnh chuyên môn nếu có liên quan | Điều chỉnh kết quả không tự sinh quyền hoàn tiền |
| Dòng viện phí và chứng từ thu | Căn cứ tài chính để tính số dư | Không thay thế việc xác minh người nhận hoàn |

Nếu hồ sơ trùng cần được gộp, quyết định gộp phải qua người có thẩm quyền và có lưu vết. Bảng tài chính giữ mã tham chiếu cũ và liên kết sang hồ sơ hợp nhất; không xóa chủ thể nguồn hay tự chuyển nghĩa vụ hoàn theo tên hồ sơ mới.

## 3. Bộ bằng chứng tài chính tối thiểu

Một dòng hoàn mô phỏng phải truy vết được theo chuỗi:

```text
Hồ sơ viện phí + lượt khám
  -> dòng phí và phiên bản phân bổ trách nhiệm gốc
  -> chứng từ thu + phần thu phân bổ + chủ thể nguồn tiền
  -> hồ sơ điều chỉnh đã duyệt + phiên bản phân bổ mới
  -> nghĩa vụ hoàn theo nguồn thu
  -> bằng chứng xác nhận hoàn hoặc ngoại lệ còn mở
```

Các đối tượng nên tách riêng:

| Đối tượng | Thông tin cần giữ | Ý nghĩa kiểm soát |
|---|---|---|
| Dòng phí nguồn | Mã dòng, số tiền gốc, liên kết lượt/chỉ định giả lập | Không lấy nhầm dòng cùng tên |
| Phân bổ trách nhiệm | Phiên bản, từng bên, số tiền, căn cứ được duyệt | Không tính lại bằng một tỷ lệ hiện hành bất kỳ |
| Phần thu phân bổ | Mã chứng từ thu, số tiền, tiểu khoản trách nhiệm, nguồn nộp | Phân biệt người nộp với bên chịu chi phí |
| Điều chỉnh giảm | Mã điều chỉnh, số tiền từng bên, phiên bản nguồn, lý do, phê duyệt | Làm rõ giảm khoản nào và giảm cho ai |
| Nghĩa vụ hoàn | Mã nghĩa vụ, nguồn thu liên quan, số tiền còn phải hoàn, người nhận đã xác minh | Không biến toàn bộ điều chỉnh thành tiền chi |
| Lần xử lý hoàn | Mã lần xử lý, số tiền, trạng thái, tham chiếu xác nhận | Phân biệt xử lý lại với hoàn thêm |
| Đối chiếu | Số dư trước/sau, chênh lệch, người kiểm tra | Chứng minh từng bên và toàn hồ sơ đều khớp |

Không sửa số tiền trên chứng từ thu cũ để làm báo cáo trông có vẻ khớp. Chứng từ thu gốc, điều chỉnh và xác nhận hoàn là các sự kiện khác nhau. Nếu bản điều chỉnh bị thay thế, giữ quan hệ phiên bản và bằng chứng xử lý số dư đã phát sinh; không xóa lịch sử.

## 4. Tách ba phép tính: giảm trách nhiệm, hoàn tiền, giảm công nợ

### 4.1. Ký hiệu cho từng tiểu khoản trách nhiệm

Với bên chịu chi phí `i`, tại một thời điểm chốt trong mô hình giả lập:

- `B_i`: trách nhiệm chi phí sau các điều chỉnh đã ghi nhận hợp lệ.
- `C_i`: tổng tiền thu đã xác nhận và phân bổ vào tiểu khoản đó.
- `H_i`: tổng tiền hoàn đã xác nhận, liên kết các phần thu của tiểu khoản đó.
- `E_i = C_i - H_i`: tiền thu ròng đang ghi nhận.
- `A_i = max(B_i - E_i, 0)`: công nợ còn phải thu.
- `F_i = max(E_i - B_i, 0)`: số dư thừa còn phải xử lý hoàn trong phạm vi bài này.

Phương trình kiểm soát:

```text
B_i = E_i + A_i - F_i
```

`C_i` không phải mọi khoản tiền mà bên `i` từng nộp cho cơ sở. Nó chỉ gồm các phần thu đã được phân bổ vào đúng tiểu khoản và đúng phạm vi hồ sơ đang đối chiếu. Danh tính người nộp được theo dõi riêng trên chứng từ nguồn.

Bài học giả định một loại tiền là VND, không có phí, thuế điều chỉnh riêng, chênh lệch tỷ giá, tiền đặt cọc chưa phân bổ hay khoản tạm giữ ngoài phạm vi. Những khoản đó, nếu có trong một bài toán khác, phải có thành phần và quy tắc riêng, không nhét vào chênh lệch để cân số.

### 4.2. Vì sao số điều chỉnh không bằng số hoàn?

Giả sử trách nhiệm trước điều chỉnh là `B0_i`, sau điều chỉnh là `B1_i`:

```text
Mức giảm trách nhiệm_i = B0_i - B1_i
```

Khoản giảm có thể:

1. Làm giảm số còn phải thu khi tiểu khoản chưa thu đủ.
2. Tạo số dư phải hoàn khi đã thu vượt trách nhiệm mới.
3. Vừa giảm công nợ vừa tạo số phải hoàn nếu mức giảm vượt phần công nợ còn lại.

Ví dụ độc lập: trách nhiệm gốc 500.000, đã thu 400.000, trách nhiệm mới 300.000. Mức giảm 200.000 gồm giảm công nợ 100.000 và phát sinh phải hoàn 100.000. Không ghi hoàn 200.000.

Không bù số thừa của tiểu khoản người bệnh với số thiếu của bảo hiểm chỉ để tổng hồ sơ bằng không. Trong bài này không có ủy quyền bù trừ liên bên; từng bên phải được đối chiếu độc lập.

### 4.3. Khoản đang chờ xác nhận không phải khoản đã hoàn

Gọi `Q_i` là số tiền thuộc các lần xử lý đang được giữ chỗ hợp lệ và chưa có kết quả cuối cùng. Khi chưa có thay đổi khác:

```text
Số còn có thể lập xử lý mới_i = max(F_i - Q_i, 0)
```

- Khoản đang chờ không làm tăng `H_i` và chưa làm giảm `E_i`.
- Khoản đó vẫn chiếm phần nghĩa vụ để không tạo lần xử lý trùng.
- Chỉ giải phóng giữ chỗ khi có bằng chứng kết quả và quyết định hợp lệ.
- Khi trách nhiệm hoặc chứng từ nguồn đổi phiên bản, phải đối chiếu lại cả `F_i` và `Q_i`; không lấy công thức trên làm lý do cho qua số giữ chỗ vượt số dư.

Một thông báo đã tiếp nhận yêu cầu chỉ chứng minh yêu cầu được nhận. Nó không chứng minh khoản hoàn đã hoàn tất.

## 5. Sản phẩm mẫu: đối chiếu đầu-cuối một hồ sơ, ba bên chịu chi phí

### 5.1. Dữ kiện giả lập

Hồ sơ viện phí `VP-G01` thuộc người bệnh `NB-G01`, lượt `LK-G01`. Hồ sơ điều chỉnh `DC-G01` đã được phê duyệt trong bài tập, liên kết các dòng phí của đợt nghiệp vụ hoàn trả giả lập. Không cần và không được suy ra điều kiện hoàn trả vật chất từ dữ kiện tài chính này.

Tổng chi phí ban đầu là **2.400.000 đồng**. Phân bổ trách nhiệm phiên bản `PB-v1` và các khoản thu đã được xác nhận:

| Tiểu khoản trách nhiệm | Phải chịu ban đầu | Đã thu phân bổ | Còn phải thu ban đầu | Chủ thể nguồn thu |
|---|---:|---:|---:|---|
| Người bệnh | 900.000 | 900.000 | 0 | Người đại diện `ND-G01` |
| Tổ chức tài trợ `TC-G01` | 300.000 | 300.000 | 0 | `TC-G01` |
| Bảo hiểm `BH-G01` | 1.200.000 | 800.000 | 400.000 | `BH-G01` |
| **Tổng** | **2.400.000** | **2.000.000** | **400.000** | |

Nguồn thu của người đại diện có hai phần: `TH-A` 600.000 đồng qua kênh giả lập A và `TH-B` 300.000 đồng qua kênh giả lập B. Không có thông tin ngân hàng thật. Các nguồn thu khác lần lượt là `TH-TC` và `TH-BH`.

Theo `DC-G01`, tổng điều chỉnh giảm là **600.000 đồng**, với phân bổ mới `PB-v2` đã được duyệt:

| Tiểu khoản | Giảm trách nhiệm | Trách nhiệm sau điều chỉnh |
|---|---:|---:|
| Người bệnh | 240.000 | 660.000 |
| Tổ chức tài trợ | 60.000 | 240.000 |
| Bảo hiểm | 300.000 | 900.000 |
| **Tổng** | **600.000** | **1.800.000** |

Tỷ lệ này là dữ kiện được duyệt của bài tập. Không suy rộng thành tỷ lệ bảo hiểm hoặc chính sách hoàn phổ quát.

### 5.2. Đối chiếu ngay sau điều chỉnh, trước mọi xác nhận hoàn

Lúc này chưa có khoản hoàn nào: `H_i = 0`.

| Tiểu khoản | `B_i` mới | `E_i` hiện có | `A_i` phải thu | `F_i` phải hoàn |
|---|---:|---:|---:|---:|
| Người bệnh | 660.000 | 900.000 | 0 | 240.000 |
| Tổ chức tài trợ | 240.000 | 300.000 | 0 | 60.000 |
| Bảo hiểm | 900.000 | 800.000 | 100.000 | 0 |
| **Tổng** | **1.800.000** | **2.000.000** | **100.000** | **300.000** |

Kiểm tra tổng:

```text
1.800.000 = 2.000.000 + 100.000 - 300.000
600.000 điều chỉnh giảm
  = 300.000 giảm công nợ bảo hiểm
  + 240.000 phải hoàn theo nguồn thu người đại diện
  + 60.000 phải hoàn cho tổ chức tài trợ
```

Bảo hiểm không nhận hoàn trong tình huống này vì 800.000 đã thu vẫn thấp hơn trách nhiệm mới 900.000. Khoản công nợ của họ giảm từ 400.000 xuống 100.000.

Người bệnh là chủ thể hưởng dịch vụ nhưng không được tự gán làm người nhận 240.000 đồng. Theo giả định bài tập, phần hoàn này gắn với người đã thanh toán `ND-G01`; hồ sơ nhận hoàn phải được xác minh theo căn cứ nội bộ giả lập. Nếu căn cứ chưa đủ, khoản 240.000 vẫn là nghĩa vụ chưa xử lý, không được chuyển cho một chủ thể khác để đóng hồ sơ.

### 5.3. Phân bổ khoản hoàn vào các nguồn thu

Quy tắc học tập được phê duyệt cho riêng tình huống: phần hoàn người đại diện phân bổ theo tỷ trọng hai nguồn thu gốc. Đây là quy tắc của bài mô phỏng, không phải hướng dẫn sử dụng kênh thanh toán thật.

| Nghĩa vụ | Tham chiếu thu gốc | Chủ thể nhận trong mô hình | Số phải hoàn |
|---|---|---|---:|
| `HT-A` | `TH-A` | `ND-G01`, nguồn A | 160.000 |
| `HT-B` | `TH-B` | `ND-G01`, nguồn B | 80.000 |
| `HT-TC` | `TH-TC` | `TC-G01` | 60.000 |
| **Tổng** | | | **300.000** |

Kiểm tra 240.000 × 600.000 / 900.000 = 160.000; phần còn lại 80.000. Không phát sinh làm tròn trong dữ kiện này. Nếu có số lẻ, bài toán phải nêu quy tắc làm tròn và dòng nhận phần chênh lệch; không tự thay tổng phải hoàn.

Bảng trên là kế hoạch phân bổ nghĩa vụ, chưa phải bằng chứng tiền đã hoàn. Mỗi dòng cần giữ mã điều chỉnh, phiên bản phân bổ, nguồn thu và căn cứ người nhận.

### 5.4. Một dòng đang chờ, hai dòng đã xác nhận

Giả sử dữ liệu mô phỏng báo `HT-A` và `HT-TC` đã được xác nhận, còn `HT-B` đang chờ kết quả:

- Hoàn đã xác nhận: 160.000 + 60.000 = **220.000**.
- Thu ròng: 2.000.000 − 220.000 = **1.780.000**.
- Phải hoàn còn lại: **80.000**, đang được giữ chỗ cho `HT-B`.
- Công nợ bảo hiểm: **100.000**, không thay đổi do việc chờ này.

```text
1.800.000 = 1.780.000 + 100.000 - 80.000
```

Không đóng toàn bộ nghĩa vụ hoàn. Không lập thêm lần xử lý 80.000 chỉ vì chưa thấy kết quả cuối cùng của `HT-B`.

### 5.5. Sau khi mọi dòng hoàn được xác nhận

| Tiểu khoản | Trách nhiệm mới | Thu ban đầu | Hoàn xác nhận | Thu ròng | Còn phải thu | Còn phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 660.000 | 900.000 | 240.000 | 660.000 | 0 | 0 |
| Tổ chức tài trợ | 240.000 | 300.000 | 60.000 | 240.000 | 0 | 0 |
| Bảo hiểm | 900.000 | 800.000 | 0 | 800.000 | 100.000 | 0 |
| **Tổng** | **1.800.000** | **2.000.000** | **300.000** | **1.700.000** | **100.000** | **0** |

Phương trình cuối: **1.800.000 = 1.700.000 + 100.000**.

Có thể đánh dấu **nghĩa vụ hoàn đã đối chiếu xong**, nhưng không ghi **toàn hồ sơ đã tất toán**, vì vẫn còn 100.000 công nợ bảo hiểm. Tách hai kết luận này giúp báo cáo không giấu số còn phải thu.

### 5.6. Điểm thiết kế và tiêu chí chấp nhận

Sản phẩm đầu ra của tình huống gồm bảng trách nhiệm `PB-v2`, ba dòng nghĩa vụ ở mục 5.3, ảnh chụp số dư đang chờ ở mục 5.4 và bảng đối chiếu cuối ở mục 5.5. Chúng cùng thuộc `DC-G01`, không phải bốn khoản điều chỉnh khác nhau.

| Lựa chọn thiết kế | Vì sao cần | Tiêu chí chấp nhận Given–When–Then |
|---|---|---|
| Tách tiểu khoản trách nhiệm khỏi chủ thể nguồn thu | Giảm 240.000 ở tiểu khoản người bệnh không đủ để xác định chính người bệnh nhận khoản đó | **Cho** `TH-A/TH-B` có nguồn `ND-G01`, **khi** chưa có căn cứ người nhận khác, **thì** không chấp nhận gán `NB-G01`; giữ nghĩa vụ và ghi thiếu căn cứ |
| Tách hoàn xác nhận `H_i` khỏi giữ chỗ `Q_i` | Tránh tăng hoàn hoặc lập trùng khi chưa có kết quả cuối | **Cho** `HT-B` đang chờ 80.000, **khi** đối chiếu, **thì** tổng hoàn chỉ 220.000 và 80.000 vẫn mở, không còn phần khả dụng để lập thêm cùng khoản đó |
| Giữ khóa lần xử lý và lịch sử kết quả | Hai thông điệp về cùng lần không phải hai khoản hoàn | **Cho** lần xử lý của `HT-A` đã xác nhận 160.000, **khi** nhận lại cùng kết quả, **thì** không tăng `H_i`; ghi dấu vết lặp để đối chiếu |
| Tách hoàn tất nghĩa vụ hoàn khỏi tất toán hồ sơ | Không che công nợ bảo hiểm còn thiếu bằng trạng thái hoàn chung | **Cho** ba dòng hoàn đều xác nhận, **khi** chốt báo cáo, **thì** phải hoàn bằng 0 nhưng bảo hiểm còn phải thu 100.000; toàn hồ sơ chưa tất toán |

Nếu thiếu phiên bản phân bổ hoặc bằng chứng người nhận, sản phẩm hợp lệ là bảng chênh lệch với lý do chưa thể chốt, không phải một bảng bị sửa số để tất cả về 0.

## 6. Luồng trạng thái nghiệp vụ trong môi trường mô phỏng

```mermaid
flowchart TD
    A["Điều chỉnh tài chính được duyệt"] --> B["Đối chiếu phiên bản và nguồn thu"]
    B --> C{"Từng tiểu khoản có dư thừa?"}
    C -->|Không| D["Cập nhật số công nợ sau điều chỉnh"]
    C -->|Có| E["Lập nghĩa vụ hoàn theo nguồn thu"]
    E --> F{"Căn cứ người nhận và quyền duyệt đủ?"}
    F -->|Chưa đủ| G["Giữ nghĩa vụ ở trạng thái cần rà soát"]
    F -->|Đủ| H["Ghi nhận lần xử lý mô phỏng và giữ chỗ"]
    H --> I{"Có bằng chứng kết quả?"}
    I -->|Đang chờ hoặc chưa rõ| J["Chờ đối chiếu, không lập trùng"]
    I -->|Thất bại được xác nhận| K["Ghi ngoại lệ và rà soát lần xử lý"]
    I -->|Thành công được xác nhận| L["Ghi nhận hoàn đã xác nhận"]
    L --> M["Đối chiếu từng bên và tổng hồ sơ"]
    D --> M
    M --> N["Tách tình trạng hoàn khỏi tình trạng công nợ"]
```

Không dùng duy nhất một cờ `refunded=true` cho mọi thứ. Tối thiểu nên thể hiện độc lập:

| Nhóm trạng thái | Ví dụ nhãn nội bộ của bài | Ý nghĩa |
|---|---|---|
| Điều chỉnh | Nháp, đã duyệt, đã ghi nhận, đã có bản thay thế | Tình trạng căn cứ thay đổi trách nhiệm |
| Nghĩa vụ hoàn | Chưa đủ căn cứ, sẵn sàng, đang xử lý một phần, đã đối chiếu | Tình trạng số còn phải hoàn |
| Lần xử lý | Đã tạo, đang chờ, xác nhận thành công, xác nhận thất bại, cần rà soát | Tình trạng một lần xử lý cụ thể |
| Công nợ | Còn phải thu, không còn phải thu, có chênh lệch cần rà soát | Tình trạng phần tiền còn thiếu |

Các nhãn trên do bài học đề xuất, không phải bộ trạng thái FHIR. Khi lần xử lý đã được xác nhận thành công, thông điệp lặp lại của cùng lần đó không làm tăng tổng hoàn. Nếu có thông tin trái ngược, chuyển rà soát và giữ lịch sử thay vì tự sửa kết quả cũ cho khớp.

## 7. Ranh giới quyền truy cập và trách nhiệm

| Vai trò giả lập | Dữ liệu đủ để làm việc | Không được tự làm |
|---|---|---|
| Nhân sự nghiệp vụ hoàn trả | Mã hồ sơ, liên kết dòng nguồn, tình trạng điều chỉnh | Tự đổi bên chịu chi phí hoặc tự kết luận đã hoàn tiền |
| Nhân sự viện phí | Phân bổ trách nhiệm, chứng từ thu, số dư từng tiểu khoản | Xóa thu gốc hoặc gán người nhận theo người đang yêu cầu |
| Người duyệt tài chính | Căn cứ điều chỉnh, nguồn thu, căn cứ nhận hoàn, tổng kiểm soát | Tự duyệt đề xuất của chính mình theo quy tắc phân nhiệm của bài |
| Nhân sự đối chiếu | Kết quả từng lần xử lý, số tiền, mã tham chiếu, chênh lệch | Coi thông báo đang chờ là thành công |
| Nhân sự quyền lợi bảo hiểm | Phần phân bổ bảo hiểm, phiên bản căn cứ, công nợ liên quan | Chuyển công nợ bị giảm thành khoản hoàn cho người bệnh |
| Kiểm tra lưu vết | Lịch sử được cấp quyền, chủ thể thao tác, phiên bản, lý do | Sửa hoặc xóa dấu vết để hợp thức hóa chênh lệch |
| Người bệnh/người đại diện | Phần thông tin và chứng từ được phép xem theo căn cứ đã xác minh | Xem toàn bộ dữ liệu nội bộ hoặc chứng từ của bên khác |

Phân nhiệm là quy tắc giả định của tình huống, không phải khẳng định mọi cơ sở đều tổ chức giống nhau. Quyền xem dữ liệu không tự mang quyền phê duyệt. Nhân sự tài chính không cần đọc nội dung kết quả chuyên môn để tính bảng đối chiếu này; mã tham chiếu và căn cứ tài chính đã duyệt là đủ.

Lưu vết ghi ai, vai trò nào, tác động đối tượng nào, trước/sau phiên bản nào, lý do và kết quả. Dữ liệu nguồn tiền chỉ hiện mã tham chiếu và phần nhận dạng đã che phù hợp, không đưa thông tin bí mật vào nhật ký hoặc báo cáo học tập.

## 8. Các nhánh ngoại lệ cần thể hiện rõ

### 8.1. Người bệnh yêu cầu nhận thay người đã thanh toán

Giữ nguyên nghĩa vụ theo nguồn thu. Đánh dấu thiếu hoặc cần rà soát căn cứ người nhận. Không đổi chủ thể chỉ dựa trên quan hệ gia đình hoặc việc biết mã lượt. Nếu bài toán cho phép một ngoại lệ đã duyệt, phải lưu chủ thể nguồn, chủ thể nhận mới, căn cứ và người duyệt; không làm mất nguồn gốc.

### 8.2. Bảo hiểm mới có thông tin chấp nhận chi trả

Thông tin chấp nhận không được đưa vào `C_i` nếu chưa có khoản thu được xác nhận. Giữ riêng số trách nhiệm đã duyệt và số tiền đã thu. Nếu phiên bản trách nhiệm mới chưa chốt, ghi trạng thái chờ căn cứ cho phần liên quan, không tự đẩy nghĩa vụ chưa rõ sang người bệnh.

### 8.3. Hai nhân sự cùng mở một nghĩa vụ

Cùng nhìn thấy 80.000 chưa hoàn không có nghĩa được tạo hai lần xử lý 80.000. Kiểm soát nghiệp vụ phải bảo đảm tổng đã xác nhận cộng phần giữ chỗ chưa vượt nghĩa vụ hợp lệ trên phiên bản được dùng. Trường hợp tranh chấp ghi ngoại lệ, không cố đóng bằng cách xóa một dòng sau khi đã có kết quả.

### 8.4. Trùng lịch hoặc trùng hồ sơ nhưng không trùng thu

Hai lịch hẹn không chứng minh hai khoản thu. Đối chiếu bằng mã dòng phí và chứng từ, không đếm lịch hẹn. Hai hồ sơ đã gộp cũng không cho phép cộng nghĩa vụ hoàn hai lần; giữ ánh xạ chứng từ gốc và kết quả phê duyệt gộp để xác định đúng một nguồn tài chính.

### 8.5. Điều chỉnh kết quả có phiên bản mới

Phiên bản kết quả mới được quản lý trong luồng kết quả riêng. Không tự chuyển việc sửa kết quả thành điều chỉnh viện phí hoặc thay người nhận hoàn. Nếu có quyết định tài chính riêng đã duyệt, liên kết quyết định đó với phiên bản liên quan và tính lại số dư, giữ nguyên lịch sử. Không bàn về ý nghĩa chẩn đoán hay điều trị.

### 8.6. Đổi phân bổ sau khi đã hoàn một phần

Không sửa `PB-v2` tại chỗ hoặc coi khoản hoàn đã xác nhận là chưa từng xảy ra. Lập phiên bản và căn cứ mới trong bài mô phỏng, tính lại trách nhiệm so với thu ròng thực tế. Nếu xuất hiện số phải thu mới hoặc nghĩa vụ hoàn thay đổi, ghi một ngoại lệ chờ phê duyệt phù hợp; không suy ra quyền thu lại hoặc tự thực hiện một khoản thu thật.

### 8.7. Sai số hoặc làm tròn

Đối chiếu cả từng bên lẫn tổng. Lệch một đồng ở một bên không được che bằng cách đổi người nhận hoặc đổi tiền của bên khác. Bài toán phải nêu rõ phương pháp làm tròn và nơi ghi phần chênh, đồng thời giữ đúng tổng điều chỉnh đã duyệt.

## 9. Tiêu chí kiểm chứng cho tình huống `VP-G01`

| Tình huống kiểm chứng | Kết quả cần quan sát |
|---|---|
| Ghi nhận `DC-G01` hợp lệ | Trách nhiệm còn 1.800.000; phát sinh phải hoàn 300.000; phải thu bảo hiểm 100.000 |
| Chọn người nhận là `NB-G01` khi chỉ có nguồn `ND-G01` và chưa có căn cứ khác | Không tự chấp nhận; nghĩa vụ giữ nguyên và có lý do cần rà soát |
| Có thông báo `HT-B` đang chờ | Hoàn xác nhận chưa tăng; 80.000 còn nghĩa vụ và đang được giữ chỗ |
| Nhận lại thông báo thành công của `HT-A` đã ghi nhận | Tổng hoàn không tăng lần hai; giữ dấu vết thông điệp lặp |
| Chỉ bảo hiểm còn nợ 100.000 sau các xác nhận hoàn | Hoàn đã đối chiếu xong, hồ sơ chưa tất toán toàn bộ |
| Nhân sự không có quyền sửa phân bổ yêu cầu đổi trách nhiệm bảo hiểm | Thay đổi không có hiệu lực; có dấu vết kiểm soát quyền |
| Hồ sơ người bệnh đổi mã sau gộp đã duyệt | Truy được mã cũ và chứng từ cũ; không nhân đôi nghĩa vụ hoàn |

Bảng nghiệm thu cần đính kèm các phiên bản nguồn đã dùng. Nếu chỉ có tổng cuối mà không truy ra được ba dòng `HT-A`, `HT-B`, `HT-TC`, chưa đủ chứng minh hoàn đúng nguồn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi toàn bộ mức giảm 600.000 là khoản phải hoàn | Nhầm giảm trách nhiệm với tiền đã thu thừa; mô hình ghi dư nghĩa vụ hoàn 300.000 | Tính `A_i/F_i` từng bên; ở `VP-G01`, tách 300.000 giảm nợ bảo hiểm khỏi 300.000 phải hoàn |
| Gán người nhận theo tên người bệnh hoặc người đang yêu cầu | Bỏ qua chứng từ nguồn, có thể gán sai chủ thể dù tổng tiền đúng | Sai: `NB-G01` nhận vì đứng tên lượt. Đúng: truy `TH-A/TH-B`, xác minh căn cứ của `ND-G01`; thiếu thì giữ mở |
| Tăng `H_i` ngay khi một lần xử lý đang chờ | Coi tiếp nhận là thành công, khiến thu ròng và số còn phải hoàn bị ghi thấp hơn thực tế | Chỉ tăng `Q_i` cho phần giữ chỗ hợp lệ; chỉ tăng `H_i` khi có kết quả xác nhận khớp lần xử lý |
| Cộng lại kết quả thành công lặp hoặc tạo thêm lần trong lúc chờ | Không phân biệt mã lần xử lý và thông điệp; dễ ghi hoàn gấp đôi | Đối chiếu mã lần xử lý, nguồn thu, số tiền và kết quả đã ghi; thông điệp lặp không tăng hoàn, phần giữ chỗ không được dùng lại |
| Bù phần người bệnh thừa với phần bảo hiểm thiếu | Chỉ nhìn tổng hồ sơ; che cả quyền nhận hoàn lẫn công nợ từng bên | Đối chiếu riêng từng tiểu khoản; 80.000 phải hoàn của cá nhân và 80.000 nợ bảo hiểm cùng tồn tại, không tự bù khi bài không có căn cứ bù trừ |
| Ghi đè phân bổ cũ, xóa thu gốc hoặc xóa hoàn đã xác nhận | Mất nguồn gốc số dư khi phiên bản thay đổi, không tái lập được báo cáo cũ | Giữ chứng từ cũ; thêm phiên bản được duyệt và tính lại từ thu ròng thực tế, lưu quan hệ trước/sau và lý do |
| Đánh dấu tất toán chỉ vì phải hoàn bằng 0 | Dùng một trạng thái cho nghĩa vụ hoàn và công nợ | Tách hai kết luận; bảng cuối `VP-G01` ghi hoàn đã đối chiếu nhưng còn phải thu bảo hiểm 100.000 |

## Bài thực hành

Bốn bài dưới đây độc lập, dùng VND giả lập; không cộng các bài với nhau hoặc vào `VP-G01`. Không có phí, thuế, tỷ giá hay nguồn thu ngoài dữ kiện; chỉ tạo sản phẩm phân tích, không thực hiện khoản thu hoặc hoàn nào.

### Bài 1. Đã thu đủ, giảm trách nhiệm hai bên

Hồ sơ `BT-01` có tổng chi phí gốc 1.000.000 đồng. Trách nhiệm người bệnh 400.000, bảo hiểm 600.000; hai phần đều đã được thu đủ và xác nhận. Nguồn thu phần người bệnh là người đại diện `ND-B1`. Điều chỉnh được duyệt giảm trách nhiệm người bệnh 80.000 và bảo hiểm 120.000. Chưa có hoàn hoặc giữ chỗ.

**Đầu ra:** Lập bảng trách nhiệm mới, thu ròng, phải thu, phải hoàn từng bên; viết phương trình đối chiếu trước và sau khi mọi khoản hoàn được xác nhận. Liệt kê dữ kiện phải có trước khi gán người nhận phần hoàn cá nhân.

### Bài 2. Chưa thu đủ không có nghĩa được hoàn theo mức giảm

Hồ sơ `BT-02` có trách nhiệm gốc người bệnh 400.000, bảo hiểm 600.000; đã thu xác nhận lần lượt 400.000 và 400.000. Điều chỉnh đã duyệt giảm trách nhiệm người bệnh 80.000 và bảo hiểm 120.000. Chưa có hoàn hoặc giữ chỗ. Không có căn cứ cho phép bù trừ giữa hai bên.

**Đầu ra:** Tính mức giảm tổng, phải hoàn và phải thu từng bên. Viết phương trình tổng trước và sau khi xác nhận khoản hoàn hợp lệ. Giải thích vì sao tổng thu bằng tổng trách nhiệm mới vẫn chưa chứng minh hồ sơ tất toán.

### Bài 3. Giữ chỗ và kết quả đến lặp

Hồ sơ `BT-03` chỉ có một tiểu khoản cá nhân: trách nhiệm mới 450.000, thu xác nhận 700.000. Lần xử lý `XL-3A` đã hoàn xác nhận 100.000; lần `XL-3B` đang giữ chỗ hợp lệ 150.000, chưa có kết quả cuối. Sau đó nhận lại thông điệp thành công cũ của `XL-3A`; tiếp đến nhận xác nhận thành công khớp số tiền và tham chiếu của `XL-3B`. Không có thay đổi trách nhiệm.

**Đầu ra:** Lập bảng `H/E/A/F/Q` ở ba mốc: ban đầu, sau thông điệp lặp, sau kết quả `XL-3B`. Tính số còn có thể lập xử lý mới tại từng mốc; nêu dấu vết giữ lại và lý do không tạo lần 150.000 thứ hai.

### Bài 4. Phiên bản mới sau một phần hoàn và giới hạn quyền

Hồ sơ `BT-04` ở `PB-Xv2` có trách nhiệm người bệnh 360.000, bảo hiểm 600.000; đã thu xác nhận lần lượt 400.000 và 500.000. Phần cá nhân đã hoàn xác nhận 40.000, bảo hiểm chưa hoàn; không có giữ chỗ. Một phiên bản kết quả `KQ-Xv2` được ghi nhận trong luồng kết quả riêng. Ngoài ra, bài cung cấp **quyết định tài chính riêng đã duyệt** `DC-X3` cho `PB-Xv3`: trách nhiệm người bệnh 380.000 và bảo hiểm 580.000. Chưa có khoản thu hoặc hoàn mới.

Nhân sự `NV-X` chỉ được xem bảng số dư, đề nghị ghi đè `PB-Xv2`, xóa hoàn 40.000 rồi đánh dấu toàn hồ sơ tất toán.

**Đầu ra:** Lập bảng số dư từng bên theo `PB-Xv3`, giữ đúng thu và hoàn thực tế. Viết ba tiêu chí nghiệm thu Given–When–Then về quyền của `NV-X`, phiên bản tài chính và kết luận công nợ. Nêu tối thiểu năm trường lưu vết; phân biệt vai trò của `KQ-Xv2` với `DC-X3`.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

### Bài 1

| Tiểu khoản | Trách nhiệm mới | Thu ròng trước hoàn | Phải thu | Phải hoàn |
|---|---:|---:|---:|---:|
| Người bệnh | 320.000 | 400.000 | 0 | 80.000 |
| Bảo hiểm | 480.000 | 600.000 | 0 | 120.000 |
| Tổng | 800.000 | 1.000.000 | 0 | 200.000 |

Trước hoàn: `800.000 = 1.000.000 + 0 − 200.000`. Sau xác nhận hoàn 200.000: thu ròng 800.000, phương trình `800.000 = 800.000 + 0 − 0`; từng bên đều hết phải thu và phải hoàn. Hai bên đã thu đủ nên mức giảm trở thành số dư thừa tương ứng.

Trước khi gán người nhận phần cá nhân, cần chứng từ nguồn, chủ thể nộp `ND-B1`, phần thu phân bổ vào tiểu khoản, căn cứ xác minh người nhận và chủ thể có quyền duyệt. Mã hồ sơ người bệnh không chứng minh quyền nhận của chính người bệnh.

### Bài 2

Trách nhiệm mới vẫn là 320.000 của người bệnh và 480.000 của bảo hiểm, tổng 800.000. Tiểu khoản cá nhân có `E=400.000, A=0, F=80.000`; tiểu khoản bảo hiểm có `E=400.000, A=80.000, F=0`.

Mức giảm 200.000 gồm 80.000 phải hoàn cá nhân và 120.000 giảm nợ bảo hiểm từ 200.000 còn 80.000. Không có hoàn bảo hiểm vì họ chưa nộp vượt trách nhiệm mới.

Trước hoàn: `800.000 = 800.000 + 80.000 − 80.000`. Sau xác nhận hoàn 80.000: `800.000 = 720.000 + 80.000 − 0`. Tổng thu trước hoàn bằng tổng trách nhiệm mới chỉ là sự trùng số tổng hợp; từng bên vẫn có quyền và nghĩa vụ khác nhau, không tự bù trừ.

### Bài 3

| Mốc | H | E = C − H | A | F | Q | Có thể lập mới |
|---|---:|---:|---:|---:|---:|---:|
| Ban đầu | 100.000 | 600.000 | 0 | 150.000 | 150.000 | 0 |
| Sau thông điệp lặp của XL-3A | 100.000 | 600.000 | 0 | 150.000 | 150.000 | 0 |
| Sau xác nhận XL-3B | 250.000 | 450.000 | 0 | 0 | 0 | 0 |

Phương trình trước và sau thông điệp lặp là `450.000 = 600.000 + 0 − 150.000`. Sau xác nhận cuối: `450.000 = 450.000 + 0 − 0`. Khi ghi nhận kết quả `XL-3B`, phần giữ chỗ tương ứng được kết thúc cùng việc tăng `H`, không giữ lại `Q=150.000`.

Giữ mã thông điệp, mã lần xử lý, nguồn thu, số tiền, kết quả đã ghi và kết luận thông điệp lặp; với kết quả mới giữ thêm căn cứ đối chiếu và người ghi nhận. Không tạo lần thứ hai vì toàn bộ 150.000 còn phải hoàn đã có giữ chỗ hợp lệ, chưa phải một nghĩa vụ mới.

### Bài 4

| Tiểu khoản | B mới | C | H giữ nguyên | E | A | F |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 380.000 | 400.000 | 40.000 | 360.000 | 20.000 | 0 |
| Bảo hiểm | 580.000 | 500.000 | 0 | 500.000 | 80.000 | 0 |
| Tổng | 960.000 | 900.000 | 40.000 | 860.000 | 100.000 | 0 |

Phương trình: `960.000 = 860.000 + 100.000 − 0`. Không xóa hoàn 40.000: đó là sự kiện đã được xác nhận, còn phiên bản mới chỉ thay đổi trách nhiệm. Phần phải thu mới là kết quả đối chiếu trong mô hình, không tự trao quyền thực hiện thu thật.

- **Cho** `NV-X` chỉ có quyền xem, **khi** yêu cầu ghi đè hoặc xóa dữ liệu, **thì** thay đổi không có hiệu lực và có dấu vết từ chối, không cần mở dữ liệu chuyên môn để xử lý quyền.
- **Cho** `DC-X3` riêng đã duyệt, **khi** ghi nhận phân bổ mới bởi vai trò có quyền, **thì** tạo `PB-Xv3` liên kết `PB-Xv2/DC-X3`, giữ lịch sử và khoản hoàn 40.000 đã xác nhận. `KQ-Xv2` không tự làm phát sinh điều chỉnh tài chính.
- **Cho** bảng số dư trên, **khi** chốt trạng thái, **thì** ghi không còn phải hoàn nhưng còn phải thu 100.000 theo hai bên, không ghi toàn hồ sơ tất toán.

Lưu tối thiểu: mã sự kiện, chủ thể/vai trò, thời điểm, đối tượng tác động, phiên bản trước/sau, căn cứ `DC-X3`, lý do, kết quả cho phép/từ chối. Chỉ lưu tham chiếu cần thiết, không đưa nội dung kết quả chuyên môn hoặc thông tin nguồn tiền bí mật vào dấu vết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bốn vai trò ở mục 2 cần được lưu riêng, dù có trường hợp chúng cùng thuộc một người?
2. Thông tin bảo hiểm chấp nhận chi trả khác gì khoản thu được xác nhận khi tính `C_i`?
3. Một tiểu khoản có thể đồng thời có `A_i > 0` và `F_i > 0` theo công thức trong bài không? Tổng hồ sơ nhiều bên thì sao?
4. Có hai lịch hẹn trùng và một quyết định hủy chỉ định thì đã đủ kết luận có khoản hoàn trùng chưa?
5. Nhật ký truy cập có thay được bảng đối chiếu thu ròng không? Vì sao?
6. Vì sao một phiên bản kết quả mới không tự thay phiên bản phân bổ trách nhiệm tài chính?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Chúng trả lời bốn câu hỏi khác nhau: ai hưởng dịch vụ, ai chịu phí, tiền đến từ ai và căn cứ nào xác định người nhận. Lưu riêng giúp không gán nhầm quyền nhận khi người đại diện hoặc tổ chức thanh toán thay.
2. Chấp nhận chi trả là thông tin trách nhiệm/quyết định xét quyền lợi, không chứng minh đã thu. `C_i` chỉ gồm phần tiền đã thu xác nhận và phân bổ đúng tiểu khoản nên không tăng chỉ vì có phản hồi chấp nhận.
3. Không thể ở cùng một tiểu khoản tại cùng mốc vì `B_i−E_i` không thể vừa dương vừa âm. Ở tổng nhiều bên, một bên thừa và bên khác thiếu nên tổng `A` và tổng `F` có thể cùng lớn hơn 0; không được xóa nhau khi chưa có căn cứ bù trừ.
4. Chưa đủ. Lịch hẹn và chỉ định là đối tượng nghiệp vụ khác với chứng từ thu; phải truy dòng phí, thu xác nhận, phiên bản điều chỉnh và các nghĩa vụ đã có trước khi kết luận số dư hoặc trùng hoàn.
5. Không. Nhật ký chứng minh ai truy cập/thao tác và kết quả kiểm soát quyền, còn bảng đối chiếu chứng minh quan hệ số tiền theo chứng từ và phiên bản. Hai loại bằng chứng hỗ trợ nhau nhưng không thay nhau.
6. Hai đối tượng có vòng đời và căn cứ phê duyệt khác nhau. Chỉ một căn cứ tài chính riêng hợp lệ mới thay trách nhiệm trong bài; liên kết phiên bản để truy vết, không suy diễn ý nghĩa chuyên môn hoặc tự đổi số tiền từ kết quả mới.

</details>

## Checklist trước khi xuất bản

- [ ] Tách người bệnh, bên chịu chi phí, chủ thể nguồn thu và người nhận có căn cứ; trường hợp thiếu căn cứ không được tự gán.
- [ ] Mỗi khoản điều chỉnh truy được dòng phí, lượt, phiên bản phân bổ trước/sau và quyết định đã duyệt.
- [ ] Chỉ đưa thu đã xác nhận, được phân bổ đúng tiểu khoản vào `C_i`; không cộng phản hồi chấp nhận bảo hiểm như tiền thu.
- [ ] Tính và kiểm tra `B_i = E_i + A_i − F_i` cho từng bên lẫn tổng ở mọi mốc báo cáo.
- [ ] Giữ nguyên tổng phân bổ nguồn thu; có quy tắc làm tròn cụ thể nếu dữ kiện sinh phần lẻ.
- [ ] Tách `H_i` và `Q_i`; phần đang chờ vẫn mở, không vượt nghĩa vụ và không được dùng để tạo lần trùng.
- [ ] Thông điệp kết quả lặp không làm tăng hoàn; thông tin trái ngược chuyển rà soát và giữ lịch sử.
- [ ] Kiểm tra quyền xem, sửa, duyệt độc lập; ghi chủ thể, phiên bản, căn cứ và kết quả kiểm soát mà không lộ dữ liệu bí mật.
- [ ] Hồ sơ gộp giữ liên kết mã cũ và chứng từ gốc; không nhân đôi nghĩa vụ chỉ vì đổi mã hoặc có lịch trùng.
- [ ] Phân biệt nghĩa vụ hoàn đã đối chiếu với hồ sơ còn công nợ; kết quả mới không tự thay căn cứ tài chính.
- [ ] Toàn bộ tình huống chỉ dùng sổ giả lập, không có tài khoản thật, chỉ dẫn xử lý thuốc, chẩn đoán, điều trị hay thao tác thanh toán thật.

## Kết luận

Muốn hoàn đúng trong mô hình nghiệp vụ, phải trả lời riêng ba câu hỏi: **trách nhiệm của ai giảm, tiền thực tế đã đến từ nguồn nào, và số nào còn phải thu hoặc phải hoàn sau điều chỉnh**. Một khoản giảm 600.000 có thể chỉ tạo 300.000 phải hoàn bằng tiền và giảm 300.000 công nợ. Hoàn xong cũng không đồng nghĩa toàn hồ sơ đã tất toán. Giữ riêng từng vai trò, từng nguồn thu và từng phiên bản là điều giúp các kết luận đó kiểm chứng được.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tham chiếu khái niệm trao đổi dữ liệu. Chúng không quy định ai đương nhiên được nhận hoàn, tỷ lệ điều chỉnh của ví dụ hoặc điều kiện hoàn trả tại một cơ sở cụ thể.

- [HL7 FHIR R4 — Coverage](https://hl7.org/fhir/R4/coverage.html): mô tả thông tin bao phủ/quyền lợi và các chủ thể liên quan. Thông tin bao phủ không thay thế bằng chứng tiền đã thu.
- [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): mô tả chi tiết thanh toán và phân bổ vào các khoản liên quan. Phần ranh giới tài nguyên phân biệt phản hồi chấp nhận chi trả với việc thanh toán đã xảy ra; điều này hỗ trợ việc tách trách nhiệm và thu thực tế trong bài.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo mô hình ghi nhận sự kiện kiểm tra quyền truy cập và thao tác dữ liệu. Nhật ký sự kiện không tự thay cho sổ tài chính và bảng đối chiếu số dư.

Mô hình tiểu khoản, công thức, nhãn trạng thái và quy tắc phân bổ nguồn thu trong bài là thiết kế giảng dạy riêng, không phải ánh xạ FHIR hoàn chỉnh.
