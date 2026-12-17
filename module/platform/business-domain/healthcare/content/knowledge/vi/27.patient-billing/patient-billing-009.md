# Tính lại chi phí khi thay dịch vụ, trả thuốc hoặc hủy phần chưa làm

> **Trọng tâm bài học:** Tái lập chi phí ròng và phần từng bên chịu từ các dòng có dấu, đồng thời tách số dư có khỏi tiền đã thực sự ghi nhận. **Nguyên tắc cốt lõi:** Giữ dòng gốc, chỉ thêm tác động tài chính đã phê duyệt một lần và công bố báo cáo theo một phiên bản đầy đủ, không bù trừ số dư của hai bên.

> **Phạm vi bài học:** Chỉ phân tích **sổ chi phí giả lập** từ các mã điều chỉnh lịch sử đã phê duyệt ở ngoài bài. Mọi mã là khóa tham chiếu khép kín, không được giải mã thành hướng dẫn nghiệp vụ nguồn. Cụm “trả thuốc” trong tiêu đề chỉ quy chiếu tới mã lịch sử `ADJ-HIST-37` và tác động tiền đã được cấp; bài không mô tả thao tác thực tế. Các con số không phải giá, quyền lợi bảo hiểm hay hướng dẫn thanh toán thực tế.

## Mục tiêu học tập

1. Tái lập được chi phí ròng từ các dòng gốc và các bút toán điều chỉnh có dấu.
2. Tính riêng trách nhiệm của người bệnh và bên bảo hiểm giả lập theo dữ liệu đã phê duyệt, không tự suy ra tỷ lệ mới.
3. Tách chi phí, tiền đã ghi nhận, khoản còn phải thu và số dư có của từng bên.
4. Giữ quan hệ giữa dòng cũ, dòng mới, mã sự kiện và phiên bản sổ để giải thích được chênh lệch.
5. Kiểm chứng tính chống ghi nhận lặp, tính đầy đủ của phiên bản và phạm vi quyền truy cập bằng các ca dữ liệu giả lập.

## 1. Tính lại là tính trạng thái tài chính mới, không viết lại lịch sử

Trong mô hình viện phí giả lập, một điều chỉnh lịch sử đã phê duyệt có thể làm thay đổi tổng chi phí và phần từng bên chịu. Nếu hệ thống chỉ sửa con số cuối cùng trên màn hình, người đối chiếu không biết khoản chênh lệch đến từ đâu, sự kiện nào đã được ghi nhận hay có bị áp dụng hai lần hay không.

**Chi phí giảm không đồng nghĩa tiền đã được hoàn.** Sổ chi phí thay đổi có thể tạo ra số dư có hoặc khoản phải trả lại trên báo cáo. Đây là nghĩa vụ tài chính được tính toán, không phải bằng chứng đã có dòng tiền đi ra. Bài không hướng dẫn khởi tạo hay thực hiện việc thu, chi hoặc chuyển tiền.

## 2. Các đối tượng phải được tách biệt

Hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là các đối tượng khác nhau. Trong bài này, chỉ dùng mã lượt khám giả lập `ENC-SIM-400` để liên kết ngữ cảnh với tài khoản viện phí `ACC-SIM-27-009`. Không thay đổi hồ sơ, lịch hẹn, chỉ định hay kết quả từ phép tính trên sổ.

| Đối tượng trong mô hình học tập | Ý nghĩa tài chính | Không được hiểu là |
|---|---|---|
| Tài khoản viện phí | Nơi tập hợp các dòng chi phí và số dư liên quan | Hồ sơ người bệnh hoặc một lần giao dịch tiền |
| Dòng chi phí gốc | Số tiền và phần từng bên chịu đã ghi nhận tại một phiên bản | Toàn bộ nội dung của chỉ định hoặc kết quả |
| Bút toán điều chỉnh | Chênh lệch có dấu, tham chiếu dòng gốc và mã sự kiện | Thao tác sửa/xóa sự kiện nghiệp vụ nguồn |
| Số tiền đã ghi nhận | Dữ liệu dòng tiền lịch sử dùng để đối chiếu | Số tiền sẽ tự thay đổi khi chi phí đổi |
| Số dư có của một bên | Phần tiền đã ghi nhận lớn hơn trách nhiệm ròng của chính bên đó trong mô hình | Bằng chứng đã hoàn tiền hoặc được chuyển cho bên khác |

Thuật ngữ “bút toán” ở đây chỉ một dòng trong **sổ phụ mô phỏng**. Mô hình không thay thế hệ thống kế toán, hóa đơn hay các nghĩa vụ pháp lý tại cơ sở y tế.

## 3. Hợp đồng dữ liệu cho sự kiện điều chỉnh

### 3.1. Chỉ nhận tác động tài chính đã được xác định

Mỗi sự kiện đầu vào có một mã duy nhất và một tập dòng chi phí có dấu đã được phê duyệt từ trước. Sổ tính lại chỉ dùng dữ liệu ấy, không quyết định sự kiện nguồn có nên xảy ra hay không.

| Trường giả lập | Vai trò |
|---|---|
| `account_id` | Tài khoản nhận tác động; tránh ghi chênh lệch sang lượt khác |
| `event_id` | Định danh sự kiện duy nhất để chống ghi nhận lặp |
| `approved_event_ref` | Tham chiếu quyết định hành chính đã có; chỉ lưu mã, không tái diễn giải |
| `base_version` | Phiên bản sổ mà sự kiện được lập dựa trên |
| `line_id`, `related_line_id` | Định danh dòng mới và liên kết tới dòng bị điều chỉnh |
| `total_delta_vnd` | Chênh lệch tổng chi phí, có thể âm hoặc dương |
| `patient_delta_vnd` | Chênh lệch trách nhiệm người bệnh, có dấu |
| `insurer_delta_vnd` | Chênh lệch trách nhiệm bên bảo hiểm giả lập, có dấu |
| `recorded_version` | Phiên bản sổ ghi nhận trọn vẹn tác động |

Tất cả giá trị tiền trong bài là số nguyên VND. Dấu âm biểu thị giảm chi phí hoặc giảm trách nhiệm; dấu dương biểu thị tăng. Không có quy đổi tiền tệ, thuế, chiết khấu, làm tròn hay thay đổi bảng giá trong bộ dữ kiện này.

Các trường trên là mô hình riêng của bài, không phải cấu trúc FHIR hay quy định chung cho mọi cơ sở. Việc gán mã sự kiện không tự tạo quyền thay đổi tài chính. Hệ thống chỉ sử dụng các sự kiện được cấp cho phạm vi tài khoản và quyền của tác nhân hiện tại.

### 3.2. Ba dạng tác động được dùng trong ví dụ

- `EV-REPL-11`: mã lịch sử đã phê duyệt cho bộ điều chỉnh hai dòng. Tác động tài chính gồm một dòng giảm đối ứng với dòng cũ và một dòng chi phí kế tiếp; chỉ đọc các giá trị đã cấp.
- `EV-CANCEL-22`: mã lịch sử đã phê duyệt cho bộ điều chỉnh một dòng. Tác động tài chính là dòng giảm đối ứng theo dữ liệu đầu vào; không suy ra trạng thái hay cách thực hiện nghiệp vụ nguồn.
- `ADJ-HIST-37`: một mã điều chỉnh lịch sử đã phê duyệt, chỉ có mã tham chiếu và số tiền tác động. Không suy ngược từ mã này ra một quy trình hay dữ liệu hiện vật.

Phân bổ trách nhiệm của từng bên phải đi kèm sự kiện. Không lấy tỷ lệ cũ nhân với giá mới nếu sự kiện đã cung cấp số tiền phân bổ mới.

## 4. Quy tắc tính trên sổ bất biến

### 4.1. Không xóa dòng cũ

Dòng gốc được giữ nguyên. Mỗi tác động mới được ghi thêm và có liên kết giải thích. Một dòng giảm toàn phần có thể làm số tiền ròng của dòng gốc bằng 0, nhưng dòng gốc vẫn tồn tại trong lịch sử.

Ở từng dòng của mô hình hai bên:

```text
Chênh lệch tổng = Chênh lệch người bệnh + Chênh lệch bảo hiểm
```

Ở phiên bản sổ v:

```text
Chi phí ròng(v) = Tổng số tiền của mọi dòng đã ghi nhận đến v
Người bệnh chịu(v) = Tổng phần người bệnh của các dòng đến v
Bảo hiểm chịu(v) = Tổng phần bảo hiểm của các dòng đến v

Chi phí ròng(v) = Người bệnh chịu(v) + Bảo hiểm chịu(v)
```

Với mỗi bên p, sau khi đã tổng hợp trách nhiệm của bên đó trên tài khoản:

```text
Số dư(p) = Trách nhiệm ròng(p) - Tiền ròng đã ghi nhận(p)
Còn phải thu(p) = max(Số dư(p), 0)
Số dư có(p) = max(-Số dư(p), 0)
```

Phải tổng hợp trách nhiệm theo bên trước, rồi mới áp dụng `max`. Không tính số dư có độc lập trên từng dòng điều chỉnh rồi cộng lại, vì một dòng âm riêng lẻ chưa mô tả số dư của toàn tài khoản.

Trong bộ dữ kiện này chỉ có các khoản tiền lịch sử đã ghi nhận, không có khoản chi ra. Do đó “tiền ròng đã ghi nhận” bằng tổng tiền lịch sử đầu vào. Không có phép tính nào bên dưới tự tạo dòng tiền mới.

### 4.2. Không bù trừ giữa hai bên khác nhau

```text
Tổng còn phải thu = Tổng các khoản còn phải thu của từng bên
Tổng số dư có = Tổng các số dư có của từng bên

Tổng còn phải thu - Tổng số dư có
= Chi phí ròng - Tổng tiền ròng đã ghi nhận
```

Đẳng thức cuối giúp đối chiếu nhưng không cho phép lấy tiền dư của người bệnh bù nghĩa vụ của bảo hiểm, hoặc ngược lại. Hai chỉ tiêu phải được trình bày riêng trên báo cáo.

```mermaid
flowchart LR
    A[Phiên bản sổ trước] --> C[Tập dòng điều chỉnh đã phê duyệt]
    B[Mã sự kiện và tham chiếu gốc] --> C
    C --> D[Phiên bản sổ mới có lưu vết]
    D --> E[Chi phí ròng theo từng bên]
    F[Tiền lịch sử đã ghi nhận] --> G[Đối chiếu số dư theo bên]
    E --> G
    G --> H[Báo cáo còn phải thu và số dư có]
```

Sơ đồ chỉ thể hiện luồng dữ liệu tài chính. Nó không mô tả quy trình nghiệp vụ nguồn hay việc thực hiện thanh toán.

## 5. Sản phẩm mẫu: hồ sơ đối chiếu từ v1 đến v4

### 5.1. Dữ liệu gốc tại phiên bản v1

Tài khoản `ACC-SIM-27-009` chỉ có một loại tiền là VND và hai bên chịu phí: `NB-SIM` và `BH-SIM`. Tên `BH-SIM` chỉ là nhãn bên chi trả trong bài, không biểu thị quyết định quyền lợi bảo hiểm thật.

| Dòng gốc | Mã phí hư cấu | Tổng chi phí | NB-SIM chịu | BH-SIM chịu |
|---|---|---:|---:|---:|
| `CHG-01` | `FEE-A27` | 500.000 | 350.000 | 150.000 |
| `CHG-02` | `FEE-B27` | 300.000 | 120.000 | 180.000 |
| `CHG-03` | `FEE-C27` | 200.000 | 80.000 | 120.000 |
| **Tổng v1** | | **1.000.000** | **550.000** | **450.000** |

Các khoản tiền lịch sử được cung cấp độc lập với sổ chi phí:

| Mã ghi nhận hư cấu | Bên liên quan | Số tiền đã ghi nhận |
|---|---|---:|
| `REC-SIM-A` | NB-SIM | 500.000 |
| `REC-SIM-B` | BH-SIM | 400.000 |
| **Tổng** | | **900.000** |

Tại v1: người bệnh còn phải thu 50.000; bảo hiểm còn phải thu 50.000; tổng còn phải thu 100.000; không có số dư có.

### 5.2. Bộ điều chỉnh hai dòng đã phê duyệt

Mã lịch sử `EV-REPL-11`, tham chiếu hành chính `APR-SIM-11`, dựa trên v1, được biểu diễn bằng **hai dòng trong cùng phiên bản v2**:

| Dòng thêm | Tham chiếu | Tổng chênh lệch | NB-SIM | BH-SIM |
|---|---|---:|---:|---:|
| `ADJ-11-A` | Giảm đối ứng `CHG-01` | -500.000 | -350.000 | -150.000 |
| `CHG-04` | Dòng thay thế, liên kết `CHG-01` | +420.000 | +210.000 | +210.000 |
| **Tác động ròng sự kiện** | | **-80.000** | **-140.000** | **+60.000** |

Chi phí ròng sau sự kiện là 920.000. Trách nhiệm người bệnh là 410.000; trách nhiệm bảo hiểm là 510.000.

Điểm quan trọng: tổng chi phí giảm 80.000 nhưng trách nhiệm bảo hiểm **tăng** 60.000. Đây không phải lỗi cộng trừ, vì dữ liệu phân bổ mới khác dữ liệu phân bổ cũ. Sổ sử dụng các giá trị đã được cấp, không tự phán định hoặc giải thích chính sách nguồn.

Hai dòng của sự kiện phải được nhìn thấy cùng nhau. Nếu báo cáo chỉ thấy dòng -500.000 mà chưa thấy +420.000, báo cáo đó không phải trạng thái v2 hoàn chỉnh và không được dùng làm số dư chính thức.

### 5.3. Bộ điều chỉnh một dòng đã phê duyệt

Mã lịch sử `EV-CANCEL-22`, tham chiếu `APR-SIM-22`, dựa trên v2, có tác động sau tại v3:

| Dòng thêm | Tham chiếu | Tổng chênh lệch | NB-SIM | BH-SIM |
|---|---|---:|---:|---:|
| `ADJ-22` | Giảm đối ứng `CHG-02` | -300.000 | -120.000 | -180.000 |

Sau v3:

```text
Chi phí ròng = 920.000 - 300.000 = 620.000
NB-SIM chịu = 410.000 - 120.000 = 290.000
BH-SIM chịu = 510.000 - 180.000 = 330.000
```

Không suy từ dòng giảm này rằng đã có khoản tiền chi ra. Hai khoản tiền lịch sử vẫn là 500.000 và 400.000.

### 5.4. Áp dụng tác động của mã lịch sử

Mã `ADJ-HIST-37`, tham chiếu `APR-SIM-37`, dựa trên v3, được cung cấp như đầu vào tài chính thuần túy tại v4:

| Dòng thêm | Dòng được tham chiếu | Tổng chênh lệch | NB-SIM | BH-SIM |
|---|---|---:|---:|---:|
| `ADJ-HIST-37` | `CHG-03` | -60.000 | -20.000 | -40.000 |

Chỉ các mã và tác động tiền được sử dụng. Không có trường hiện vật, quyết định chuyên môn hoặc hành động bên ngoài sổ.

```text
Chi phí ròng v4 = 620.000 - 60.000 = 560.000
NB-SIM chịu v4 = 290.000 - 20.000 = 270.000
BH-SIM chịu v4 = 330.000 - 40.000 = 290.000
Kiểm tra phân bổ: 270.000 + 290.000 = 560.000
```

Cũng có thể tái lập từ các dòng còn giá trị ròng:

| Nhóm dòng có cùng nguồn gốc | Tổng ròng | NB-SIM | BH-SIM |
|---|---:|---:|---:|
| `CHG-01` + `ADJ-11-A` | 0 | 0 | 0 |
| `CHG-04` | 420.000 | 210.000 | 210.000 |
| `CHG-02` + `ADJ-22` | 0 | 0 | 0 |
| `CHG-03` + `ADJ-HIST-37` | 140.000 | 60.000 | 80.000 |
| **Tổng** | **560.000** | **270.000** | **290.000** |

### 5.5. Đối chiếu theo từng bên, không chỉ theo tổng

Đơn vị trong bảng dưới đây là **nghìn VND**. Tiền lịch sử của NB-SIM luôn bằng 500 và BH-SIM luôn bằng 400 ở mọi phiên bản.

| Phiên bản | NB chịu | BH chịu | NB còn phải thu | BH còn phải thu | NB số dư có | BH số dư có |
|---|---:|---:|---:|---:|---:|---:|
| v1, trước điều chỉnh | 550 | 450 | 50 | 50 | 0 | 0 |
| v2, sau `EV-REPL-11` | 410 | 510 | 0 | 110 | 90 | 0 |
| v3, sau `EV-CANCEL-22` | 290 | 330 | 0 | 0 | 210 | 70 |
| v4, sau `ADJ-HIST-37` | 270 | 290 | 0 | 0 | 230 | 110 |

Ở v2, nếu chỉ hiển thị `920 - 900 = 20` nghìn VND, người đọc có thể hiểu sai là chỉ còn phải thu 20. Thực tế, tổng còn phải thu là 110 và tổng số dư có là 90. Cần giữ cả hai chỉ tiêu cùng danh tính bên liên quan.

Ở v4, số dư có tổng cộng 340.000, gồm 230.000 của NB-SIM và 110.000 của BH-SIM. Đối chiếu toàn tài khoản:

```text
Chi phí ròng - Tiền đã ghi nhận = 560.000 - 900.000 = -340.000
Tổng còn phải thu - Tổng số dư có = 0 - 340.000 = -340.000
```

Báo cáo ghi nhận nghĩa vụ phải trả lại theo mô hình, nhưng không có khoản tiền nào đã được hoàn trong dữ liệu. Vì vậy không được gắn nhãn “đã hoàn 340.000”.

### 5.6. Bộ đầu ra hoàn chỉnh để đối chiếu

Điểm đầu của ca là sổ v1 cùng hai khoản tiền lịch sử. Ba mã đã phê duyệt lần lượt tạo v2, v3, v4; không có bước tự sinh tác động ngoài bộ đầu vào. Điểm cuối là bộ báo cáo và bằng chứng liên kết sau đây, không phải lệnh thu hoặc chi tiền.

| Thành phần đầu ra tại v4 | Nội dung hoàn chỉnh trong ca mẫu |
|---|---|
| Định danh báo cáo | Tài khoản `ACC-SIM-27-009`; ngữ cảnh `ENC-SIM-400`; phiên bản v4; đơn vị VND |
| Dòng sổ được giữ | 3 dòng gốc và 4 dòng bổ sung: `ADJ-11-A`, `CHG-04`, `ADJ-22`, `ADJ-HIST-37` |
| Chi phí ròng và phân bổ | Tổng 560.000; NB-SIM 270.000; BH-SIM 290.000 |
| Tiền lịch sử không đổi | NB-SIM 500.000; BH-SIM 400.000; tổng 900.000 |
| Còn phải thu | NB-SIM 0; BH-SIM 0; tổng 0 |
| Số dư có | NB-SIM 230.000; BH-SIM 110.000; tổng 340.000 |
| Đối chiếu tổng | 560.000 − 900.000 = 0 − 340.000 = −340.000 |
| Phân biệt dòng tiền | Không có khoản tiền mới trong ca; không ghi nhãn “đã hoàn” |

Vết liên kết tối thiểu trong sổ mô phỏng:

| Mã lịch sử | Tham chiếu đã phê duyệt | Phiên bản trước → sau | Dòng mới gắn với dòng gốc |
|---|---|---|---|
| `EV-REPL-11` | `APR-SIM-11` | v1 → v2 | `ADJ-11-A` và `CHG-04` cùng liên kết `CHG-01` |
| `EV-CANCEL-22` | `APR-SIM-22` | v2 → v3 | `ADJ-22` liên kết `CHG-02` |
| `ADJ-HIST-37` | `APR-SIM-37` | v3 → v4 | `ADJ-HIST-37` liên kết `CHG-03` |

Trong ca này, tác nhân ghi cả ba bộ dữ liệu là tiến trình giả lập `LEDGER-SIM-09`, đã được cấp quyền trên tài khoản. Mỗi bản ghi rà soát gắn tác nhân đó với mã lịch sử, kết quả ghi nhận, phiên bản trước/sau và các mã dòng trong bảng. Số lần đọc hoặc nhận lại thông điệp có thể xuất hiện nhiều trong nhật ký; điều đó không làm tăng số dòng tài chính.

### 5.7. Vì sao chọn thiết kế này?

1. **Giữ cả dòng gốc lẫn dòng có dấu:** Người rà soát tái lập được 560.000 từ bảy dòng, thay vì chỉ tin một ô tổng đã bị ghi đè. Đường liên kết giúp phân biệt điều chỉnh khác nhau của cùng nguồn gốc.
2. **Công bố nguyên bộ ở một phiên bản:** Hai dòng của `EV-REPL-11` cùng thuộc v2 để báo cáo không lộ ảnh chụp chỉ có -500.000. Mỗi báo cáo ghi rõ phiên bản, nên không trộn trách nhiệm BH của v1 với tổng v2.
3. **Tổng hợp từng bên trước khi tính số dư:** Ở v2, NB dư có 90.000 nhưng BH còn phải thu 110.000. Giữ hai cột riêng tránh dùng số chênh ròng 20.000 làm nghĩa vụ phải thu.
4. **Tách định danh, quyền và dấu vết:** Mã tài khoản dùng để nối dữ liệu, không thay thế quyền xem hoặc ghi. Nhật ký cho biết ai đã ghi bộ tác động nào mà không cần đưa nội dung chuyên môn vào báo cáo.

### 5.8. Nhánh ngoại lệ của ca mẫu

Khi sổ đã ở v4, nhận lại `EV-REPL-11` giống hệt bộ đã ghi phải được nhận diện là lần gửi lặp, không tạo v5. Sau khi kiểm tra quyền, hệ thống đối chiếu khóa sự kiện và toàn bộ dữ liệu đã ghi trước khi xem xét phiên bản của một sự kiện mới. Bằng chứng cũ vẫn chỉ đến v2; nếu kèm báo cáo hiện tại thì phải ghi rõ đó là v4, không đổi nhãn hai phiên bản.

Nếu cùng mã nhưng khác số tiền, đầu ra là thông tin xung đột trong phạm vi được cấp; sổ và báo cáo v4 giữ nguyên. Nếu là mã chưa ghi nhưng dựa trên phiên bản cũ, mô hình cũng không công bố phiên bản mới từ dữ kiện ấy. Cả hai nhánh không tự diễn giải lại quyết định phê duyệt ở nguồn.

## 6. Chống tính hai lần và sai phiên bản

### 6.1. Một mã sự kiện, một tác động tài chính

Nếu `EV-REPL-11` được gửi lại với đúng dữ liệu đã ghi, kết quả vẫn là phiên bản tài chính đã ghi nhận, không xuất hiện thêm một lần -500.000 và +420.000 nữa. Đây là tính chống ghi nhận lặp, thường gọi là **idempotency**.

Nếu cùng `event_id` nhưng số tiền khác, sổ không được chọn ngẫu nhiên bản mới hoặc cộng thêm chênh lệch. Đó là xung đột dữ liệu cần được ghi nhận để đối chiếu ngoài phạm vi phép tính; không phải một sự kiện mới đã được phê duyệt.

Khóa nhận diện trong mô hình là `(account_id, event_id)`. Ngoài ra, `line_id` không được trùng với một dòng đã có trên cùng tài khoản. Mã tham chiếu không được thay thế bằng tên người bệnh hay nội dung ghi chú tự do.

### 6.2. Một ảnh chụp sổ phải đầy đủ

Một phiên bản chỉ đại diện cho tập dòng đã được ghi trọn vẹn. Báo cáo v2 không thể ghép tổng chi phí từ v2 với phần bảo hiểm của v1. Phần hiển thị và phần xuất báo cáo phải cùng một phiên bản.

Trong dữ kiện mẫu, `base_version` lần lượt là v1, v2, v3. Nếu nhận một sự kiện dựa trên v1 khi tài khoản đã ở v3, sổ phải nhận biết chênh lệch phiên bản, không tự suy rằng phân bổ của sự kiện cũ vẫn đúng. Bài không định nghĩa cách ban hành lại quyết định nguồn.

### 6.3. Điều chỉnh nối tiếp không được nhân đôi giảm trừ

Các dòng đối ứng trong ví dụ chỉ tham chiếu đúng các dòng gốc được cấp. Không được vừa áp dụng toàn bộ `EV-CANCEL-22`, vừa tự tạo thêm một dòng giảm vì màn hình nguồn có nhãn “đã hủy”. Nhãn trạng thái không phải một mã điều chỉnh tài chính mới.

Nếu một dòng đã có điều chỉnh lịch sử, số tiền gốc và số tiền ròng phải hiển thị riêng. Không được dùng số tiền gốc làm căn cứ để tự tạo thêm một giảm trừ toàn phần. Khi dữ kiện mới thiếu liên kết hoặc thiếu số tiền theo bên, sổ không tự lấp phần thiếu bằng giả định.

## 7. Quyền truy cập và khả năng giải thích

| Vai trò giả lập | Dữ liệu cần thấy trong phạm vi được cấp | Giới hạn của vai trò trong bài |
|---|---|---|
| Nhân viên đối chiếu viện phí | Mã tài khoản, phiên bản, dòng chi phí có dấu, phần từng bên, mã tham chiếu | Không cần nội dung kết quả hoặc thông tin chuyên môn |
| Tiến trình ghi sổ | Tập sự kiện tài chính đã được cấp quyền trên tài khoản | Không tự sửa quyết định nguồn hoặc mở rộng phạm vi tài khoản |
| Người rà soát có thẩm quyền | Lịch sử phiên bản, quan hệ dòng gốc/điều chỉnh, nhật ký thay đổi | Chỉ xem tài khoản trong phạm vi nhiệm vụ |
| Người xem bảng kê cá nhân | Phần chi phí và số dư được phép công bố cho đúng người | Không được xem toàn bộ tài khoản của người khác |

Một lần ghi sổ cần truy ra được tác nhân, mã sự kiện, phiên bản trước/sau và các dòng tác động. Nhật ký không cần chép thông tin chuyên môn chỉ để giải thích phép cộng trừ. Liên kết tới một mã tài khoản không tự cấp quyền xem dữ liệu của tài khoản đó.

Nếu hồ sơ trùng được hợp nhất bằng một quyết định khác ở ngoài bài, không cộng gộp các khoản tiền chỉ vì tên hoặc mã hồ sơ hiển thị thay đổi. Danh tính tài khoản, mã dòng và lịch sử phân bổ vẫn phải được bảo toàn. Bài này không thực hiện hay hướng dẫn việc gộp hồ sơ.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách mô tả đúng trong mô hình sổ |
|---|---|---|
| Sửa trực tiếp giá trị dòng gốc | Mất số trước điều chỉnh và khó giải thích chênh lệch | Giữ dòng gốc, thêm dòng có dấu cùng tham chiếu |
| Chỉ lưu tổng mới | Không biết thay đổi thuộc bên nào | Lưu chênh lệch tổng và chênh lệch từng bên |
| Mặc định tổng giảm thì mọi bên đều giảm | Bỏ sót trường hợp phân bổ thay đổi như v2 | Dùng phân bổ đã cấp trong sự kiện |
| Xem số dư âm là tiền đã hoàn | Báo cáo dòng tiền sai | Tách nghĩa vụ/số dư có khỏi khoản tiền lịch sử |
| Lấy số dư toàn tài khoản thay cho số dư từng bên | Che khuất đồng thời nợ và dư có | Trình bày hai chỉ tiêu theo từng bên |
| Ghi lại sự kiện khi đồng bộ lại | Tính hai lần khoản giảm | Nhận diện sự kiện đã ghi và giữ nguyên tác động |
| Tự tính lại bằng bảng giá hoặc tỷ lệ đang hiển thị | Thay đổi các giá trị đã chốt không có sự kiện tương ứng | Chỉ dùng ảnh chụp dữ liệu và tác động đã cấp |
| Ghép các phần từ nhiều phiên bản | Tổng tiền không khớp với phân bổ | Báo cáo theo một phiên bản đầy đủ |

## 8. Ca kiểm thử dữ liệu tài chính

Các ca dưới đây kiểm tra phép tính và lưu vết, không kiểm tra điều kiện thực hiện nghiệp vụ nguồn.

| Ca kiểm thử | Dữ kiện | Kết quả cần quan sát |
|---|---|---|
| Bộ hai dòng dựa trên v1 | Hai dòng của `EV-REPL-11` | v2 tổng 920.000; NB 410.000; BH 510.000 |
| Tác động giảm tiếp theo | `EV-CANCEL-22` rồi `ADJ-HIST-37` | v4 tổng 560.000; NB 270.000; BH 290.000 |
| Nhận lại sự kiện đã ghi | `EV-REPL-11` trùng mã và dữ liệu | Không có thêm dòng, số tiền không đổi |
| Cùng mã nhưng khác dữ liệu | `ADJ-HIST-37` có tổng -70.000 thay vì -60.000 | Xung đột được ghi nhận; không thay sổ bằng dữ liệu mâu thuẫn |
| Thiếu phần phân bổ | Tổng -60.000 nhưng thiếu giá trị theo bên | Không có phiên bản số dư chính thức mới từ dữ kiện thiếu |
| Sai đẳng thức của dòng | Tổng -60.000, NB -20.000, BH -30.000 | Phát hiện lệch 10.000; không tự gán phần thiếu |
| Báo cáo giữa bộ hai dòng | Chỉ có `ADJ-11-A` trên bản đang tập hợp | Không trình bày như v2 đã hoàn chỉnh |
| Vượt phạm vi truy cập | Tác nhân không có quyền trên tài khoản | Không lộ số dư hay ghi thay đổi vào tài khoản đó |

## Bài thực hành

Mọi ca dưới đây độc lập; không cộng dồn dữ kiện giữa các bài. Mọi mã mới nêu trong đề đều là mã lịch sử tài chính giả lập kèm tham chiếu đã phê duyệt, không mô tả nghiệp vụ nguồn.

### Bài 1: Rà soát báo cáo chênh lệch

Báo cáo v2 có chi phí NB-SIM 410.000, BH-SIM 510.000; tiền lịch sử tương ứng 500.000 và 400.000. Người lập báo cáo ghi “tổng còn phải thu 20.000” vì lấy 920.000 trừ 900.000.

**Đầu ra:** Lập lại bảng gồm tổng chi phí ròng, phần từng bên chịu, còn phải thu và số dư có theo từng bên; chỉ ra ý nghĩa đúng của số 20.000. Không giả định thêm dòng tiền.

### Bài 2: Một nhánh độc lập từ v4

Bắt đầu lại từ **v4**: chi phí ròng 560.000, NB-SIM 270.000, BH-SIM 290.000; tiền lịch sử NB-SIM 500.000 và BH-SIM 400.000. Mã lịch sử đã phê duyệt `ADJ-SIM-88`, tham chiếu `APR-SIM-88`, dựa trên v4, bổ sung một dòng `L-SIM-88` liên kết `CHG-04`: tổng **+40.000**, NB-SIM **+10.000**, BH-SIM **+30.000**.

**Đầu ra:** Tính báo cáo v5 theo từng bên và đối chiếu toàn tài khoản. Giải thích kết quả nếu nhận lại cùng mã, cùng tham chiếu và toàn bộ dữ liệu giống hệt. Không có thay đổi nào về tiền lịch sử.

### Bài 3: Phân loại thông điệp lỗi mà không sửa sổ

Mỗi nhánh sau bắt đầu riêng từ v4 của ca mẫu. Người gửi đã có quyền trên tài khoản; sổ đã ghi `ADJ-HIST-37` với tổng -60.000, NB -20.000, BH -40.000, dựa trên v3. Mã `ADJ-SIM-88` chưa được ghi ở bất kỳ nhánh nào.

| Nhánh | Dữ kiện đầu vào |
|---|---|
| A | `ADJ-HIST-37` giống hệt toàn bộ dữ liệu đã ghi |
| B | `ADJ-HIST-37` nhưng đổi tổng thành -70.000, NB -20.000, BH -50.000 |
| C | `ADJ-SIM-88`, tham chiếu `APR-SIM-88`, dựa trên v1, tổng +40.000, NB +10.000, BH +30.000 |
| D | `ADJ-SIM-88`, tham chiếu `APR-SIM-88`, dựa trên v4, tổng -60.000, NB -20.000, BH -30.000 |

**Đầu ra:** Lập bảng bốn nhánh với loại kết quả, lý do và phiên bản sổ sau kiểm tra. Với D, định lượng độ lệch; không tự bổ sung phần phân bổ thiếu. Các dòng mới ở C/D có mã chưa trùng dòng cũ và tham chiếu dòng gốc đầy đủ; chỉ kiểm tra vấn đề đã nêu.

### Bài 4: Thiết kế bảng kê có giới hạn truy cập

Tài khoản độc lập `ACC-SIM-EX4` tại v6 có trách nhiệm NB 200.000, BH 100.000; tiền lịch sử NB 180.000, BH 120.000. Mã đã phê duyệt `ADJ-SIM-EX4`, tham chiếu `APR-SIM-EX4`, dựa trên v6, có một dòng mới liên kết hợp lệ: tổng +30.000, NB +50.000, BH -20.000. Không có dòng tiền mới.

Theo quyền giả lập được cấp: `VIEW-EX4` chỉ đọc bảng kê của NB trên tài khoản này; `LEDGER-EX4` được ghi bộ tác động và xem dữ liệu tính theo hai bên của đúng tài khoản; `REVIEW-EX4` được đọc toàn bộ bảng kê và dấu vết của đúng tài khoản nhưng không ghi. Không vai trò nào được truy cập tài khoản khác.

**Đầu ra:** Tính bảng kê v7; lập ma trận xem/ghi cho ba tác nhân; nêu các trường tối thiểu để `REVIEW-EX4` giải thích thay đổi từ v6 sang v7. Chỉ đưa các chỉ tiêu thuộc NB cho `VIEW-EX4`, không đưa tổng toàn tài khoản có thể làm lộ phần BH.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

**Bài 1:** Chi phí ròng 920.000, gồm NB 410.000 và BH 510.000. NB còn phải thu 0, dư có 90.000; BH còn phải thu 110.000, dư có 0. Tổng còn phải thu 110.000, tổng dư có 90.000. Số 20.000 là chênh lệch ròng 110.000 − 90.000, không phải toàn bộ nghĩa vụ còn phải thu của BH; hai bên không được tự bù trừ.

**Bài 2:** v5 có tổng 600.000; NB chịu 280.000, BH chịu 320.000. Tiền lịch sử giữ nguyên nên NB dư có 220.000, BH dư có 80.000, cả hai không còn phải thu. Đối chiếu: 600.000 − 900.000 = 0 − 300.000. Lần nhận lại giống hệt giữ nguyên v5 và các số tiền, vì khóa sự kiện đã có cùng dữ liệu; không tạo thêm dòng `L-SIM-88`.

**Bài 3:**

| Nhánh | Kết quả và lý do | Sổ sau kiểm tra |
|---|---|---|
| A | Lần gửi lặp đã biết; phiên bản gốc v3 không biến nó thành sự kiện mới | Giữ v4, không thêm dòng |
| B | Xung đột cùng khóa sự kiện dù tổng mới vẫn bằng hai phần mới; không thay thế dữ liệu đã ghi | Giữ v4 |
| C | Mã mới dựa trên v1 trong khi sổ là v4; phiên bản cơ sở không khớp | Giữ v4 |
| D | Hai phần cộng thành -50.000, lệch 10.000 so với tổng -60.000; dữ liệu chưa đủ nhất quán | Giữ v4 |

Việc A có thể được ghi thêm trong nhật ký tiếp nhận không đồng nghĩa đã thêm tác động tài chính. Với B/C/D, ghi nhận kết quả kiểm tra trong phạm vi quyền, không tự sửa số tiền hay quyết định nguồn.

**Bài 4:** v7 có tổng 330.000, NB 250.000 và BH 80.000. NB còn phải thu 70.000, dư có 0; BH còn phải thu 0, dư có 40.000. Đối chiếu: 330.000 − 300.000 = 70.000 − 40.000 = 30.000. Không ghi “đã hoàn 40.000” vì tiền lịch sử không thay đổi.

| Tác nhân | Được xem trên tài khoản này | Được ghi tác động? |
|---|---|---|
| `VIEW-EX4` | Phiên bản và phần NB: trách nhiệm 250.000, tiền lịch sử 180.000, còn phải thu 70.000, dư có 0 | Không |
| `LEDGER-EX4` | Dữ liệu tài chính hai bên phục vụ phép tính trong phạm vi đã cấp | Có, chỉ bộ dữ liệu hợp lệ được cấp |
| `REVIEW-EX4` | Bảng kê hai bên, liên kết dòng và nhật ký liên quan | Không |

Dấu vết tối thiểu: mã tài khoản, tác nhân `LEDGER-EX4`, mã `ADJ-SIM-EX4`, tham chiếu `APR-SIM-EX4`, mã dòng mới và dòng được liên kết, ba chênh lệch có dấu, v6 → v7 và kết quả ghi nhận. Những trường đó giải thích được thay đổi mà không đưa nội dung chuyên môn vào sổ. Khi `VIEW-EX4` xem báo cáo, không cung cấp phần BH hoặc tổng suy ra được phần BH.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giảm chi phí trên sổ không đủ để gắn nhãn “đã hoàn tiền”?
2. Mã lượt khám và mã tài khoản viện phí có thể thay thế lẫn nhau trong lịch sử điều chỉnh không? Vì sao?
3. Vì sao phải cộng trách nhiệm của một bên trên toàn tài khoản rồi mới tính phần dương hoặc phần âm của số dư?
4. Một báo cáo chỉ có dòng giảm trong bộ hai dòng gặp vấn đề gì dù từng dòng riêng lẻ vẫn cân tổng với phân bổ?
5. Vì sao không suy ra phần BH mới từ tỷ lệ của dòng gốc khi đầu vào đã có phân bổ mới?
6. Nhật ký có hai bản ghi tiếp nhận cùng một mã lịch sử có bắt buộc sổ chi phí cũng có hai tác động không? Giải thích vai trò của hai loại dữ liệu.

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Chi phí mô tả trách nhiệm, còn nhãn “đã hoàn” khẳng định đã có tiền đi ra. Ca mẫu chỉ đổi trách nhiệm và giữ nguyên tiền lịch sử; số dư có chưa chứng minh một khoản chi đã xảy ra.
2. Không. Lượt khám là ngữ cảnh nghiệp vụ; tài khoản tập hợp dòng chi phí và số dư. Giữ hai định danh riêng giúp tra lại đúng sổ mà không coi điều chỉnh tiền là thay đổi hồ sơ, lịch hẹn, chỉ định hay kết quả.
3. Vì các dòng có dấu trong cùng một bên bù nhau để tạo trách nhiệm ròng. Áp dụng phép lấy phần dương/âm trên từng dòng trước khi cộng có thể tạo đồng thời khoản phải thu và số dư có không phản ánh đúng số dư của bên đó.
4. Báo cáo bị thiếu bộ tác động, không phải ảnh chụp v2 hoàn chỉnh. Cân đối từng dòng là điều kiện cần nhưng chưa đủ; toàn bộ các dòng của cùng mã phải được nhìn thấy trong một phiên bản nhất quán.
5. Phân bổ mới là đầu vào đã được cấp. Dùng tỷ lệ cũ sẽ thay đổi dữ kiện và có thể che khuất trường hợp tổng chi phí giảm trong khi phần BH tăng, như ở v2; bài không phán định chính sách nguồn.
6. Không. Nhật ký ghi những lần tiếp nhận hoặc kiểm tra; sổ chi phí chỉ ghi một tác động cho khóa sự kiện hợp lệ. Nhiều dấu vết tiếp nhận có thể cùng trỏ về một tập dòng đã ghi, không nhân đôi số tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ nguyên dòng gốc; mọi chênh lệch có mã dòng và liên kết tới dòng liên quan.
- [ ] Kiểm tra mỗi dòng có tổng chênh lệch bằng phần NB cộng phần BH.
- [ ] Dùng đúng phân bổ đã cấp, không lấy lại tỷ lệ hoặc bảng giá khác để suy ra số mới.
- [ ] Tái lập đủ bảy dòng của ca mẫu để được 560.000, NB 270.000, BH 290.000 tại v4.
- [ ] Giữ nguyên hai khoản tiền lịch sử và không gắn số dư có thành tiền đã hoàn.
- [ ] Báo cáo riêng còn phải thu và số dư có theo từng bên; không bù trừ NB với BH.
- [ ] Kiểm tra đủ bộ hai dòng của `EV-REPL-11` trong cùng phiên bản trước khi công bố báo cáo.
- [ ] Kiểm chứng lần gửi lặp giống hệt không tạo thêm tác động; cùng khóa khác dữ liệu cho ra xung đột.
- [ ] Giữ sổ không đổi khi mã mới sai phiên bản cơ sở, thiếu phân bổ hoặc lệch đẳng thức.
- [ ] Kiểm tra quyền đọc/ghi theo tài khoản; bảng kê cá nhân không làm lộ phần bên khác.
- [ ] Truy được tác nhân, mã lịch sử, tham chiếu phê duyệt, phiên bản và liên kết dòng trong dấu vết.
- [ ] Chỉ sử dụng tác động tiền của các mã lịch sử đã cấp; không bổ sung nghiệp vụ nguồn hoặc hướng dẫn thanh toán thực tế.

## Tài liệu tham khảo

- [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html): tham khảo cách phân biệt tài khoản tài chính, các khoản liên quan và bên chịu trách nhiệm. Tài liệu nêu việc tính số dư và phân bổ là công việc bên trong hệ thống tính phí; các bảng trong bài là mô hình minh họa riêng.
- [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tham khảo ranh giới giữa dữ liệu đầu vào phục vụ tính phí và giao dịch tài chính thực tế. Không đồng nhất một ChargeItem với một dòng tiền.

- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu mục đích nhật ký an ninh, tác nhân, đối tượng và kết quả sự kiện. Dùng để phân biệt dấu vết tiếp nhận/truy cập với tác động tài chính; không ánh xạ máy móc một bản ghi nhật ký thành một dòng sổ.

Ba tài liệu được dùng ở phiên bản R4 cố định để giải thích khái niệm, không xác lập quy định giá, chính sách bảo hiểm, nghĩa vụ hóa đơn hoặc quy trình nghiệp vụ cho ví dụ. Điểm chốt của bài là: **giữ lịch sử, dùng tác động đã phê duyệt, tính riêng từng bên và không nhầm chênh lệch chi phí với dòng tiền đã xảy ra**.
