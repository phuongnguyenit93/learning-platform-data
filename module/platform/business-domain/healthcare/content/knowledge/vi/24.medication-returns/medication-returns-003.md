# Liên kết phiếu trả với lần cấp và dòng thuốc gốc

> **Trọng tâm bài học:** Truy nguyên từng phần lượng trên phiếu điều chỉnh tới đúng lần cấp lịch sử, dòng nguồn bất biến và phiên bản bằng chứng. **Nguyên tắc cốt lõi:** Mỗi phân bổ phải giữ được lượng, dòng phí và phần nghĩa vụ từng bên của chính nguồn đó; đúng mã danh mục hoặc đúng tổng tiền chưa đủ để chứng minh liên kết đúng.

> **Phạm vi bài học:** Phân tích liên kết dữ liệu giữa một phiếu điều chỉnh có nhãn nghiệp vụ “phiếu trả” và các sự kiện cấp đã có trong sổ lịch sử. Toàn bộ mã, lượng và số tiền dưới đây là giả lập. “Lượng” chỉ là đơn vị dữ liệu trừu tượng **U**, không biểu thị dạng bào chế hay liều dùng. Bài không mô tả tiếp nhận hiện vật, đánh giá chất lượng, sử dụng lại, xử lý vật phẩm, chẩn đoán, điều trị hoặc quyết định pháp lý. Ghi nhận một liên kết hợp lệ trong sổ dữ liệu không phải là xác nhận một hoạt động thực tế được phép diễn ra.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. **Phân biệt** hồ sơ người bệnh, lịch hẹn, lượt, yêu cầu nguồn, lần cấp lịch sử, dòng nguồn và phân bổ điều chỉnh.
2. **Thiết kế** bộ tham chiếu có phạm vi đơn vị/hệ thống, ID sự kiện, ID dòng, phiên bản bằng chứng và dòng tính phí.
3. **Tính toán** lượng còn lại ở từng nguồn và phần giảm nghĩa vụ NB/BH theo các mức phí lịch sử giả lập.
4. **Kiểm chứng** các nhánh vượt lượng, gửi lặp, nguồn đổi phiên bản và sửa liên kết sau ghi sổ bằng kết quả mong đợi cụ thể.
5. **Xác định** quyền theo thao tác và bằng chứng cần giữ khi gộp định danh, xét duyệt hoặc đối chiếu tài chính mà không suy ra giao dịch tiền.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một hồ sơ người bệnh có thể liên quan đến nhiều lượt khám; một yêu cầu nguồn có thể xuất hiện trong nhiều lần cấp đã ghi nhận. Ngay trong một lần cấp, hai dòng có thể cùng mã danh mục nhưng khác nguồn tính phí. Vì vậy, phiếu chỉ ghi mã người bệnh và mã danh mục không đủ để xác định dòng lịch sử cần đối chiếu.

Ví dụ, hai sự kiện C01 và C02 cùng có mã trừu tượng A nhưng:

- C01/L01 có lượng gốc 12 U và mức phí giả lập 20.000 đồng/U.
- C02/L01 có lượng gốc 8 U và mức phí giả lập 25.000 đồng/U.
- Lượng đã liên kết điều chỉnh trước đó và phần trách nhiệm tài chính cũng khác nhau.

Nếu phiếu mới ghi “A, 5 U” mà không có phân bổ về từng dòng nguồn, báo cáo có thể giảm đúng tổng lượng nhưng giảm sai số tiền hoặc sai bên chịu phí.

## 2. Tách rõ các đối tượng trong chuỗi dữ liệu

Không dùng một trường “mã hồ sơ” để thay cho mọi đối tượng.

| Đối tượng | Ý nghĩa trong bài | Không được dùng thay cho |
|---|---|---|
| Hồ sơ người bệnh P01 | Danh tính nghiệp vụ của một người trong tập dữ liệu giả lập | Mã một lần cấp |
| Lịch hẹn H01 | Đăng ký một khoảng lịch | Bằng chứng một sự kiện đã được ghi sổ |
| Lượt khám V01 | Ngữ cảnh hoạt động của một lượt | Mã dòng lịch sử |
| Yêu cầu nguồn O01 | Yêu cầu nghiệp vụ liên quan tới các sự kiện cấp | Sự kiện C01 hoặc C02 |
| Sự kiện cấp C01 | Một lần cấp đã tồn tại trong sổ lịch sử | Toàn bộ các lần của O01 |
| Dòng nguồn C01/L01 | Dòng chi tiết cụ thể thuộc sự kiện C01 | Mã danh mục A |
| Phiếu điều chỉnh R01 | Đầu chứng từ liên kết điều chỉnh dữ liệu | Bằng chứng đã hoàn tiền |
| Dòng phiếu R01/RL01 | Nội dung lượng cần phân bổ về nguồn | Một nguồn duy nhất trong mọi trường hợp |
| Phân bổ AL01 | Một liên kết mang lượng từ dòng phiếu tới đúng một dòng nguồn | Ghi chú văn bản tự do |
| Kết quả nghiệp vụ K01 | Một đối tượng kết quả của quy trình khác nếu có | Mã yêu cầu nguồn hay mã lần cấp |
| Bút toán tài chính F01 | Ghi nhận tác động tiền theo nguồn tính phí | Trạng thái liên kết của R01 |

Một lịch hẹn bị đặt trùng có thể làm xuất hiện hai bản ghi tiếp nhận cần đối chiếu, nhưng không cho phép hệ thống tùy ý coi hai sự kiện cấp là một. Tương tự, sửa phiên bản kết quả không tự làm thay đổi dòng cấp hoặc nghĩa vụ tiền. Muốn có tác động liên miền phải có quan hệ và sự kiện điều chỉnh rõ ràng.

Tham khảo mô hình dữ liệu: HL7 FHIR R4 phân biệt sự kiện MedicationDispense với yêu cầu nguồn, đồng thời có các tham chiếu riêng cho đối tượng và ngữ cảnh lượt. Sự phân biệt này hữu ích khi thiết kế liên kết sự kiện, không phải một quy trình hoàn trả hiện vật. [HL7 FHIR R4: MedicationDispense](https://www.hl7.org/fhir/R4/medicationdispense.html).

## 3. Định danh nguồn: chính xác hơn một mã hiển thị

### 3.1. Bộ khóa dùng để truy nguyên

Trong mô hình bài học, một tham chiếu dòng nguồn gồm:

| Thành phần | Ví dụ giả lập | Mục đích |
|---|---|---|
| Đơn vị sở hữu dữ liệu | ORG-01 | Tránh ghép nhầm dữ liệu giữa đơn vị |
| Hệ thống phát hành | SYS-A | Phân biệt hai hệ thống cùng sinh số C01 |
| ID sự kiện nguồn | C01 | Xác định đúng lần cấp lịch sử |
| ID dòng nguồn bất biến | L01 | Xác định dòng, không phụ thuộc thứ tự hiển thị |
| Phiên bản bằng chứng | v1 | Biết nội dung nguồn nào đã được dùng khi ghi sổ |
| ID dòng tính phí nguồn | CH01 | Truy ra mức phí và bên chịu phí gắn với nguồn |

Các mã hiển thị như “Phiếu 001”, số thứ tự hàng 1, hoặc tên hiển thị của danh mục không phải khóa đủ mạnh. Sau khi sắp xếp lại bảng, hàng số 1 có thể là đối tượng khác.

Khóa định danh dòng và phiên bản bằng chứng phục vụ hai việc khác nhau:

- **Khóa dòng bất biến** gom mọi tác động lên cùng một dòng nghiệp vụ.
- **Phiên bản** cho biết trạng thái dữ liệu được dùng làm bằng chứng tại một thời điểm.

Không tạo một hạn mức lượng mới cho mỗi phiên bản v1, v2 của cùng một dòng. Nếu coi mỗi phiên bản là một dòng độc lập, cùng một lượng gốc có thể bị phân bổ nhiều lần.

### 3.2. Mã danh mục chỉ giúp đối chiếu thuộc tính

Mã A cho biết hai bản ghi có cùng nhãn phân loại trong tập dữ liệu. Nó không chứng minh rằng chúng cùng lần cấp, cùng lượt, cùng mức phí hoặc cùng bên chịu phí.

Khi tên danh mục đổi sau này, màn hình có thể hiển thị cả:

- Tên hiện tại, để hỗ trợ tìm kiếm.
- Mã và nhãn chụp tại thời điểm ghi nhận nguồn, để tái dựng lịch sử.

Việc đổi tên không được âm thầm chuyển AL01 từ C01/L01 sang C02/L01.

### 3.3. Hồ sơ trùng đã được gộp

Giả sử sự kiện gốc tham chiếu P-OLD, còn hồ sơ chính hiện tại là P01. Liên kết có thể được đối chiếu qua ánh xạ định danh đã được con người phê duyệt và có nhật ký, nhưng:

- Giữ P-OLD trong bằng chứng lịch sử của sự kiện.
- Hiển thị P01 như danh tính chính hiện tại khi người xem có quyền.
- Lưu tham chiếu quyết định gộp để giải thích vì sao hai mã được xem là cùng người.
- Không dùng thao tác gộp hồ sơ để gộp các lần cấp hay các hạn mức dòng.

Nếu chưa có ánh xạ được xác nhận, phiếu ở trạng thái chờ làm rõ dữ liệu. Không suy đoán bằng tên, số điện thoại hay ngày sinh giống nhau.

## 4. Mô hình liên kết ở cấp dòng

### 4.1. Đầu phiếu, dòng phiếu và phân bổ

Đề xuất mô hình riêng cho tình huống học tập:

| Nhóm dữ liệu | Trường cốt lõi | Ý nghĩa |
|---|---|---|
| Đầu phiếu | return_id, org_id, subject_id, state, version | Nhận diện phiếu và trạng thái dữ liệu |
| Dòng phiếu | return_line_id, return_id, item_code, requested_qty, unit_code | Lượng dữ liệu cần có nguồn giải thích |
| Phân bổ nguồn | allocation_id, return_line_id, source_event_id, source_line_id, source_version, allocated_qty | Chỉ rõ lượng nào thuộc dòng nguồn nào |
| Bằng chứng nguồn | source_system, source_org_id, snapshot_ref, recorded_at | Tái dựng thông tin đã được đối chiếu |
| Quan hệ tài chính | source_charge_line_id, adjustment_ref, settlement_ref | Tách điều chỉnh nghĩa vụ với thanh toán |
| Kiểm soát thay đổi | created_by, reviewed_by, reason_code, correlation_id, reverses_id | Ai tạo, ai duyệt, vì sao sửa và liên hệ với sự kiện trước |

Tên trường là minh họa mô hình nội bộ, không phải cấu trúc API FHIR bắt buộc.

Một đầu phiếu có nhiều dòng. Một dòng phiếu có thể có nhiều phân bổ, nhưng **mỗi phân bổ chỉ trỏ tới đúng một dòng nguồn**. Một dòng nguồn có thể xuất hiện trong nhiều phiếu theo thời gian, miễn tổng tác động hiệu lực không vượt giới hạn dữ liệu của dòng đó.

```mermaid
flowchart LR
    P["Hồ sơ P01"] --> V["Lượt V01"]
    V --> O["Yêu cầu O01"]
    O --> C1["Sự kiện C01"]
    O --> C2["Sự kiện C02"]
    C1 --> L1["Dòng C01/L01"]
    C2 --> L2["Dòng C02/L01"]
    R["Phiếu R01"] --> RL["Dòng R01/RL01"]
    RL --> A1["Phân bổ AL01: 2 U"]
    RL --> A2["Phân bổ AL02: 3 U"]
    A1 --> L1
    A2 --> L2
    L1 --> F1["Dòng phí CH01"]
    L2 --> F2["Dòng phí CH03"]
```

Sơ đồ mô tả quan hệ truy nguyên dữ liệu, không mô tả luồng vật phẩm.

### 4.2. Một dòng phiếu lấy nguồn từ nhiều lần

R01/RL01 có lượng 5 U, trong đó 2 U liên kết C01/L01 và 3 U liên kết C02/L01. Không nén hai phân bổ thành một chuỗi “C01, C02” trong ô ghi chú, vì sẽ mất lượng tương ứng từng nguồn.

Nếu nguồn thuộc hai đơn vị sở hữu khác nhau, thiết kế bài học này không cho gộp vào một phiếu. Phải đưa trường hợp sang đối chiếu dữ liệu giữa đơn vị; không tự bỏ qua ranh giới quyền truy cập.

Một phiếu chỉ có thể gộp các nguồn trong phạm vi đã xác định của bài: cùng đơn vị, cùng người được xác nhận, cùng lượt V01. Trường hợp khác lượt cần mô hình nghiệp vụ riêng, không mặc nhiên được chấp nhận vì cùng P01.

## 5. Lượng gốc, lượng đã liên kết và lượng còn lại

### 5.1. Quy ước sổ dữ liệu

Đối với mỗi dòng nguồn s:

```text
Q_goc(s) = lượng gốc hợp lệ của dòng theo chuỗi phiên bản đã được đối chiếu

Q_da_lien_ket(s) =
    tổng lượng của các phân bổ đã ghi sổ
    - tổng lượng của các bút toán đảo hợp lệ tham chiếu chính các phân bổ đó

Q_con_lai(s) = Q_goc(s) - Q_da_lien_ket(s)

Điều kiện cho một phân bổ mới:
0 < Q_moi(s) <= Q_con_lai(s)
```

Trong bài không có quy đổi đơn vị; nguồn và phân bổ phải cùng mã đơn vị U. Không cộng lượng của A với lượng của B để kiểm tra giới hạn một dòng.

Ví dụ, C01/L01 có 12 U, đã có phân bổ hiệu lực 3 U, nên còn 9 U trước phiếu mới. Nguồn C02/L01 có 8 U, đã có 2 U, nên còn 6 U. Tổng còn lại của hai nguồn cùng A có thể hiển thị là 15 U để tham khảo, nhưng từng phân bổ vẫn phải thỏa giới hạn riêng.

Phiếu nháp chưa tạo tác động sổ. Thiết kế tối giản của bài không giữ chỗ lượng cho bản nháp, vì vậy lượng còn lại hiển thị ở màn hình chỉ là ảnh chụp tại thời điểm đọc. Đến thời điểm ghi sổ phải đối chiếu lại.

### 5.2. Điều kiện tại dòng phiếu

Một dòng đủ liên kết khi:

```text
Tong_luong_phan_bo_cua_dong = requested_qty
```

- Tổng nhỏ hơn lượng dòng: còn phần chưa xác định nguồn.
- Tổng lớn hơn lượng dòng: phân bổ thừa.
- Tổng bằng lượng dòng: mới chỉ đạt điều kiện tổng, vẫn cần đúng nguồn, quyền, đơn vị và phiên bản.

Không cho ghi sổ một phần rồi gắn trạng thái “hoàn tất” cho cả dòng. Nếu nghiệp vụ yêu cầu ghi một phần, cần tách phần đó thành dòng hoặc phiếu riêng, với lượng và trạng thái rõ ràng.

### 5.3. Hai yêu cầu đồng thời

Nếu C01/L01 còn 9 U, hai phiên thao tác cùng đọc 9 U rồi lần lượt đề nghị 6 U và 5 U, không thể chấp nhận cả hai dựa trên màn hình cũ.

Yêu cầu nghiệp vụ của hệ thống là: kiểm tra lại lượng còn lại và tạo tác động sổ trong cùng một quyết định ghi nhận nhất quán. Sau khi một yêu cầu 6 U được ghi sổ, yêu cầu 5 U phải gặp kết quả xung đột vì chỉ còn 3 U.

Thông báo cần nêu ID dòng bị xung đột, lượng mới nhất mà người dùng được quyền xem và việc cần chỉnh lại phiếu. Không tự đổi nguồn sang C02 để vượt qua xung đột.

## 6. Sản phẩm mẫu: phân bổ nhiều nguồn, giữ đúng trách nhiệm tiền

### 6.1. Dữ kiện nguồn

Bối cảnh: đơn vị ORG-01, hệ thống SYS-A, hồ sơ P01, lượt V01, yêu cầu nguồn O01. Tất cả các dòng sau là bản ghi lịch sử giả lập đã ghi sổ và cùng đơn vị dữ liệu U.

NB là bên người bệnh, BH là bên bảo hiểm giả lập. Các phần tiền đã được cho sẵn trong dữ liệu học tập, không đại diện chính sách quyền lợi thực tế.

| Dòng nguồn | Mã trừu tượng | Lượng gốc U | Phí/U | NB/U | BH/U | Phân bổ điều chỉnh cũ còn hiệu lực |
|---|---|---:|---:|---:|---:|---:|
| C01/L01, v1, CH01 | A | 12 | 20.000 | 8.000 | 12.000 | 3 U |
| C01/L02, v1, CH02 | B | 5 | 10.000 | 4.000 | 6.000 | 0 U |
| C02/L01, v1, CH03 | A | 8 | 25.000 | 10.000 | 15.000 | 2 U |

Phiếu R01 gồm:

- RL01: mã A, 5 U.
- RL02: mã B, 1 U.

Người lập đề xuất ba phân bổ dữ liệu:

| Phân bổ | Dòng phiếu | Dòng nguồn | Lượng U | Số tiền giảm nghĩa vụ NB | Số tiền giảm nghĩa vụ BH | Tổng giảm nghĩa vụ |
|---|---|---|---:|---:|---:|---:|
| AL01 | R01/RL01 | C01/L01 v1 | 2 | 16.000 | 24.000 | 40.000 |
| AL02 | R01/RL01 | C02/L01 v1 | 3 | 30.000 | 45.000 | 75.000 |
| AL03 | R01/RL02 | C01/L02 v1 | 1 | 4.000 | 6.000 | 10.000 |
| Tổng | | | | 50.000 | 75.000 | 125.000 |

Không cộng cột lượng của A và B thành một chỉ tiêu nghiệp vụ chung. Hàng tổng chỉ tổng hợp tiền.

Mô hình giản lược giả định mỗi dòng nguồn có phí tuyến tính và phần NB/BH theo U cố định, không có thuế, chiết khấu, làm tròn hay phần phí độc lập. Khi dữ liệu thực tế có các thành phần đó, phải bổ sung quy tắc phân bổ riêng thay vì lấy công thức của bài làm mặc định.

### 6.2. Kết quả đối chiếu lượng

| Dòng nguồn | Gốc U | Đã liên kết trước R01 | Liên kết mới | Đã liên kết sau R01 | Còn lại |
|---|---:|---:|---:|---:|---:|
| C01/L01 | 12 | 3 | 2 | 5 | 7 |
| C01/L02 | 5 | 0 | 1 | 1 | 4 |
| C02/L01 | 8 | 2 | 3 | 5 | 3 |

RL01 đạt 2 + 3 = 5 U. RL02 đạt 1 U. Mỗi phân bổ mới cũng nằm trong giới hạn của dòng nguồn tương ứng.

Nếu người dùng đổi AL01 thành 10 U nhưng giữ RL01 ở 5 U, hệ thống có hai lý do từ chối độc lập: vượt lượng còn lại 9 U của C01/L01 trước R01, và làm tổng phân bổ RL01 thành 13 U.

### 6.3. Kết quả đối chiếu nghĩa vụ tiền

| Mốc dữ liệu | Tổng nghĩa vụ | NB chịu | BH chịu |
|---|---:|---:|---:|
| Ba dòng nguồn ban đầu | 490.000 | 196.000 | 294.000 |
| Các điều chỉnh cũ | Giảm 110.000 | Giảm 44.000 | Giảm 66.000 |
| Trước R01 | 380.000 | 152.000 | 228.000 |
| R01 | Giảm 125.000 | Giảm 50.000 | Giảm 75.000 |
| Sau R01 | 255.000 | 102.000 | 153.000 |

Đối chiếu: 102.000 + 153.000 = 255.000.

Các số trên là **nghĩa vụ tiền trong sổ mô phỏng**. Không có dữ kiện NB đã nộp bao nhiêu hoặc BH đã thanh toán bao nhiêu, nên không thể kết luận số tiền mặt cần hoàn cho mỗi bên.

Nếu một dòng gốc đã thu tiền, việc giảm nghĩa vụ có thể tạo khoản cần đối chiếu với thanh toán, nhưng không tự tạo giao dịch hoàn tiền. Dòng điều chỉnh cần giữ tham chiếu CH01/CH02/CH03; chứng từ hoàn tiền, nếu được mô hình hóa ở bài khác, phải có ID, quyền phê duyệt và kết quả riêng.

Điểm thiết kế quan trọng: cùng mã A nhưng hai mức phí khác nhau. Lấy 5 U nhân đơn giá hiện tại của danh mục sẽ làm mất nguồn gốc tài chính. Số giảm nghĩa vụ được suy ra từ từng nguồn lịch sử đã đối chiếu, không từ tên mã A.

### 6.4. Kịch bản đầu-cuối và đầu ra nghiệm thu

Giả định không có thay đổi đồng thời trong nhánh thành công. Tài khoản giả lập SIM-MAKER tạo R01 trong phạm vi ORG-01/SYS-A/P01/V01, nhập RL01–RL02 và AL01–AL03 như bảng trên. Hệ thống đối chiếu tổng từng dòng, lượng còn lại từng nguồn và phiên bản v1, rồi đưa phiếu từ DRAFT sang READY. SIM-REVIEWER là tài khoản khác, có quyền xét duyệt dữ liệu trong cùng phạm vi, xác nhận phiên bản phiếu vừa được kiểm tra. Khi nhận yêu cầu REQ-R01, hệ thống đối chiếu lại quyền, phiên bản và hạn mức tại thời điểm ghi sổ; chỉ khi tất cả còn phù hợp mới ghi đồng thời các phân bổ và tác động nghĩa vụ.

Đầu ra cần bàn giao cho người đối chiếu:

| Thành phần đầu ra | Giá trị sau lần ghi nhận thành công duy nhất |
|---|---|
| Phiếu và phạm vi | R01; ORG-01/SYS-A/P01/V01; trạng thái POSTED |
| Khóa nhận diện yêu cầu | ORG-01 + SYS-A + REQ-R01; lưu nội dung đã xác nhận để so sánh lần gửi lặp |
| Phân bổ hiệu lực | AL01: 2 U → C01/L01 v1/CH01; AL02: 3 U → C02/L01 v1/CH03; AL03: 1 U → C01/L02 v1/CH02 |
| Lượng còn lại theo nguồn | C01/L01: 7 U; C01/L02: 4 U; C02/L01: 3 U |
| Điều chỉnh nghĩa vụ R01 | NB giảm 50.000; BH giảm 75.000; tổng giảm 125.000 đồng giả lập |
| Nghĩa vụ còn lại | NB 102.000; BH 153.000; tổng 255.000 đồng giả lập |
| Đối chiếu thanh toán | Chưa đủ dữ kiện; chưa xác định khoản tiền cần hoàn, không tạo giao dịch tiền |
| Bằng chứng | Người lập SIM-MAKER; người duyệt SIM-REVIEWER; phiên bản phiếu đã duyệt; thời điểm ghi nhận do hệ thống cấp; tham chiếu nguồn v1 và các tác động nghĩa vụ liên hệ từng AL |

Các tiêu chí Given–When–Then sau là sản phẩm yêu cầu nghiệm thu, không phải chỉ dẫn thực hiện hoạt động thực tế:

| Mã | Given: dữ kiện | When: sự kiện dữ liệu | Then: kết quả kiểm chứng |
|---|---|---|---|
| AC01 | Ba nguồn và R01 đúng như mục 6.1; duyệt còn hiệu lực | Ghi nhận REQ-R01 lần đầu | Có đúng AL01–AL03 và các kết quả lượng/tiền trong bảng đầu ra; không có giao dịch tiền |
| AC02 | REQ-R01 đã thành công | Nhận lại cùng mã, cùng nội dung | Trả kết quả cũ; không thêm phân bổ hay giảm nghĩa vụ lần nữa |
| AC03 | R01 còn nháp; RL01 vẫn 5 U; C01/L01 còn 9 U | Đổi AL01 thành 10 U, AL02 vẫn 3 U | Nêu hai lỗi độc lập: nguồn vượt 1 U và tổng RL01 là 13 U thay vì 5 U; không ghi bất kỳ phần nào |
| AC04 | Phiếu vừa được duyệt nhưng lượng nguồn đã đổi bởi yêu cầu khác | Thử ghi sổ bằng ảnh chụp cũ | Kiểm tra lại, báo xung đột nếu không còn đủ lượng; không tự chuyển nguồn hoặc giữ kết quả “thành công” một phần |
| AC05 | Người nhập không được xem C02/L01 | Tra cứu nguồn đó | Không trả chi tiết người hay tiền ngoài quyền; lưu kết quả kiểm tra quyền cho vai trò kiểm toán thích hợp |

### 6.5. Vì sao chọn thiết kế này?

1. **Tách dòng phiếu khỏi phân bổ:** RL01 có hai nguồn nên cần AL01 và AL02 riêng. Cấu trúc này giải thích được cả 5 U và hai mức phí, thay vì chỉ lưu một tổng không thể truy nguyên.
2. **Giữ ID dòng cùng phiên bản bằng chứng:** ID dòng bảo vệ hạn mức chung qua v1/v2; phiên bản cho biết nội dung đã được duyệt. Nhờ vậy thay đổi tên hay phiên bản không tự tạo thêm lượng được phân bổ.
3. **Ghi nhận nhất quán và kiểm tra lại:** lượng hiển thị lúc tạo nháp có thể cũ. Quyết định ghi sổ phải kiểm chứng lại và tránh chỉ ghi một phần AL, vì phần còn lại có thể làm lệch nghĩa vụ NB/BH.
4. **Tách nghĩa vụ khỏi thanh toán:** chỉ có dữ kiện về dòng phí thì chỉ kết luận được nghĩa vụ. Một trạng thái POSTED không chứng minh NB/BH đã trả hoặc đã nhận lại tiền.

## 7. Luồng xử lý một liên kết dữ liệu

### 7.1. Các trạng thái riêng cho bài mô phỏng

| Trạng thái phiếu | Ý nghĩa dữ liệu | Tác động sổ |
|---|---|---|
| DRAFT | Chưa hoàn tất nội dung | Chưa |
| NEEDS_LINK | Thiếu hoặc mâu thuẫn tham chiếu nguồn | Chưa |
| READY | Đủ liên kết để chuyển xét duyệt dữ liệu | Chưa |
| POSTED | Đã ghi nhận các phân bổ và tác động liên quan | Có, đúng một lần |
| CANCELLED | Dừng phiếu trước khi ghi sổ | Không |
| REVERSED | Toàn bộ tác động của phiếu đã có sự kiện đảo được liên kết | Bằng không về tác động ròng của phiếu |

Đây là quy ước nội bộ của ca học tập, không phải bảng trạng thái chuẩn FHIR.

READY chỉ có nghĩa là đủ bằng chứng liên kết ở thời điểm kiểm tra. Nó không thay thế xác nhận quyền duyệt, không bảo đảm lượng còn lại chưa thay đổi, và không phải kết luận về bất kỳ hiện vật nào.

### 7.2. Các bước nghiệp vụ hệ thống cần hỗ trợ

1. **Xác định phạm vi truy cập:** đơn vị, người được xử lý, lượt và mục đích nghiệp vụ.
2. **Lấy tham chiếu nguồn:** hiển thị các dòng lịch sử trong phạm vi, kèm ID sự kiện và ID dòng.
3. **Gắn lượng phân bổ:** mỗi phần có đúng một dòng nguồn, một phiên bản bằng chứng và một lượng U.
4. **Đối chiếu liên kết:** cùng người đã xác nhận, đúng đơn vị/lượt, mã tương thích, cùng đơn vị lượng, nguồn còn hiệu lực.
5. **Xác nhận dữ liệu:** vai trò có thẩm quyền duyệt các liên kết và phần trách nhiệm tiền theo quy ước giả lập.
6. **Ghi sổ nhất quán:** đối chiếu lại phiên bản và lượng hiện tại, tạo tác động một lần, lưu người thao tác và bằng chứng.
7. **Công bố kết quả đối chiếu:** lượng liên kết, phần còn lại, tác động nghĩa vụ NB/BH và trạng thái xử lý tài chính riêng.

Trong ca này, mô hình giả định việc ghi các phân bổ và bút toán giảm nghĩa vụ trong sổ mô phỏng là một đơn vị nhất quán: hoặc ghi đủ, hoặc chưa ghi. Giao dịch tiền không nằm trong đơn vị đó. Nếu triển khai bằng nhiều hệ thống, cần trạng thái đối chiếu liên hệ thống thay vì thông báo “hoàn tất” khi mới có một phía thành công.

## 8. Liên kết sai, nguồn sửa và thông điệp lặp

### 8.1. Sửa trước và sau khi ghi sổ

Trước POSTED, người có quyền có thể sửa phân bổ, nhưng thay đổi sau xét duyệt phải làm mất hiệu lực xét duyệt cũ.

Sau POSTED, không ghi đè source_line_id của AL01. Khi phát hiện liên kết nhầm:

- Tạo sự kiện đảo tham chiếu AL01 và đúng các tác động tài chính của AL01.
- Ghi lý do, người xác nhận và liên hệ tới phiếu cần sửa.
- Nếu có phân bổ thay thế, ghi nó thành sự kiện mới sau khi đối chiếu nguồn lại.
- Giữ nguyên AL01 trong lịch sử để tái dựng được điều đã xảy ra.

Bút toán đảo làm triệt tiêu tác động sổ của liên kết cũ; không mang ý nghĩa có hành động vật lý ngược lại. Mỗi phân bổ chỉ được đảo trong giới hạn tác động còn hiệu lực. Không đảo hai lần cùng một lượng.

Trong mô hình trạng thái ở trên, REVERSED chỉ dùng khi đã đảo toàn bộ phiếu. Nếu chỉ sửa AL01, cần nhìn trạng thái hiệu lực ở cấp phân bổ và liên hệ tới phiên bản sửa; không dán nhãn cả R01 đã đảo toàn bộ.

### 8.2. Dòng nguồn có phiên bản mới

Nếu C01/L01 v2 xuất hiện sau khi R01 đã POSTED:

- R01 vẫn chỉ ra v1 là bằng chứng tại lúc ghi nhận.
- Bản đối chiếu hiện tại cho biết nguồn có v2.
- Thay đổi nhãn hiển thị không nhất thiết làm thay đổi tác động lượng.
- Nếu thay đổi lượng, bên chịu phí hoặc trạng thái hiệu lực, phải đưa quan hệ phụ thuộc vào đối chiếu có lưu vết.

Ví dụ, nguồn được điều chỉnh từ 12 U xuống 4 U trong khi đã có 5 U liên kết hiệu lực. Không đổi Q_con_lai thành 0 để che chênh lệch. Phải thể hiện xung đột 1 U, dừng liên kết mới trên nguồn đó và yêu cầu xử lý chuỗi điều chỉnh. Không viết lại lịch sử R01 để số liệu trông cân.

### 8.3. Nhận lại cùng yêu cầu

Dùng mã yêu cầu duy nhất trong phạm vi đơn vị và hệ thống phát hành để nhận diện lần gửi lặp:

- Cùng mã yêu cầu, cùng nội dung: trả lại kết quả ghi nhận đã có, không thêm AL01 lần hai.
- Cùng mã yêu cầu nhưng khác nguồn hoặc khác lượng: báo xung đột, không coi là lần gửi hợp lệ.
- Khác mã yêu cầu nhưng cùng nguồn: không mặc nhiên là trùng; phải xét bằng chứng và lượng còn lại.
- Hai hệ thống cùng dùng số R01: phân biệt bằng phạm vi nguồn, không tự gộp.

“Nhận đúng một lần” là yêu cầu về tác động nghiệp vụ, kể cả khi thông điệp được truyền lại nhiều lần.

## 9. Quyền truy cập và bằng chứng kiểm toán

### 9.1. Quyền gắn với thao tác và dữ liệu

| Vai trò giả lập | Có thể làm | Không mặc nhiên được làm |
|---|---|---|
| Người nhập dữ liệu | Tạo nháp, chọn nguồn trong phạm vi được giao | Xem mọi người bệnh hoặc tự duyệt phiếu của mình |
| Người duyệt liên kết | Xem bằng chứng cần thiết, xác nhận dữ liệu nguồn | Sửa sổ lịch sử đã ghi hoặc thực hiện giao dịch tiền |
| Vai trò tài chính | Đối chiếu dòng phí, nghĩa vụ và chứng từ thanh toán | Đổi mã dòng nguồn để điều chỉnh số tiền |
| Kiểm toán nội bộ | Đọc chuỗi sự kiện và bằng chứng trong phạm vi | Ghi sửa sự kiện đã có |

Trong mô hình học tập, người lập và người duyệt là hai tài khoản khác nhau. Đây là giả định kiểm soát của bài, không phải kết luận quy định áp dụng ở mọi đơn vị.

Nếu tài khoản không được xem C02/L01, giao diện không được tiết lộ người sở hữu hoặc chi tiết tiền của dòng đó chỉ qua thông báo lỗi. Thông báo có thể nói “Nguồn không tồn tại trong phạm vi được phép hoặc chưa đủ quyền”; nhật ký bảo mật dành cho người có quyền cần phân loại nguyên nhân chính xác.

Quyền xem hồ sơ hiện tại cũng không tự cấp quyền xem toàn bộ lịch sử trước gộp hồ sơ. Truy cập dữ liệu gốc vẫn cần kiểm tra phạm vi và mục đích.

### 9.2. Dấu vết cần giữ

Từ R01, người có quyền phải lần được tới:

1. Các dòng RL01, RL02 và các phân bổ AL01–AL03.
2. Sự kiện C01/C02, dòng nguồn bất biến và phiên bản được tham chiếu.
3. Các phân bổ cũ được dùng khi tính lượng còn lại.
4. Người tạo, người duyệt, thời điểm ghi nhận và mã yêu cầu liên quan.
5. Dòng tính phí gốc và tác động nghĩa vụ của từng bên.
6. Sự kiện đảo hoặc phiên bản sửa, nếu có.
7. Quyết định gộp định danh nếu nguồn còn mang mã người bệnh lịch sử.

Tách dấu vết “ai tạo hoặc sửa phiên bản bằng dữ liệu nào” khỏi dấu vết “ai đã truy cập hoặc thao tác hệ thống”. HL7 FHIR R4 mô tả Provenance cho nguồn gốc tạo/sửa phiên bản và phân biệt nó với AuditEvent theo dõi sự kiện. Đây là căn cứ tham khảo cho việc giữ hai nhóm bằng chứng, không phải yêu cầu phải sao chép nguyên mô hình vào bảng nội bộ. [HL7 FHIR R4: Provenance, Scope and Usage](https://www.hl7.org/fhir/R4/provenance.html#scope).

## 10. Các tình huống cần thể hiện trong yêu cầu nghiệm thu

| Tình huống | Kết quả mong đợi trong mô hình dữ liệu |
|---|---|
| RL01 phân bổ 2 U về C01/L01, 3 U về C02/L01 | Giữ hai liên kết riêng và ra đúng phần tiền 40.000 + 75.000 |
| Chỉ ghi mã A, không có ID dòng nguồn | Chưa đủ điều kiện ghi sổ |
| Chọn L01 nhưng không xác định C01 hay C02 | Báo thiếu định danh sự kiện |
| Cùng tên nhưng khác mã người, chưa có gộp được duyệt | Không tự ghép nguồn |
| P-OLD đã có ánh xạ được duyệt về P01 | Cho đối chiếu qua ánh xạ, giữ nguyên bằng chứng cũ |
| Một phân bổ vượt lượng còn lại riêng của nguồn | Từ chối dù tổng lượng các nguồn khác vẫn còn đủ |
| Đơn vị lượng không phải U | Chờ làm rõ, không tự quy đổi |
| Hai phiên cùng phân bổ vượt lượng còn lại | Chỉ ghi các yêu cầu còn thỏa giới hạn ở thời điểm ghi sổ |
| Gửi lặp cùng mã và nội dung | Tác động sổ chỉ có một lần |
| Cùng mã yêu cầu nhưng khác lượng | Báo xung đột nội dung |
| Sửa danh mục làm đổi tên hiển thị | Liên kết và bằng chứng lịch sử không đổi |
| Sửa nguồn làm lượng hiệu lực thấp hơn đã phân bổ | Hiện chênh lệch, chặn liên kết mới và lưu vết đối chiếu |
| Ghi nhận giảm nghĩa vụ sau khi nguồn đã có thu tiền | Không tự đánh dấu “đã hoàn tiền” |
| Đảo AL01 đã ghi sổ | Giữ AL01, thêm quan hệ đảo và triệt tiêu đúng tác động của nó |
| Nguồn thuộc đơn vị ngoài quyền | Không lộ dữ liệu và không tự nối liên kết xuyên đơn vị |

Các điểm nghiệm thu này kiểm tra tính toàn vẹn và khả năng truy nguyên của hồ sơ dữ liệu. Chúng không xác nhận chất lượng hay tình trạng của bất kỳ vật phẩm nào.

## Lỗi thường gặp và cách sửa

### Chỉ liên kết đầu phiếu với đầu lần cấp

**Biểu hiện sai:** R01 chỉ có nguồn C01, còn RL01 không có ID dòng và lượng phân bổ.

**Hậu quả:** Không biết 5 U thuộc dòng nào, không phân biệt được hai dòng cùng mã.

**Cách sửa:** Đặt liên kết ở cấp phân bổ tới dòng nguồn bất biến; đầu phiếu chỉ là nơi tổng hợp.

### Ghi danh sách nguồn trong một ô văn bản

**Biểu hiện sai:** Ghi “C01, C02” vào ghi chú của RL01 rồi coi như đã phân bổ 5 U.

**Hậu quả:** Có ID nguồn nhưng không biết lượng và tiền thuộc mỗi nguồn.

**Cách sửa:** Một phân bổ là một bản ghi có nguồn, lượng, phiên bản và quan hệ tiền rõ ràng.

### Lấy phiên bản nguồn mới nhất để tính lại mọi phiếu cũ

**Biểu hiện sai:** Khi nguồn có v2, thay v1 trong tất cả bằng chứng R01 mà không có sự kiện sửa.

**Hậu quả:** Báo cáo quá khứ thay đổi dù không có sự kiện điều chỉnh.

**Cách sửa:** Giữ bằng chứng phiên bản lúc ghi sổ; trình bày riêng đối chiếu hiện tại và các thay đổi sau đó.

### Coi lượng còn lại là một thuộc tính sửa tay

**Biểu hiện sai:** Sửa lượng còn lại thành 0 khi sổ đang lệch âm, không giữ sự kiện giải thích.

**Hậu quả:** Mất khả năng giải thích vì sao lượng thay đổi.

**Cách sửa:** Tính từ nguồn và chuỗi tác động hiệu lực; nếu lưu số tổng hợp để đọc nhanh, vẫn phải truy được về các sự kiện cấu thành.

### Gộp giảm nghĩa vụ, hoàn tiền và thay đổi nguồn thành một trạng thái

**Biểu hiện sai:** Dùng cờ “đã hoàn” cho cả liên kết dữ liệu, giảm nghĩa vụ và thanh toán.

**Hậu quả:** Phiếu báo “xong” dù tài chính chưa đối chiếu, hoặc người dùng sửa nguồn để làm tiền khớp.

**Cách sửa:** Tách trạng thái liên kết, trạng thái điều chỉnh nghĩa vụ và kết quả thanh toán. Các trạng thái liên hệ bằng ID, không thay thế nhau.

## Bài thực hành

Các bài dưới đây là bốn bộ dữ liệu độc lập, không cộng dồn với R01 hoặc với nhau. Chỉ xử lý hồ sơ/sổ mô phỏng; U luôn là đơn vị dữ liệu trừu tượng.

### Bài 1. Chọn đúng khóa nguồn

Trong ORG-T/SYS-T, cùng người P-T, lượt V-T có hai nguồn cùng mã A và đơn vị U: E10/L01 v1, CH10 còn 6 U; E11/L01 v1, CH11 còn 4 U. Dòng R-T/RL1 đề nghị 3 U, có bằng chứng chỉ về E11/L01 nhưng bản nháp chỉ lưu `source_line_id=L01`, không có sự kiện nguồn. Người lập có quyền xem cả hai nguồn; chưa có tác động sổ.

**Yêu cầu đầu ra:** Lập một bản ghi phân bổ đề xuất với đủ bộ khóa truy nguyên của mục 3.1, dòng đích và lượng; nêu trạng thái liên kết trước/sau khi bổ sung khóa. Giải thích vì sao không được chọn E10 dù nguồn đó còn nhiều lượng hơn. Không tính tiền vì đề không cho mức phí.

### Bài 2. Tách hai nguồn cùng mã, khác phí

Trong ORG-M/SYS-M/P-M/V-M, hai nguồn mã A, cùng U và đang hiệu lực: M01/L1 v1/CH-M1 có 6 U, đã phân bổ hiệu lực 1 U, phí 14.000 đồng/U (NB 5.000; BH 9.000); M02/L1 v1/CH-M2 có 4 U, đã phân bổ hiệu lực 1 U, phí 18.000 đồng/U (NB 7.000; BH 11.000). Không có giữ chỗ, thuế, chiết khấu hoặc làm tròn. R-M/RL1 cần 5 U; hai phân bổ dự kiến lấy 3 U từ M01/L1 và 2 U từ M02/L1. Quyền và phiên bản đều hợp lệ, không có thay đổi đồng thời.

**Yêu cầu đầu ra:** Lập bảng lượng còn lại trước/sau theo từng nguồn, bảng giảm nghĩa vụ NB/BH/tổng theo từng phân bổ và kết luận tổng dòng có khớp không. Nêu rõ có thể kết luận số tiền mặt cần hoàn hay chưa và thiếu loại dữ kiện nào.

### Bài 3. Xung đột đồng thời, gửi lặp và sửa liên kết

Một dòng nguồn Z01/L01 có 10 U, phí giả lập 30.000 đồng/U; NB chịu 12.000 đồng/U và BH chịu 18.000 đồng/U. Đã có 2 U phân bổ hiệu lực, không có giữ chỗ và không có đảo. Hai nháp X và Y lần lượt đề nghị 4 U và 5 U về cùng nguồn. X được ghi sổ trước; Y vẫn đang hiển thị dữ liệu cũ. Tất cả thuộc cùng người, lượt, đơn vị và mã danh mục.

Hãy xác định:

1. Lượng còn lại trước X và sau X; Y có đủ điều kiện ghi sổ nguyên lượng không?
2. Tác động giảm nghĩa vụ NB, BH và tổng tiền của riêng X.
3. Nếu X được gửi lại với cùng mã yêu cầu và nội dung, lượng còn lại có thay đổi nữa không?
4. Nếu phát hiện X liên kết sai sau ghi sổ, cần những bản ghi liên hệ nào để sửa mà không xóa lịch sử?

**Đầu ra cần nộp:** Bảng lượng trước/sau, bảng tiền riêng X, kết quả cho Y và lần gửi lặp X; chuỗi bản ghi tham chiếu sửa sai sau ghi sổ, không suy diễn thành hoạt động vật lý.

### Bài 4. Nguồn sửa phiên bản và kiểm thử ranh giới quyền

Tại ORG-W/SYS-W, nguồn W01/L03 v1 có 7 U, đã có tổng phân bổ hiệu lực 2 U và không có đảo. Nguồn có v2 được xác nhận điều chỉnh lượng gốc hợp lệ xuống 1 U; các phân bổ lịch sử chưa được xử lý lại. Người lập A có quyền thấy nguồn W01 của ORG-W nhưng không có quyền thấy nguồn cùng số W01/L03 ở ORG-X. Một phiếu cũ có ID R-W vẫn tham chiếu bằng chứng v1. Chưa có dữ kiện tính phí hoặc thanh toán cho ca này.

**Yêu cầu đầu ra:** Viết bốn tiêu chí Given–When–Then cho: (1) đối chiếu v2 với lượng đã liên kết; (2) đề nghị phân bổ mới 1 U trên nguồn đang xung đột; (3) mở lại bằng chứng R-W; (4) A tra cứu W01/L03 của ORG-X. Kèm danh sách tối thiểu bốn loại bằng chứng cần giữ để người có quyền tái dựng xung đột. Không tự thiết kế số tiền hoặc chọn nguồn thay thế.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Phân bổ minh họa: `allocation_id=AL-T1`, `return_line_id=R-T/RL1`, `source_org_id=ORG-T`, `source_system=SYS-T`, `source_event_id=E11`, `source_line_id=L01`, `source_version=v1`, `source_charge_line_id=CH11`, `allocated_qty=3`, `unit_code=U`. Trước khi có ID sự kiện, phiếu ở NEEDS_LINK vì L01 không duy nhất. Sau khi bổ sung đúng nguồn, tổng 3 U khớp và 3 ≤ 4 U nên đạt điều kiện liên kết để sang READY nếu các kiểm tra khác đã đạt; chưa phải POSTED. E10 không phải nguồn trong bằng chứng, dù còn 6 U, nên không được tự chuyển sang đó để thuận tiện.

**Bài 2.** Kết quả lượng:

| Nguồn | Gốc U | Đã có U | Còn trước U | Mới U | Còn sau U |
|---|---:|---:|---:|---:|---:|
| M01/L1 | 6 | 1 | 5 | 3 | 2 |
| M02/L1 | 4 | 1 | 3 | 2 | 1 |

Kết quả giảm nghĩa vụ riêng R-M:

| Nguồn phân bổ | NB giảm | BH giảm | Tổng giảm |
|---|---:|---:|---:|
| M01/L1: 3 U | 15.000 | 27.000 | 42.000 |
| M02/L1: 2 U | 14.000 | 22.000 | 36.000 |
| Tổng đồng giả lập | 29.000 | 49.000 | 78.000 |

Tổng dòng 3 + 2 = 5 U và từng nguồn đều đủ lượng. NB + BH = 78.000 khớp tổng. Phải dùng hai mức phí lịch sử, không lấy một mức cho cả 5 U. Chưa xác định được tiền mặt cần hoàn: còn thiếu các giao dịch thu/chi đã đối soát và quan hệ của chúng với nghĩa vụ đã điều chỉnh, cùng quyết định xử lý tài chính riêng.

**Bài 3.** Trước X còn 10 − 2 = 8 U; sau X còn 8 − 4 = 4 U nên Y không thể ghi nguyên 5 U. Không tự giảm Y xuống 4 U hay chuyển nguồn mà chưa có thay đổi được xác nhận. Riêng X giảm nghĩa vụ tổng cộng 120.000 đồng giả lập, gồm NB 48.000 và BH 72.000. Lần gửi lại cùng mã yêu cầu và nội dung trả kết quả X đã có: lượng còn lại vẫn 4 U, số tiền không giảm lần nữa. Khi sửa X, giữ phân bổ cũ; thêm sự kiện đảo tham chiếu nó và các tác động nghĩa vụ tương ứng; ghi lý do, người xác nhận, thời điểm, quan hệ tới phiếu sửa. Nếu cần phân bổ mới, phải có nguồn được xác minh lại rồi ghi sự kiện mới, không ghi đè liên kết cũ. Nếu đảo hết 4 U của X và chưa có tác động mới khác, lượng còn lại trở về 8 U, nghĩa vụ tăng lại đúng NB 48.000/BH 72.000 trong sổ mô phỏng; điều này không khẳng định có giao dịch tiền nào.

**Bài 4.** Bốn tiêu chí có thể viết như sau:

| Given | When | Then |
|---|---|---|
| Lượng gốc hợp lệ v2 là 1 U, đã liên kết hiệu lực 2 U | Đối chiếu hiện tại | Hiển thị chênh lệch −1 U, tức vượt 1 U; đánh dấu cần xử lý, không chặn âm thành 0 |
| Nguồn đang lệch 1 U như trên | Đề nghị liên kết mới 1 U | Từ chối liên kết mới và yêu cầu đối chiếu chuỗi điều chỉnh, không tạo tác động sổ |
| R-W đã ghi bằng chứng v1 | Người có quyền mở lịch sử R-W | Vẫn thấy tham chiếu v1 lúc ghi nhận; phần đối chiếu hiện tại chỉ rõ có v2 và xung đột, không thay bằng chứng cũ bằng v2 |
| A không có quyền với ORG-X | Tra cứu W01/L03 của ORG-X | Không trả dữ liệu người/tiền/phiên bản của ORG-X; phản hồi không tiết lộ nguồn có tồn tại hay không; nhật ký nội bộ giữ nguyên nhân chính xác cho người đủ quyền |

Bằng chứng tối thiểu gồm: định danh đầy đủ ORG-W/SYS-W/W01/L03; v1/v2 cùng giá trị lượng và sự kiện xác nhận thay đổi; các ID phân bổ tạo nên 2 U còn hiệu lực; tham chiếu v1 của R-W; người/thời điểm/lý do đổi nguồn; yêu cầu bị chặn và kết quả kiểm tra quyền. Cần giữ các lớp này vì chỉ một số −1 U không giải thích được nguồn gốc xung đột. Không có dữ kiện tiền nên không tính điều chỉnh NB/BH trong bài này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một dòng phiếu đúng mã A và đúng tổng 5 U vẫn có thể sai liên kết?
2. ID dòng bất biến và phiên bản bằng chứng khác nhau ở điểm nào? Tạo thêm v2 có tạo thêm hạn mức lượng không?
3. Tại sao lượng còn lại trên màn hình tạo nháp không đủ làm căn cứ ghi sổ?
4. Gộp P-OLD vào P01 có tự gộp các sự kiện cấp, lịch hẹn hoặc quyền truy cập lịch sử không?
5. POSTED khác REVERSED thế nào? Nếu chỉ đảo AL01 thì được gắn cả phiếu R01 là REVERSED chưa?
6. Bằng chứng nguồn gốc phiên bản khác nhật ký truy cập ở đâu, và vì sao giảm nghĩa vụ không chứng minh đã hoàn tiền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã A có thể xuất hiện ở nhiều sự kiện/dòng với mức phí và phần NB/BH khác nhau. Tổng khớp chỉ chứng minh đủ lượng ở dòng đích; còn phải xác minh đúng nguồn, đơn vị, người, lượt, phiên bản, quyền và giới hạn riêng từng nguồn.
2. ID dòng bất biến là điểm tập hợp tác động lên cùng đối tượng; phiên bản là bằng chứng nội dung tại một thời điểm. v2 không sinh thêm hạn mức độc lập, nếu không một lượng nguồn có thể bị dùng lặp qua nhiều phiên bản.
3. Nháp không giữ chỗ trong mô hình này; phiên khác có thể ghi sổ trước. Phải kiểm tra lại lượng, phiên bản và quyền cùng quyết định ghi nhận để không chấp nhận đồng thời tổng lượng vượt nguồn.
4. Không. Ánh xạ đã được con người duyệt chỉ giải thích quan hệ danh tính; ID sự kiện, lịch hẹn và bằng chứng cũ vẫn riêng. Quyền đọc lịch sử phải được kiểm tra tiếp, tránh lộ dữ liệu hoặc gộp nhầm hai hoạt động.
5. POSTED đã có tác động sổ; REVERSED ở cấp phiếu có nghĩa toàn bộ tác động đã được đảo có liên kết. Chỉ đảo AL01 chưa triệt tiêu AL02–AL03 nên phải theo dõi hiệu lực cấp phân bổ, không coi cả R01 đã đảo hết.
6. Bằng chứng nguồn gốc cho biết dữ liệu/phiên bản nào được tạo hoặc sửa bởi ai và dựa trên nguồn nào; nhật ký truy cập cho biết ai đã đọc hoặc thao tác và kết quả kiểm soát. Cả hai đều không thay chứng từ thanh toán: giảm nghĩa vụ chỉ thay số phải chịu, còn hoàn tiền cần giao dịch và kết quả đối soát riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phân bổ truy được đúng đơn vị, hệ thống, sự kiện, ID dòng nguồn bất biến, phiên bản bằng chứng và dòng tính phí.
- [ ] Tổng lượng phân bổ của từng dòng phiếu khớp lượng yêu cầu; không cộng chéo A/B để che thiếu nguồn.
- [ ] Mỗi phân bổ mới dương, cùng đơn vị U và không vượt lượng còn lại riêng của nguồn tại thời điểm ghi sổ.
- [ ] ID dòng vẫn dùng chung hạn mức qua các phiên bản; thay đổi nguồn làm lệch âm phải hiện xung đột, không ép thành 0.
- [ ] Hai yêu cầu đồng thời và lần gửi lặp đã có kết quả mong đợi; cùng mã khác nội dung bị báo xung đột.
- [ ] Ghi phân bổ và giảm nghĩa vụ là một quyết định nhất quán; không báo hoàn tất khi chỉ một phần thành công.
- [ ] Số giảm NB/BH theo đúng nguồn lịch sử và cộng khớp tổng; kết quả không bị gắn nhầm thành giao dịch hoàn tiền.
- [ ] Sửa sau ghi sổ giữ sự kiện cũ, liên kết đảo, phần tác động còn hiệu lực và sự kiện thay thế nếu có; không đảo lặp cùng lượng.
- [ ] Người lập và người duyệt khác nhau theo giả định bài; đổi phiếu sau duyệt làm mất hiệu lực duyệt trước.
- [ ] Nguồn ngoài quyền không lộ thông tin qua lỗi/tra cứu; gộp định danh không tự mở quyền lịch sử hoặc gộp lần cấp.
- [ ] Có bằng chứng nguồn gốc phiên bản và nhật ký thao tác riêng để tái dựng các quyết định đối chiếu.
- [ ] Mọi ví dụ chỉ dùng mã giả lập, đơn vị U và sổ dữ liệu; không suy ra quyết định lâm sàng, vật phẩm thực tế hay chính sách quyền lợi.

## Kết luận

Một phiếu có thể chứa đúng mã người bệnh, đúng mã danh mục và đúng tổng lượng nhưng vẫn sai nếu không chỉ rõ lần cấp và dòng nguồn. Mô hình đáng tin cậy giữ được **dòng nguồn bất biến, phiên bản bằng chứng, lượng phân bổ, tác động nghĩa vụ từng bên và chuỗi sửa sai**. Những liên kết đó giúp tái dựng lịch sử mà không suy diễn thành quyết định thực tế về hiện vật hay thanh toán.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu mô hình thông tin và khả năng truy nguyên trong bản FHIR R4 (4.0.1). Bộ khóa dòng, bảng trạng thái phiếu và quy tắc phân bổ trong bài là thiết kế mô phỏng nội bộ, không phải quy trình hoàn trả được FHIR quy định.

1. [HL7 FHIR R4 — MedicationDispense](https://www.hl7.org/fhir/R4/medicationdispense.html). Tra cứu sự phân biệt sự kiện cấp với yêu cầu nguồn, cùng các tham chiếu người và ngữ cảnh lượt; chỉ dùng khía cạnh mô hình dữ liệu.
2. [HL7 FHIR R4 — Resource References](https://www.hl7.org/fhir/R4/references.html). Tra cứu tham chiếu tài nguyên, định danh và nhãn hiển thị; hỗ trợ phân tích vì sao một tên hiển thị không thay thế được tham chiếu rõ đích.
3. [HL7 FHIR R4 — Provenance](https://www.hl7.org/fhir/R4/provenance.html). Tra cứu bằng chứng nguồn gốc tạo/sửa phiên bản, tác nhân và thực thể nguồn; hỗ trợ giữ phiên bản đã được dùng khi ghi sổ.
4. [HL7 FHIR R4 — AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sự kiện bảo mật, thao tác và kiểm soát truy cập; phân biệt với bằng chứng nguồn gốc dữ liệu để phục vụ rà soát liên kết.
