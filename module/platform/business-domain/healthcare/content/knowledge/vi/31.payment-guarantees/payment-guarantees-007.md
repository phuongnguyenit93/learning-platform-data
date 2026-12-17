# Thay đổi bảo lãnh sau khi đã thu tiền từ người bệnh

> **Trọng tâm bài học:** Tách bản bảo lãnh sửa đổi, phiên bản phân bổ và bằng chứng tiền đã xác nhận để giải thích đúng chênh lệch sau thu. **Nguyên tắc cốt lõi:** Phân bổ mới không chứng minh bên bảo lãnh đã trả tiền; số thu vượt và yêu cầu hoàn được duyệt cũng không chứng minh đã hoàn tiền, nên phải kiểm chứng từng lớp bằng phiên bản và dấu vết riêng.

## Mục tiêu học tập

- Phân biệt bản xác nhận bảo lãnh, phiên bản phân bổ, chứng từ thu và chứng từ hoàn.
- Tính phần người bệnh còn phải nộp hoặc số đang thu vượt tại một thời điểm.
- Thiết kế trạng thái để không ghi nhận hoàn thành khi mới có đề xuất hoặc yêu cầu hoàn.
- Mô tả cách xử lý bảo lãnh sửa đổi đến trong lúc yêu cầu hoàn đang chờ kết quả.
- Truy vết ai đã phê duyệt, áp dụng và xác nhận kết quả trên từng phiên bản.

## 1. Phạm vi và vấn đề nghiệp vụ

Trong vận hành cơ sở y tế, bộ phận thu ngân có thể đã ghi nhận tiền của người bệnh trước khi bộ phận bảo lãnh nhận được xác nhận mới. Xác nhận mới có thể tăng phần bên bảo lãnh chịu, giảm phần đã xác nhận hoặc thay đổi các dòng dịch vụ nằm trong phạm vi xác nhận. Khi đó, hệ thống cần cập nhật cách phân bổ viện phí nhưng vẫn giữ nguyên lịch sử khoản đã thu.

Bài học chỉ mô hình hóa quy trình nghiệp vụ trên dữ liệu giả lập: tiếp nhận xác nhận thay đổi, kiểm tra phạm vi, phê duyệt phân bổ mới, tính chênh lệch, lập yêu cầu xử lý và đối chiếu kết quả. Không xác định quyền lợi bảo hiểm, không thẩm định hồ sơ thật, không hướng dẫn giao dịch tiền thật và không đưa ra tư vấn y khoa, pháp lý hay tài chính. Tên người bệnh, mã dịch vụ, số tiền và vai trò dưới đây đều phục vụ kiểm thử.

## 2. Đặt đúng đối tượng trước khi tính chênh lệch

| Đối tượng | Vai trò trong tình huống | Không được hiểu thành |
|---|---|---|
| Hồ sơ người bệnh giả lập `NB-M07` | Định danh chủ thể liên quan, có lịch sử kiểm tra trùng | Lịch hẹn hoặc một tài khoản được tự do chuyển tiền qua lại |
| Lịch hẹn `LH-M07` | Kế hoạch tiếp nhận | Bằng chứng một dịch vụ đã thực hiện hoặc đã phát sinh phí |
| Lượt khám `LK-M07` | Phạm vi lượt nghiệp vụ được đối chiếu trong ví dụ | Toàn bộ nghĩa vụ của người bệnh ở mọi lượt |
| Chỉ định dịch vụ `CD-M07-*` | Nguồn tham chiếu tới dịch vụ được yêu cầu | Bằng chứng bảo lãnh đã chấp nhận chịu phí |
| Kết quả dịch vụ `KQ-M07-*` | Đối tượng nghiệp vụ riêng, có phiên bản nếu điều chỉnh | Lệnh thay đổi giá, phân bổ hoặc tiền đã thu |
| Bảng phí đã chốt phạm vi `BP-M07/v1` | Cơ sở tính tổng phí trong ca mô phỏng | Một khoản tiền đã được nhận |
| Xác nhận bảo lãnh `BL-M07/v1`, `v2` | Dữ kiện giả lập do vai trò có thẩm quyền trong bài tập xác nhận | Tiền thực nhận từ bên bảo lãnh hoặc quyền lợi thật |
| Phân bổ `PB-M07/v1`, `v2` | Gắn phần phí từng bên chịu với bảng phí và phiên bản bảo lãnh cụ thể | Chứng từ thu hoặc hoàn |
| Phiếu thu mô phỏng `PT-M07-01` | Lịch sử khoản người bệnh đã nộp được xác nhận trong bộ dữ liệu | Giá trị được sửa trực tiếp để khớp với phân bổ mới |
| Yêu cầu hoàn `YCH-M07-01` | Đề nghị xử lý chênh lệch, có thể còn chờ phê duyệt hoặc kết quả | Bằng chứng tiền đã được hoàn |
| Bản ghi hoàn xác nhận `HT-M07-*` | Kết quả hoàn đã được xác nhận trong mô phỏng, tham chiếu phiếu thu gốc | Cách xóa phiếu thu cũ |

Quan hệ cần giữ rõ: một hồ sơ có thể có nhiều lịch hẹn, mỗi lịch hẹn không nhất thiết tạo thành một lượt; một lượt có thể có nhiều chỉ định và kết quả. Xác nhận bảo lãnh phải chỉ rõ nó áp dụng cho lượt, dòng phí và phiên bản nào. Không nối các đối tượng này chỉ vì trùng tên người bệnh, ngày hẹn hoặc tổng tiền.

## 3. Ba lớp thông tin phải tách rời

### 3.1. Lớp xác nhận bảo lãnh

Bản sửa đổi cần lưu được mã nguồn tham chiếu giả lập, số phiên bản, thời điểm tiếp nhận, phạm vi dòng phí, số tiền từng dòng được xác nhận và trạng thái kiểm tra. Một thông báo mới đến chưa mặc nhiên thay thế bản đang áp dụng.

Đối với bài tập này, `BL-M07/v2` được giả định đã qua kiểm tra và được người có thẩm quyền nghiệp vụ phê duyệt cho đúng `LK-M07` và `BP-M07/v1`. Đây là tiền đề của tình huống, không phải kết luận về bảo hiểm từ một tập quy tắc bên ngoài.

### 3.2. Lớp phân bổ phí

Phân bổ cho biết các bên chịu bao nhiêu trong tổng phí thuộc phạm vi. Mỗi bản phân bổ phải tham chiếu chính xác bảng phí và bản bảo lãnh đã dùng. Khi thay đổi, tạo phiên bản mới, ghi lý do và giữ bản cũ để giải thích lịch sử.

Không ghi đè `PB-M07/v1` bằng con số mới rồi để phiếu thu cũ trông như được thu theo `v2`. Thu ngân đã thu theo dữ kiện tại thời điểm `v1`; điều chỉnh sau đó phải nhìn thấy được.

### 3.3. Lớp tiền đã xác nhận

Khoản thu, hoàn và khoản bên bảo lãnh đã thanh toán có bằng chứng xác nhận riêng trong dữ liệu kiểm thử. Chỉ lớp này làm thay đổi số tiền thực nhận ròng trong mô hình. Các trạng thái “đề xuất”, “được duyệt hoàn”, “đã gửi yêu cầu” hoặc “đang đối chiếu” chưa chứng minh hoàn tiền đã hoàn tất.

Một màn hình có thể hiển thị đồng thời:

- Phần người bệnh chịu theo phân bổ hiện hành: 1.000.000 đồng.
- Đã thu người bệnh: 1.800.000 đồng.
- Đã hoàn xác nhận: 0 đồng.
- Đang thu vượt: 800.000 đồng.
- Yêu cầu hoàn đang chờ: 800.000 đồng.

Không hiển thị “còn thu vượt: 0 đồng” chỉ vì đã tạo yêu cầu hoàn.

## 4. Quy trình từ xác nhận mới đến đối chiếu

```mermaid
flowchart TD
    A["Tiếp nhận bản bảo lãnh sửa đổi giả lập"] --> B{"Đúng hồ sơ, lượt và phạm vi?"}
    B -->|Chưa rõ hoặc mâu thuẫn| C["Treo đối chiếu, giữ bản hiện hành"]
    B -->|Đúng| D["Lập đề xuất phân bổ mới"]
    D --> E["Kiểm tra dòng phí, bản hiện hành và yêu cầu đang xử lý"]
    E --> F{"Đủ điều kiện phê duyệt trong mô phỏng?"}
    F -->|Không| C
    F -->|Có| G["Người có quyền phê duyệt"]
    G --> H["Áp dụng phiên bản phân bổ mới có lưu vết"]
    H --> I["Tính lại theo tiền đã xác nhận"]
    I --> J{"Chênh lệch người bệnh"}
    J -->|Thu vượt| K["Lập yêu cầu xử lý, chưa ghi nhận đã hoàn"]
    J -->|Còn phải nộp| L["Ghi nhận khoản còn phải nộp theo quy trình giả lập"]
    J -->|Bằng không| M["Không tạo khoản thu hoặc hoàn mới"]
    K --> N["Theo dõi kết quả xác nhận từng phần"]
    N --> O["Đối chiếu và kết thúc khi không còn ngoại lệ"]
    L --> O
    M --> O
```

Các điểm kiểm soát quan trọng:

1. **Tiếp nhận không phải áp dụng:** lưu được bản đến muộn, trùng hoặc thiếu phạm vi mà không làm đổi số dư.
2. **Phê duyệt có căn cứ:** người duyệt thấy bảng so sánh trước/sau, chứng từ thu đã có và các yêu cầu hoàn chưa kết thúc.
3. **Áp dụng có phiên bản:** toàn bộ các dòng phân bổ liên quan cùng chuyển sang một phiên bản hợp lệ, không để nửa dòng cũ và nửa dòng mới.
4. **Xử lý chênh lệch có vòng đời riêng:** một bản phân bổ đã áp dụng có thể đi cùng yêu cầu hoàn còn chờ; không gộp thành một trạng thái “xong”.
5. **Đối chiếu có điều kiện kết thúc:** phải xét kết quả đã xác nhận, các khoản còn treo và các bản sửa đổi phát sinh sau đó.

## 5. Công thức đối chiếu trong mô hình giả lập

Ví dụ chỉ có hai bên chịu phí: người bệnh và bên bảo lãnh. Không có điều chỉnh phí, giảm giá, khoản thu khác, bên chi trả thứ ba hoặc chuyển số dư sang lượt khác.

Ký hiệu:

| Ký hiệu | Ý nghĩa |
|---|---|
| `D` | Tổng phí thuộc bảng phí đang đối chiếu |
| `G` | Phần bên bảo lãnh chịu theo phân bổ đã áp dụng |
| `P` | Phần người bệnh chịu theo phân bổ đã áp dụng |
| `C` | Tổng tiền người bệnh đã nộp được xác nhận |
| `R` | Tổng tiền hoàn người bệnh đã được xác nhận |
| `N = C - R` | Tiền người bệnh đã nộp ròng được xác nhận |
| `B` | Tiền bên bảo lãnh đã trả được xác nhận |

Trong phạm vi mô hình:

```text
D = G + P
Người bệnh còn phải nộp = max(P - N, 0)
Đang thu vượt phần người bệnh chịu = max(N - P, 0)
Phần bên bảo lãnh còn chưa trả = G - B
```

Công thức cuối chỉ dùng cho ca giả lập có `0 ≤ B ≤ G`; nếu thay đổi khiến `B > G`, phải tách một ngoại lệ đối chiếu của bên bảo lãnh, không ép phần âm sang người bệnh. Tiền bên bảo lãnh trả được ghi nhận riêng, không cộng vào `C`.

Với bộ giả định trên, có thể kiểm tra:

```text
(N + B)
+ Người bệnh còn phải nộp
+ Phần bên bảo lãnh còn chưa trả
- Đang thu vượt phần người bệnh chịu
= D
```

Đây là đẳng thức kiểm thử cho bộ dữ kiện đã nêu, không phải công thức kế toán hay quy tắc thanh toán dùng chung. Yêu cầu hoàn đang chờ không được trừ vào `R`. Nếu cần báo cáo số tiền đã dành cho yêu cầu hoàn, hiển thị thêm một cột độc lập.

## 6. Sản phẩm mẫu: tăng bảo lãnh sau khi đã thu đủ phần cũ

### 6.1. Dữ kiện ban đầu

Tất cả mã và giá trị dưới đây là giả lập. Bộ dữ liệu có một hồ sơ `NB-M07`, một lịch hẹn `LH-M07`, một lượt `LK-M07`. Ba dòng dịch vụ quy trình mang tên trung tính A, B, C; bài học không mô tả chỉ định lâm sàng hoặc cách thực hiện dịch vụ.

Đơn vị tiền: đồng; các số đã là số nguyên, không có quy đổi hoặc làm tròn trong tình huống.

| Dòng phí trên `BP-M07/v1` | Phí `D` | Bảo lãnh theo `PB/v1` | Người bệnh theo `PB/v1` | Bảo lãnh theo `PB/v2` | Người bệnh theo `PB/v2` |
|---|---:|---:|---:|---:|---:|
| Dịch vụ A, `CD-M07-A` | 1.200.000 | 600.000 | 600.000 | 900.000 | 300.000 |
| Dịch vụ B, `CD-M07-B` | 1.000.000 | 400.000 | 600.000 | 700.000 | 300.000 |
| Dịch vụ C, `CD-M07-C` | 800.000 | 200.000 | 600.000 | 400.000 | 400.000 |
| **Tổng** | **3.000.000** | **1.200.000** | **1.800.000** | **2.000.000** | **1.000.000** |

Các giá trị của `v2` là dữ kiện phê duyệt được cho sẵn, không được suy từ tỷ lệ bảo hiểm. Trong cả hai phiên bản, từng dòng và tổng đều bảo đảm phần người bệnh cộng phần bên bảo lãnh bằng phí của dòng đó.

Trước khi nhận `BL-M07/v2`:

- `BL-M07/v1` và `PB-M07/v1` đang được áp dụng.
- `PT-M07-01` xác nhận đã thu người bệnh 1.800.000 đồng cho đúng phạm vi này.
- Chưa có bản ghi hoàn; chưa nhận tiền từ bên bảo lãnh.
- Không có yêu cầu hoàn khác đang giữ số tiền cho cùng phiếu thu.

### 6.2. Đề xuất và áp dụng phiên bản mới

Nhân viên bảo lãnh tiếp nhận `BL-M07/v2`, kiểm tra đúng lượt, đúng ba dòng trên `BP-M07/v1`, rồi lập đề xuất `PB-M07/v2`. Người duyệt thấy phần bên bảo lãnh tăng 800.000 đồng và phần người bệnh giảm tương ứng 800.000 đồng.

Sau khi vai trò có thẩm quyền trong mô phỏng duyệt, hệ thống áp dụng `PB-M07/v2`. Phiếu thu gốc vẫn giữ 1.800.000 đồng. Hệ thống tính:

```text
P = 1.000.000
C = 1.800.000
R = 0
N = 1.800.000

Người bệnh còn phải nộp = 0
Đang thu vượt = 800.000
Phần bên bảo lãnh còn chưa trả = 2.000.000
```

Hệ thống mới xác định **chênh lệch cần xử lý**, chưa xác định tiền đã hoàn. Việc có đủ căn cứ hoàn theo quy trình mô phỏng, ai duyệt và bằng chứng kết quả hoàn là các bước tiếp theo.

### 6.3. Hoàn xác nhận từng phần

Ví dụ tiếp tục với một yêu cầu hoàn giả lập `YCH-M07-01` được phê duyệt tổng 800.000 đồng. Bộ kiểm thử lần lượt cung cấp hai kết quả hoàn xác nhận: `HT-M07-01` là 500.000 đồng và `HT-M07-02` là 300.000 đồng. Đây là các sự kiện mô phỏng, không phải chỉ dẫn thực hiện giao dịch.

| Mốc | Phân bổ hiện hành | `C` đã thu | `R` đã hoàn xác nhận | `N` nộp ròng | Đang thu vượt | Phần yêu cầu hoàn còn chờ |
|---|---|---:|---:|---:|---:|---:|
| S0: trước thay đổi | `PB/v1` | 1.800.000 | 0 | 1.800.000 | 0 | 0 |
| S1: áp dụng `PB/v2`, chưa lập yêu cầu | `PB/v2` | 1.800.000 | 0 | 1.800.000 | 800.000 | 0 |
| S2: duyệt yêu cầu hoàn 800.000 | `PB/v2` | 1.800.000 | 0 | 1.800.000 | 800.000 | 800.000 |
| S3: xác nhận hoàn lần một 500.000 | `PB/v2` | 1.800.000 | 500.000 | 1.300.000 | 300.000 | 300.000 |
| S4: xác nhận hoàn lần hai 300.000 | `PB/v2` | 1.800.000 | 800.000 | 1.000.000 | 0 | 0 |

Tại S4, chênh lệch người bệnh đã hết, nhưng bên bảo lãnh vẫn chưa trả 2.000.000 đồng trong dữ kiện này. Vì vậy không được đổi trạng thái toàn bộ lượt thành “đã thu đủ 3.000.000 đồng”.

Kiểm tra tại S3:

```text
N = 1.300.000; B = 0
Người bệnh còn phải nộp = 0
Bên bảo lãnh còn chưa trả = 2.000.000
Đang thu vượt = 300.000

1.300.000 + 0 + 0 + 2.000.000 - 300.000 = 3.000.000
```

Điểm kết thúc của **nhánh thay đổi và hoàn chênh lệch người bệnh** không phải điểm kết thúc của **đối chiếu tiền bên bảo lãnh**. Hai việc cần được theo dõi riêng.

### 6.4. Bộ đầu ra nghiệm thu của ca xuyên suốt

Sản phẩm của BA là bộ quy tắc và sổ đối chiếu mô phỏng có thể tái lập S0–S4, không phải lệnh thanh toán. Ngoài bảng dòng phí và các mốc ở trên, hồ sơ nghiệm thu tại S3 cần có đủ liên kết sau:

| Thành phần đầu ra | Giá trị và bằng chứng trong ca mẫu |
|---|---|
| Phạm vi được đối chiếu | `NB-M07`, `LK-M07`, `BP-M07/v1`, ba dòng `CD-M07-A/B/C`; không dùng `LH-M07` để suy ra phí |
| Căn cứ thay đổi | `BL-M07/v2` đã được kiểm tra đúng phạm vi; tổng phần bảo lãnh 2.000.000, người bệnh 1.000.000 |
| Lịch sử phân bổ | `PB-M07/v2` thay `PB-M07/v1`; tham chiếu bản nguồn và lưu bảng trước/sau của từng dòng |
| Dấu vết phê duyệt giả lập | Người lập `NV-LAP-M07` khác người duyệt `NV-DUYET-M07`; bản ghi `DUYET-PB-M07-02` gắn đúng `PB-M07/v2`, có mốc duyệt trước mốc áp dụng |
| Chứng từ gốc | `PT-M07-01` giữ nguyên 1.800.000; `YCH-M07-01` được duyệt 800.000, cùng phạm vi phiếu thu và lượt |
| Bằng chứng kết quả tại S3 | `HT-M07-01` xác nhận 500.000, tham chiếu `YCH-M07-01` và `PT-M07-01`; chưa tính `HT-M07-02` vì mốc này chưa có kết quả đó |
| Sổ đối chiếu tại S3 | `C=1.800.000`, `R=500.000`, `N=1.300.000`, `P=1.000.000`, thu vượt 300.000; giữ cho hoàn 300.000, khả dụng tạo yêu cầu mới bằng 0 |
| Trạng thái tách biệt | Phân bổ đã áp dụng; yêu cầu hoàn xác nhận một phần; bên bảo lãnh `B=0`, còn chưa trả 2.000.000 |

Các mã vai trò và phê duyệt bổ sung chỉ là chứng cứ giả lập của sản phẩm mẫu. Mốc duyệt, áp dụng, tiếp nhận kết quả phải được lưu riêng theo thứ tự sự kiện, không sửa thời điểm thu gốc cho khớp bản mới.

| Mã tiêu chí | Given — dữ kiện | When — sự kiện mô phỏng | Then — kết quả nghiệm thu |
|---|---|---|---|
| AC01 | S0, `PB/v1` hiện hành, `PT=1.800.000` | `PB/v2` được duyệt đúng quyền và áp dụng trên đúng bản nguồn | Từng dòng khớp bảng 6.1, tổng `D=G+P=3.000.000`; thu vượt 800.000, phiếu thu không đổi |
| AC02 | S1, `R=0` | Duyệt `YCH-M07-01` 800.000 nhưng chưa có kết quả | `R` vẫn 0, thu vượt vẫn 800.000; giữ 800.000, không tạo thêm yêu cầu trùng |
| AC03 | S2, yêu cầu còn giữ 800.000 | Nhận `HT-M07-01` 500.000 hợp lệ rồi nhận lại cùng nội dung | Chỉ một kết quả kinh tế được ghi; `R=500.000`, thu vượt và phần giữ đều 300.000 |
| AC04 | S3, chưa có xung đột | Nhận `HT-M07-02` 300.000 đúng tham chiếu | Sang S4: `R=800.000`, `N=P=1.000.000`, không còn thu vượt; không đánh dấu bên bảo lãnh đã trả |
| AC05 | Nhánh độc lập từ S2, bản `v3` đã duyệt như mục 8.1 | Áp dụng `v3` khi kết quả hoàn cũ chưa rõ | Hiển thị thu vượt 200.000 theo tiền xác nhận, đồng thời khóa yêu cầu mới và giữ ngoại lệ; không tự giải phóng yêu cầu 800.000 |

### 6.5. Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Gắn phiên bản với từng dòng phí:** tổng tiền đúng chưa đủ nếu bản bảo lãnh thuộc lượt khác. Giữ `BP/v1` và phạm vi ba dòng giúp phát hiện sai liên kết trước khi đổi phân bổ.
2. **Giữ chứng từ gốc, bổ sung sự kiện mới:** thay phân bổ bằng `v2` nhưng không sửa phiếu thu cho phép giải thích cả quyết định tại S0 lẫn chênh lệch tại S1.
3. **Tách thu vượt, giữ cho hoàn và kết quả xác nhận:** tại S3 cả thu vượt và phần giữ đều 300.000 nhưng khả dụng tạo yêu cầu mới bằng 0. Ba cột giúp tránh hoàn trùng mà không làm biến mất khoản đang chờ.
4. **Kết thúc theo từng nhánh:** S4 chỉ kết thúc chênh lệch người bệnh, không chứng minh đã nhận phần bên bảo lãnh. Ngoại lệ AC05 khóa yêu cầu mới dù màn hình đã có phân bổ mới; kết quả cũ được đối chiếu theo hai nhánh hủy xác nhận hoặc hoàn xác nhận ở mục 8.1.

## 7. Trạng thái phải thể hiện được việc gì còn dang dở

Không nên dùng một trường duy nhất như `paymentStatus = DONE` để bao phủ mọi đối tượng.

| Đối tượng | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Bản bảo lãnh sửa đổi | Tiếp nhận → Chờ kiểm tra → Được chấp nhận làm căn cứ / Bị từ chối / Chờ làm rõ | Tiếp nhận chưa làm thay đổi phân bổ |
| Đề xuất phân bổ | Nháp → Chờ duyệt → Được duyệt → Đã áp dụng | Chỉ bản đã áp dụng làm căn cứ tính số dư hiện hành |
| Phiên bản phân bổ cũ | Đã được thay thế | Vẫn tra cứu được, không xóa lịch sử |
| Yêu cầu hoàn | Nháp → Chờ duyệt → Được duyệt → Chờ kết quả → Xác nhận một phần → Hoàn tất | Chỉ phần kết quả đã xác nhận làm tăng `R` |
| Ngoại lệ kết quả | Chưa rõ kết quả / Đang đối chiếu / Thất bại được xác nhận | Kết quả chưa rõ không được coi là thất bại chắc chắn |
| Nhánh đối chiếu thay đổi | Chờ xử lý chênh lệch / Đã hết chênh lệch / Có xung đột phiên bản | Không thay cho trạng thái thu tiền của bên bảo lãnh |

Các tên này là từ vựng thiết kế của bài tập, không phải danh mục trạng thái bắt buộc của một chuẩn hoặc sản phẩm.

Nếu mô phỏng cho phép hủy yêu cầu hoàn, cần phân biệt:

- **Yêu cầu hủy:** đang chờ kết quả; số tiền đã giữ cho yêu cầu chưa được tự động giải phóng.
- **Hủy được xác nhận:** phần chưa hoàn mới đủ điều kiện giải phóng theo dữ kiện hiện hành.
- **Đã hoàn xác nhận:** không được sửa thành “chưa hoàn” chỉ vì người dùng bấm hủy sau đó; mọi điều chỉnh tiếp theo phải là nghiệp vụ mới có dấu vết.

## 8. Bảo lãnh lại thay đổi khi yêu cầu hoàn chưa xong

### 8.1. Bản giảm đến trước khi có kết quả hoàn

Xét nhánh độc lập từ S2, không cộng dồn với S3 hoặc S4. Bản `BL-M07/v3` đã được giả định kiểm tra và phê duyệt lại: bên bảo lãnh chịu 1.400.000 đồng, người bệnh chịu 1.600.000 đồng; tổng phí vẫn 3.000.000 đồng.

Tại thời điểm tiếp nhận `v3`, người bệnh đã nộp ròng 1.800.000 đồng và yêu cầu hoàn 800.000 đồng đang chờ kết quả. Nếu chỉ xét phân bổ mới với tiền đã xác nhận, số đang thu vượt là 200.000 đồng. Tuy nhiên, không được vừa tạo yêu cầu hoàn 200.000 đồng vừa để yêu cầu 800.000 đồng cũ tiếp tục chạy mà không kiểm soát.

Cần nhận diện xung đột và chuyển nhánh hoàn sang đối chiếu:

1. Ghi nhận bản sửa đổi mới và liên kết nó với đề xuất, yêu cầu hoàn đang bị ảnh hưởng.
2. Không cho tạo thêm yêu cầu hoàn cho cùng chênh lệch khi kết quả yêu cầu cũ chưa rõ.
3. Nếu yêu cầu cũ được xác nhận hủy trước khi hoàn, mới tính lại trên `v3` và xử lý phần chênh lệch 200.000 đồng theo phê duyệt mới.
4. Nếu yêu cầu cũ được xác nhận đã hoàn 800.000 đồng, ghi đúng kết quả đó. Khi `v3` được áp dụng, `N = 1.000.000`, `P = 1.600.000`; phần người bệnh còn phải nộp là 600.000 đồng trong mô hình.
5. Nếu kết quả cũ chưa rõ, giữ ngoại lệ đang mở; không giả định hủy đã thành công để mở hạn mức hoàn mới.

Có thể tạm chặn việc áp dụng phân bổ hoặc cho phép áp dụng nhưng khóa nhánh xử lý chênh lệch. Thiết kế phải chọn rõ một phương án. Trong bài tập này, cho phép ghi nhận `v3` làm bản phân bổ hiện hành sau phê duyệt, nhưng khóa việc tạo yêu cầu hoàn mới cho đến khi kết quả cũ được đối chiếu. Màn hình phải vẫn hiển thị xung đột đang mở.

### 8.2. Bản giảm đến sau khi đã hoàn đủ theo bản trước

Xét nhánh độc lập từ S4: đã hoàn xác nhận 800.000 đồng, `N = 1.000.000`. Khi `PB/v3` nêu trên được áp dụng, hệ thống ghi phần người bệnh còn phải nộp 600.000 đồng. Không phục hồi tiền đã hoàn bằng cách xóa `HT-M07-01`, `HT-M07-02` hoặc tăng lại phiếu thu gốc.

Trong bài học, đây là khoản chênh lệch mới cần quy trình thông báo và xử lý nội bộ được phê duyệt, không phải chỉ dẫn thu tiền thật hoặc kết luận ai có nghĩa vụ pháp lý thanh toán.

## 9. Chống trùng và kiểm soát đồng thời

### 9.1. Hai nhân viên cùng tạo yêu cầu hoàn

Tại S2, nếu 800.000 đồng đã được giữ cho yêu cầu đang xử lý, người thứ hai không được tạo thêm một yêu cầu khác cùng 800.000 đồng.

Trong ca mô phỏng không có ngoại lệ phiên bản:

```text
Chênh lệch còn thu vượt = max(N - P, 0)
Số đang giữ cho hoàn = tổng phần chưa kết thúc của các yêu cầu còn hiệu lực
Khả dụng cho yêu cầu hoàn mới = max(Chênh lệch còn thu vượt - Số đang giữ cho hoàn, 0)
```

Ngoài mức khả dụng trên, yêu cầu còn bị giới hạn bởi số tiền đã thu của phiếu thu gốc sau khi trừ các phần đã hoàn xác nhận và đang giữ trên chính phiếu thu đó. Không dùng số tiền một phiếu thu của lượt khác để bù hạn mức.

Ở S3, yêu cầu cũ đã hoàn 500.000 đồng và còn giữ 300.000 đồng. Khi đó chênh lệch thu vượt là 300.000 đồng, khả dụng tạo yêu cầu mới vẫn bằng 0, không phải 300.000 đồng. Khi có bản phân bổ mới xung đột, chặn tạo yêu cầu thay vì chỉ dựa vào công thức.

### 9.2. Bản phê duyệt cũ được áp dụng muộn

Đề xuất `PB/v2` phải ghi nó được tạo trên bản hiện hành nào. Nếu một phiên bản khác đã áp dụng trước, không tự động ghi đè. Đề xuất cần được tính lại hoặc chuyển kiểm tra xung đột. Việc kiểm tra phiên bản và áp dụng toàn bộ các dòng cần diễn ra như một thay đổi nhất quán.

### 9.3. Thông báo kết quả bị gửi lặp

Sự kiện giả lập `HT-M07-01` với số tiền 500.000 đồng có thể xuất hiện nhiều lần trong bộ kiểm thử. Hệ thống chỉ ghi nhận một kết quả kinh tế cho cùng mã kết quả và tham chiếu gốc. Nhận lặp cùng nội dung không làm tăng `R` lần nữa.

Nếu cùng mã nhưng số tiền hoặc tham chiếu khác, chuyển ngoại lệ kiểm tra; không coi là một lần hoàn bổ sung và không ghi đè bản cũ. Nếu chưa nhận kết quả, cần tra cứu và đối chiếu yêu cầu đang có, không tạo mã yêu cầu mới chỉ vì lần trước chờ lâu.

## 10. Quyền truy cập và trách nhiệm từng vai trò

| Vai trò trong mô phỏng | Được làm | Điểm hạn chế |
|---|---|---|
| Nhân viên tiếp nhận bảo lãnh | Xem đúng phạm vi phân công, nhập bản sửa đổi, liên kết chứng từ giả lập | Không tự xác nhận kết quả hoàn hoặc sửa phiếu thu |
| Người duyệt phân bổ | Xem trước/sau, căn cứ và ngoại lệ; phê duyệt hoặc trả về | Không phê duyệt khi thiếu phạm vi; không biến bản nháp thành tiền đã nhận |
| Thu ngân | Xem phần người bệnh chịu hiện hành, tiền đã thu, khoản đang chờ; lập yêu cầu xử lý theo quyền | Không sửa dữ kiện xác nhận bảo lãnh để tạo chênh lệch mong muốn |
| Người duyệt hoàn | Xem căn cứ hoàn, phiếu thu gốc, số đã hoàn và số đang giữ; duyệt trong hạn mức cấu hình giả lập | Không xác nhận đã hoàn chỉ dựa trên chính quyết định duyệt |
| Nhân viên đối chiếu | Ghi nhận kết quả được cung cấp trong bộ mô phỏng, xử lý trùng và ngoại lệ | Không thay đổi căn cứ lâm sàng, giá hoặc phạm vi bảo lãnh |
| Kiểm tra nội bộ | Xem lịch sử theo quyền, tái lập các mốc số liệu | Không được chỉnh sửa lịch sử nghiệp vụ |

Trong cấu hình học tập này, người lập đề xuất không tự duyệt đề xuất của mình. Người xác nhận kết quả chỉ được dùng bằng chứng đúng yêu cầu và đúng phạm vi được giao. Đây là kiểm soát nội bộ giả định, không phải khẳng định về yêu cầu pháp luật.

Các vai trò chỉ cần dữ liệu phục vụ đối chiếu. Không sao chép nội dung kết quả dịch vụ hoặc thông tin sức khỏe không liên quan vào lý do hoàn. Quyền xem hồ sơ người bệnh không tự động bao hàm quyền duyệt phân bổ hoặc hoàn tiền. Mỗi thao tác làm thay đổi trạng thái phải kiểm tra quyền hiện hành; không dựa duy nhất vào quyền lúc người dùng mở màn hình.

## 11. Dữ liệu và dấu vết cần giữ

Một bản đề xuất điều chỉnh nên có các nhóm trường sau, với tên trường tùy hệ thống:

| Nhóm | Dữ liệu tối thiểu trong tình huống |
|---|---|
| Định danh phạm vi | Hồ sơ, lượt, bảng phí và các dòng phí; không chỉ lưu tên hiển thị |
| Căn cứ | Mã và phiên bản bản bảo lãnh cũ/mới, trạng thái kiểm tra, tham chiếu chứng từ giả lập |
| So sánh phân bổ | Giá trị cũ/mới của từng bên trên từng dòng, tổng chênh lệch |
| Tiền tại thời điểm đề xuất | Phiếu thu, tổng đã thu, hoàn đã xác nhận, yêu cầu chưa xong, số đang giữ |
| Kiểm soát phiên bản | Phiên bản nguồn, phiên bản được duyệt, thời điểm áp dụng và bản thay thế |
| Phê duyệt | Người lập, người duyệt, kết quả, thời điểm, lý do trả về nếu có |
| Liên kết chênh lệch | Yêu cầu hoàn hoặc khoản còn phải nộp, kết quả từng phần, ngoại lệ còn mở |

Nhật ký sự kiện cần giải thích được: ai làm gì, trên đối tượng và phiên bản nào, trước/sau ra sao, vì lý do nào và căn cứ nào. Một nhãn “đã sửa” không đủ tái lập S0–S4.

Màn hình tra cứu lịch sử nên cho xem đồng thời:

1. Bảng phí được dùng ở thời điểm đó.
2. Bản bảo lãnh và phân bổ đang có hiệu lực trong hệ thống lúc đó.
3. Các khoản thu/hoàn đã được xác nhận tính đến mốc đó.
4. Yêu cầu còn chờ và ngoại lệ tại mốc đó.

Cần phân biệt thời điểm trên chứng từ với thời điểm hệ thống tiếp nhận hoặc áp dụng. Bản sửa đổi đến muộn có thể giải thích dữ kiện quá khứ nhưng không được làm biến mất việc trước đó thu ngân đã xử lý theo bản cũ.

## 12. Các nhánh liên quan không được suy diễn

### 12.1. Trùng lịch hẹn

Hai lịch hẹn giống nhau không chứng minh có hai khoản phí, cũng không chứng minh một khoản thu là thu thừa. Phải đối chiếu lượt, chỉ định và dòng phí thực sự thuộc phạm vi. Xử lý trùng lịch là luồng riêng, không tự sinh yêu cầu hoàn từ việc hủy một lịch hẹn.

### 12.2. Phát hiện trùng hồ sơ người bệnh

Không tự gộp hồ sơ chỉ để khớp bản bảo lãnh. Chuyển qua quy trình kiểm tra, người có quyền phê duyệt và lưu liên kết định danh cũ/mới. Trong lúc chưa rõ chủ thể của phiếu thu hoặc bản bảo lãnh, treo nhánh điều chỉnh liên quan. Ngay cả sau khi gộp hồ sơ được duyệt, lịch sử từng phiếu thu và lượt vẫn phải truy vết được; không tự chuyển số dư giữa các lượt.

### 12.3. Hủy dịch vụ đã thu tiền

Hủy dịch vụ có thể làm thay đổi `D`, trong khi sửa bảo lãnh thay đổi phân bổ `G`, `P`. Đây là hai căn cứ khác nhau. Không lấy 800.000 đồng chênh lệch của ca chính rồi cộng thêm toàn bộ giá dịch vụ hủy mà chưa tính lại bảng phí và phân bổ theo từng dòng.

Nếu có điều chỉnh dòng phí được phê duyệt trong mô phỏng, cần tạo phiên bản bảng phí mới, xác định lại phạm vi bảo lãnh tương ứng và chỉ xử lý một lần chênh lệch sau đối chiếu. Bài học không đặt ra quy tắc khi nào một dịch vụ được phép hủy hoặc được hoàn.

### 12.4. Kết quả dịch vụ được điều chỉnh

Phiên bản kết quả mới phải giữ liên kết với bản trước theo quy trình riêng. Không tự động thay phần bảo lãnh, giá hay trạng thái hoàn chỉ vì kết quả thay đổi. Nếu xuất hiện căn cứ nghiệp vụ tài chính riêng đã được kiểm tra và phê duyệt, hệ thống liên kết căn cứ đó với đề xuất tương ứng; không suy ra từ nội dung kết quả hoặc quy tắc chăm sóc.

### 12.5. Chuyển sang lượt hoặc người nhận khác

Số đang thu vượt không tự trở thành tiền đặt cọc cho lịch hẹn tiếp theo và không tự chuyển sang hồ sơ khác. Ngoài phạm vi bài tập này, mọi lựa chọn như vậy cần quy trình riêng. Ở đây hệ thống chỉ hiển thị chênh lệch và tình trạng xử lý đúng phiếu thu, đúng lượt.

## 13. Kịch bản kiểm thử nghiệp vụ

Các kịch bản dùng dữ liệu mô phỏng, không kết nối hệ thống thanh toán hoặc dữ liệu cá nhân thật.

| Mã | Dữ kiện/Thao tác | Kết quả mong đợi |
|---|---|---|
| K01 | Nhận `BL/v2` nhưng chưa kiểm tra | Lưu bản đến; `PB/v1` vẫn hiện hành, số dư chưa đổi |
| K02 | Áp dụng `PB/v2` hợp lệ theo ca chính | `P=1.000.000`, đang thu vượt 800.000; `PT` vẫn 1.800.000 |
| K03 | Duyệt yêu cầu hoàn 800.000, chưa có kết quả | `R=0`; vẫn đang thu vượt 800.000; đang giữ 800.000 |
| K04 | Xác nhận hoàn 500.000 | `R=500.000`, nộp ròng 1.300.000, còn thu vượt và đang giữ 300.000 |
| K05 | Nhận lặp kết quả hoàn 500.000 cùng mã, cùng nội dung | Không tăng `R` lần hai; vẫn còn thu vượt 300.000 |
| K06 | Xác nhận tiếp 300.000 | `R=800.000`, nộp ròng 1.000.000; hết chênh lệch người bệnh; bên bảo lãnh còn chưa trả 2.000.000 |
| K07 | Cùng mã kết quả nhưng số tiền khác | Treo ngoại lệ, không ghi đè và không cộng thêm |
| K08 | Hai nhân viên tạo yêu cầu trên cùng 800.000 đang thu vượt | Tổng phần đang giữ sau thao tác không vượt 800.000 và hạn mức phiếu thu gốc; yêu cầu trùng không được tạo thêm |
| K09 | Áp dụng đề xuất dựa trên phiên bản đã bị thay thế | Không ghi đè bản mới; yêu cầu đối chiếu lại |
| K10 | Nhận `v3` trong khi yêu cầu 800.000 chưa rõ kết quả | Ghi nhận xung đột, khóa yêu cầu hoàn mới; không tự xem yêu cầu cũ đã hủy |
| K11 | Nhánh từ S4: áp dụng `v3`, `P=1.600.000` | Còn phải nộp 600.000 trong mô hình; giữ nguyên lịch sử hoàn 800.000 |
| K12 | Người chỉ có quyền xem thử phê duyệt hoặc ghi kết quả | Từ chối thao tác; không đổi phân bổ hoặc số tiền đã xác nhận |
| K13 | Bản bảo lãnh cùng tên người bệnh nhưng khác lượt hoặc thiếu dòng phí | Chờ làm rõ, không áp dụng theo tên hoặc tổng tiền |
| K14 | Kết quả dịch vụ có phiên bản mới nhưng không có căn cứ điều chỉnh phí | Không đổi bảng phí, phân bổ hoặc tiền đã thu/hoàn |

K01–K06 là một chuỗi. K07–K14 là các nhánh kiểm thử độc lập theo mốc được nêu; không cộng tiền của các nhánh vào ca chính.

## Lỗi thường gặp và cách sửa

| Sai sót | Vì sao sai trong ca này | Cách sửa |
|---|---|---|
| Sửa phiếu thu từ 1.800.000 thành 1.000.000 | Làm mất bằng chứng đã nhận 1.800.000; không giải thích 800.000 còn lại | Giữ phiếu thu, thêm phân bổ mới và bản ghi xử lý chênh lệch |
| Đưa phần bảo lãnh tăng vào “tiền đã nhận” | Bản xác nhận chưa chứng minh bên bảo lãnh đã trả | Theo dõi phân bổ và tiền bên bảo lãnh trả ở hai lớp |
| Trừ ngay yêu cầu hoàn khỏi tiền nộp ròng | Làm số dư trông đúng trước khi có kết quả | Chỉ cộng vào `R` phần hoàn đã xác nhận; hiển thị phần chờ riêng |
| Đổi nhãn yêu cầu hoàn thành “đã hoàn” khi người duyệt bấm duyệt | Nhầm quyết định nội bộ với kết quả xử lý | Tách duyệt, chờ kết quả, một phần và hoàn tất |
| Tính chênh lệch chỉ bằng `G mới - G cũ` | Bỏ qua tiền đã hoàn, phí thay đổi và phạm vi dòng | Tính lại trên phân bổ hiện hành, phí đúng phiên bản và tiền đã xác nhận |
| Tự áp dụng bản mới nhất theo thời điểm nhận | Bản nhận muộn có thể sai phạm vi, cũ hơn hoặc chưa được duyệt | Kiểm tra phiên bản, quan hệ thay thế và thẩm quyền |
| Thử lại bằng yêu cầu hoàn mới khi kết quả cũ chưa rõ | Có thể tạo hai yêu cầu cho cùng một chênh lệch | Giữ tham chiếu cũ, đối chiếu kết quả và khóa phần còn treo |
| Gộp mọi trạng thái thành “đã thanh toán” | Không biết người bệnh đã xong nhưng bên bảo lãnh còn nợ trong mô hình | Hiển thị trạng thái từng bên và từng luồng đối chiếu |

## Bài thực hành

Mỗi bài dưới đây là một bộ dữ liệu độc lập, đơn vị đồng; không cộng các lượt hoặc nhánh vào `LK-M07`. Mọi bản sửa đổi và kết quả xác nhận đều là dữ kiện kiểm thử được cho sẵn, không yêu cầu xác minh quyền lợi hoặc xử lý tiền thật.

### Bài 1 — Lập bảng đối chiếu trước/sau

Không cộng ca này vào `LK-M07`. Một lượt giả lập khác có tổng phí cố định 2.400.000 đồng, ban đầu bên bảo lãnh chịu 900.000 đồng, người bệnh chịu 1.500.000 đồng. Bộ dữ liệu xác nhận đã thu người bệnh 1.200.000 đồng, chưa hoàn và chưa nhận tiền từ bên bảo lãnh. Bản sửa đổi hợp lệ được duyệt phân bổ lại: bên bảo lãnh chịu 1.400.000 đồng, người bệnh chịu 1.000.000 đồng. Không có yêu cầu xử lý khác đang mở.

Hãy lập bảng trước/sau với các cột: phần người bệnh chịu, tiền đã thu, tiền đã hoàn xác nhận, tiền nộp ròng, còn phải nộp, đang thu vượt và phần bên bảo lãnh còn chưa trả. Sau đó mô tả sự khác biệt giữa hai sự kiện:

1. Yêu cầu hoàn 200.000 đồng vừa được duyệt, chưa có kết quả.
2. Bộ dữ liệu cung cấp kết quả hoàn 200.000 đồng đã được xác nhận.

Cuối cùng, chỉ ra những đối tượng phải giữ nguyên lịch sử, những đối tượng cần phiên bản mới, và trạng thái nào không được kết luận là đã hoàn tất khi bên bảo lãnh chưa trả tiền. Câu trả lời phải dựa trên phạm vi và số liệu được cung cấp, không suy ra quyền lợi hoặc quy tắc điều trị.

### Bài 2 — Kết quả lặp và kết quả khác nội dung

Lượt `LK-B02` có `D=2.700.000`, `G=1.600.000`, `P=1.100.000`, `C=1.600.000`, `B=0`. Yêu cầu `YCH-B02` được duyệt 500.000, gắn phiếu thu `PT-B02`. Đã ghi kết quả `HT-B02-A` 200.000, nên `R=200.000` và phần giữ còn 300.000. Không có xung đột phiên bản.

Xét ba nhánh độc lập từ cùng ảnh chụp này: (a) nhận lại `HT-B02-A` 200.000 cùng tham chiếu; (b) nhận `HT-B02-A` nhưng số tiền 250.000; (c) nhận kết quả mới `HT-B02-B` 300.000 đúng `YCH-B02` và `PT-B02`.

Đầu ra: lập bảng cho ảnh chụp gốc và từng nhánh gồm `R`, `N`, thu vượt, phần giữ, khả dụng tạo yêu cầu mới và cách xử lý sự kiện. Giải thích vì sao không cộng tiền của ba nhánh với nhau.

### Bài 3 — Giảm bảo lãnh trong lúc hoàn chưa rõ kết quả

Lượt `LK-B03` có tổng phí cố định 3.600.000. Bản `PB-B03/v1` phân bổ `G=2.400.000`, `P=1.200.000`; đã thu người bệnh 1.800.000, `R=0`, `B=0`. Yêu cầu hoàn 600.000 đã duyệt và đang chờ kết quả, chưa thể xác định đã hủy hay đã hoàn. Bản `PB-B03/v2` được giả định duyệt hợp lệ với `G=2.000.000`, `P=1.600.000`.

Đầu ra: chọn chính sách của bài học là áp dụng bản phân bổ mới nhưng khóa tạo yêu cầu hoàn mới; tính số dư ngay sau áp dụng. Sau đó vẽ bảng hai nhánh độc lập: (a) yêu cầu cũ được xác nhận hủy toàn bộ trước khi hoàn; (b) yêu cầu cũ được xác nhận đã hoàn 600.000. Mỗi nhánh nêu `R`, `N`, thu vượt/còn phải nộp, phần giữ cũ và điều kiện mở xử lý chênh lệch mới. Không coi việc gửi yêu cầu hủy là bằng chứng hủy thành công.

### Bài 4 — Nghiệm thu phê duyệt đồng thời và quyền thay đổi

Lượt `LK-B04`, bảng phí `BP-B04/v1` có `D=4.000.000`, phân bổ hiện hành `PB-B04/v1` là `G=2.500.000`, `P=1.500.000`. Tiền xác nhận: `C=2.000.000`, `R=200.000`, `B=0`; không có yêu cầu hoàn đang mở. Đề xuất `PB-B04/v2` được lập trên `v1`, dự kiến `G=2.700.000`, `P=1.300.000` nhưng chưa áp dụng. Trong lúc đó, một đề xuất khác đã được duyệt và áp dụng hợp lệ thành `PB-B04/v3`, với `G=2.600.000`, `P=1.400.000`. Người từng có quyền duyệt và áp dụng `NV-B04` đã bị thu hồi cả hai quyền trước lúc gửi thao tác áp dụng `v2` muộn. Người lập `v2` là `NV-LAP-B04`, có quyền duyệt đề xuất do người khác lập nhưng không được tự duyệt.

Đầu ra: viết ít nhất bốn tiêu chí Given–When–Then cho việc áp dụng muộn, kiểm tra quyền hiện hành, người lập tự duyệt và xem lịch sử theo quyền. Tính số dư theo `v3`; đề xuất bộ trường dấu vết đủ tái lập vì sao `v2` không được áp dụng. Mỗi tiêu chí thử độc lập từ ảnh chụp sau `v3`, không sửa số phiếu thu hoặc kết quả hoàn để làm kiểm thử qua.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đúng như sau; `B=0` ở mọi mốc nên phần bên bảo lãnh còn chưa trả bằng `G` hiện hành.

| Mốc | `P` | `C` | `R` | `N` | Còn phải nộp | Thu vượt | Bên bảo lãnh còn chưa trả |
|---|---:|---:|---:|---:|---:|---:|---:|
| Trước sửa đổi | 1.500.000 | 1.200.000 | 0 | 1.200.000 | 300.000 | 0 | 900.000 |
| Áp dụng bản mới | 1.000.000 | 1.200.000 | 0 | 1.200.000 | 0 | 200.000 | 1.400.000 |
| Yêu cầu hoàn 200.000 được duyệt | 1.000.000 | 1.200.000 | 0 | 1.200.000 | 0 | 200.000 | 1.400.000 |
| Hoàn 200.000 được xác nhận | 1.000.000 | 1.200.000 | 200.000 | 1.000.000 | 0 | 0 | 1.400.000 |

Bản bảo lãnh và phân bổ cần phiên bản mới; giữ nguyên phiếu thu, lịch sử phê duyệt và mọi kết quả đã xác nhận. Khi mới duyệt hoàn, phần giữ là 200.000 nhưng `R` chưa đổi; khi đã hoàn xác nhận thì phần giữ về 0. Nhánh người bệnh có thể kết thúc, còn nhánh bên bảo lãnh chưa trả 1.400.000 nên toàn lượt không được gắn nhãn đã thu đủ.

**Bài 2.** Mỗi nhánh bắt đầu lại từ ảnh chụp gốc, không nhận kết quả của nhánh trước.

| Ảnh chụp/nhánh | `R` | `N` | Thu vượt | Phần giữ | Khả dụng mới | Xử lý |
|---|---:|---:|---:|---:|---:|---|
| Gốc | 200.000 | 1.400.000 | 300.000 | 300.000 | 0 | Yêu cầu còn chờ một phần |
| (a) Lặp đúng `HT-B02-A` | 200.000 | 1.400.000 | 300.000 | 300.000 | 0 | Nhận diện lặp, không thêm kết quả kinh tế |
| (b) Cùng mã, khác số tiền | 200.000 | 1.400.000 | 300.000 | 300.000 | 0 | Giữ dữ liệu cũ, mở ngoại lệ, không ghi đè hoặc cộng 250.000 |
| (c) `HT-B02-B` hợp lệ | 500.000 | 1.100.000 | 0 | 0 | 0 | Ghi kết quả mới 300.000, kết thúc yêu cầu |

Ở nhánh (b), trạng thái ngoại lệ phải hiển thị dù số tiền chưa thay đổi. Ba nhánh là các tình huống thay thế để kiểm thử cùng đầu vào, không phải ba lần hoàn liên tiếp.

**Bài 3.** Ngay sau áp dụng `v2`: `P=1.600.000`, `R=0`, `N=1.800.000`, còn thu vượt 200.000, bên bảo lãnh còn chưa trả 2.000.000. Yêu cầu cũ còn giữ 600.000 và kết quả chưa rõ nên bắt buộc khóa yêu cầu mới; không chỉ tính mức khả dụng rồi coi ngoại lệ đã được xử lý.

| Nhánh kết quả cũ | `R` | `N` | Thu vượt | Còn phải nộp | Phần giữ cũ | Tiếp tục xử lý trong mô hình |
|---|---:|---:|---:|---:|---:|---|
| (a) Hủy được xác nhận trước khi hoàn | 0 | 1.800.000 | 200.000 | 0 | 0 | Đóng xung đột cũ, kiểm tra lại phiên bản và quyền; nếu không có yêu cầu khác, khả dụng mới là 200.000, vẫn cần quy trình duyệt riêng |
| (b) Hoàn 600.000 được xác nhận | 600.000 | 1.200.000 | 0 | 400.000 | 0 | Ghi đúng kết quả, đóng yêu cầu cũ; ghi chênh lệch mới còn phải nộp 400.000 theo `v2`, không xóa hoàn cũ |

Trong cả hai nhánh, phải có bằng chứng kết quả rõ và kiểm tra không còn ngoại lệ khác trước khi mở xử lý mới. Bản sửa đổi chỉ thay phân bổ, không thể hủy ngược một kết quả hoàn đã xác nhận.

**Bài 4.** Theo `v3`: `N=2.000.000-200.000=1.800.000`, `P=1.400.000`, thu vượt 400.000, còn phải nộp 0; bên bảo lãnh còn chưa trả 2.600.000. Không lấy `P=1.300.000` của bản đề xuất muộn để hiển thị thu vượt 500.000.

| Given | When | Then |
|---|---|---|
| `v3` hiện hành; tài khoản kiểm thử khác vẫn có quyền áp dụng | Gửi áp dụng `v2` có bản nguồn `v1` | Từ chối do xung đột phiên bản, giữ `v3` và các số dư; chuyển đề xuất về đối chiếu lại |
| `NV-B04` đã mất quyền | Gửi thao tác áp dụng `v2` muộn | Từ chối do quyền hiện hành không đủ, không đổi dữ liệu; lưu kết quả kiểm tra quyền để điều tra cùng xung đột phiên bản |
| `NV-LAP-B04` có quyền duyệt đề xuất người khác nhưng là tác giả đề xuất này | Tự gửi duyệt đề xuất của mình | Từ chối tự duyệt theo cấu hình học tập, không tạo dấu vết duyệt thành công |
| Người kiểm tra có quyền đọc lịch sử đúng `LK-B04` nhưng không có quyền sửa | Tra cứu `v1`, `v3`, đề xuất `v2` và chứng từ | Cho xem liên kết và lý do từ chối đúng phạm vi; không cho sửa, không kèm dữ liệu sức khỏe không cần thiết |

Dấu vết cần lưu mã thao tác/yêu cầu, người thực hiện, quyền được kiểm tra tại thời điểm thao tác, kết quả và lý do từ chối, lượt/bảng phí, bản nguồn `v1`, bản dự định `v2`, bản thực tế `v3`, căn cứ sửa đổi, người lập/duyệt và các mốc tiếp nhận–duyệt–áp dụng. Giữ tham chiếu chứng từ `C`, `R` không đổi để tái lập số dư. Tách kiểm thử xung đột với kiểm thử mất quyền giúp chứng minh cả hai kiểm soát đều hoạt động, không bị một lỗi che mất lỗi kia.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bản bảo lãnh được chấp nhận làm căn cứ vẫn không phải bằng chứng bên bảo lãnh đã trả tiền?
2. Hai màn hình đều hiển thị thu vượt 300.000 nhưng một nơi đang giữ cho yêu cầu hoàn 300.000, nơi còn lại không có yêu cầu mở. Khả năng tạo yêu cầu mới khác nhau thế nào nếu không có ngoại lệ khác?
3. Tại sao chỉ dùng phần tăng của `G` để xác định số cần hoàn là không đủ sau khi đã có kết quả hoàn một phần?
4. Vì sao tại S4 không được kết luận toàn lượt đã thu đủ dù người bệnh không còn chênh lệch?
5. Nếu bản sửa đổi làm `G` nhỏ hơn tiền bên bảo lãnh đã trả `B`, vì sao không dùng công thức `G-B` như khoản phải nộp của người bệnh?
6. Gộp hồ sơ người bệnh đã được duyệt hoặc điều chỉnh kết quả có lưu vết có tự động là căn cứ sửa phân bổ và hoàn tiền không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Bản được chấp nhận là căn cứ để lập và duyệt phân bổ; chỉ bằng chứng khoản trả đã xác nhận mới làm tăng `B`. Trộn hai lớp khiến số tiền nhận trông cao hơn dữ kiện thực tế của mô hình.
2. Nơi giữ 300.000 có khả dụng mới bằng 0; nơi không giữ có thể có khả dụng 300.000 nếu phiếu thu gốc còn đủ hạn mức và các điều kiện duyệt khác đều đạt. Thu vượt là số dư, không phải quyền tự động tạo thêm yêu cầu.
3. Phải dùng `N=C-R` cùng `P` hiện hành và phạm vi bảng phí. Tại S3, phần tăng của `G` so với ban đầu vẫn 800.000 nhưng chỉ còn thu vượt 300.000, lại đã được giữ cho yêu cầu cũ nên không còn khả dụng mới.
4. S4 chỉ có `N=P=1.000.000`; `B=0` trong khi phần bên bảo lãnh chịu là 2.000.000. Nhánh người bệnh hết chênh lệch không đồng nghĩa tiền của cả hai bên đã được xác nhận đủ.
5. Khi `B>G`, giả định áp dụng công thức ở mục 5 không còn đúng. Đây là ngoại lệ đối chiếu riêng của bên bảo lãnh; không tự chuyển số âm thành phần người bệnh chịu hoặc xóa bằng chứng đã trả.
6. Không. Gộp hồ sơ thay liên kết định danh có kiểm soát, còn điều chỉnh kết quả thay phiên bản kết quả; cả hai đều không tự xác lập căn cứ thay phí hoặc bảo lãnh. Cần căn cứ nghiệp vụ riêng đã được kiểm tra, đúng phạm vi và phê duyệt, đồng thời vẫn giữ lịch sử gốc.

</details>

## Checklist trước khi xuất bản

- [ ] Hồ sơ, lịch hẹn, lượt, chỉ định, kết quả và dòng phí có mã riêng; không dùng trùng lịch hoặc trùng tên để suy ra thu vượt.
- [ ] Bản sửa đổi được kiểm tra đúng lượt, bảng phí, dòng phí và quan hệ phiên bản; bản nhận chưa kiểm tra không đổi phân bổ.
- [ ] Mỗi dòng và tổng của mọi bản phân bổ được áp dụng đều thỏa `D=G+P` trong phạm vi hai bên của bài.
- [ ] Phiếu thu gốc giữ nguyên; có thể tái lập `C`, `R`, `N=C-R`, phần còn phải nộp và thu vượt tại từng mốc S0–S4.
- [ ] Duyệt hoàn hoặc yêu cầu hủy chưa xác nhận không làm đổi `R`; kết quả hoàn một phần giảm đúng phần giữ còn lại.
- [ ] Hạn mức yêu cầu mới xét đồng thời thu vượt, phần đang giữ và hạn mức phiếu thu gốc; hai nhân viên không giữ trùng một số tiền.
- [ ] Kết quả lặp đúng không được tính hai lần; cùng mã khác nội dung phải mở ngoại lệ, không ghi đè.
- [ ] Bản `v3` đến khi hoàn chưa rõ kết quả khóa yêu cầu mới; hai nhánh hủy xác nhận và hoàn xác nhận có kết quả số dư riêng.
- [ ] Bản đề xuất dựa trên phiên bản cũ không ghi đè bản hiện hành; kiểm tra quyền tại thời điểm đổi trạng thái và ngăn người lập tự duyệt.
- [ ] S4 không bị gắn nhãn đã thu đủ toàn lượt khi `B=0`; trường hợp `B>G` được tách thành ngoại lệ, không đẩy sang người bệnh.
- [ ] Nhật ký đủ người–quyền–đối tượng–phiên bản–mốc–lý do, không kèm nội dung sức khỏe không phục vụ đối chiếu; lịch sử chỉ được đọc theo quyền.
- [ ] Bài tập, đáp án và tài liệu chỉ dùng dữ kiện giả lập; không biến hủy dịch vụ, gộp hồ sơ hoặc sửa kết quả thành căn cứ hoàn tự động và không phát sinh giao dịch thật.

## Tổng kết

Thay đổi bảo lãnh sau khi thu tiền là bài toán đồng bộ **căn cứ phân bổ**, **lịch sử tiền đã xác nhận** và **trạng thái xử lý chênh lệch**. Thiết kế tốt giữ được cả ba lớp, giải thích được từng mốc và không che khoản còn chờ dưới một nhãn hoàn thành.

Trong ca chính, phần người bệnh chịu giảm từ 1.800.000 xuống 1.000.000 đồng. Chỉ sau hai kết quả hoàn xác nhận tổng 800.000 đồng, tiền nộp ròng mới còn 1.000.000 đồng. Bên bảo lãnh vẫn còn chưa trả 2.000.000 đồng theo dữ kiện. Giữ rõ các con số và trạng thái này giúp quy trình vận hành được kiểm chứng mà không suy diễn sang quyền lợi, giao dịch thật hoặc quyết định chăm sóc.

## Tài liệu tham khảo

Các liên kết dưới đây dùng phiên bản HL7 FHIR R4 v4.0.1 cố định để tra cứu ranh giới trao đổi dữ liệu, không khẳng định đây là phiên bản FHIR mới nhất. Tên trạng thái, mã, quy tắc duyệt và công thức đối chiếu trong bài là thiết kế mô phỏng; không phải ánh xạ FHIR bắt buộc, chuẩn kế toán hoặc quy tắc bảo lãnh áp dụng tại Việt Nam.

1. [HL7 FHIR R4 — ClaimResponse, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/claimresponse.html): Tra cứu phản hồi xử lý yêu cầu, tiền dự kiến và sự khác biệt giữa phản hồi phân xử/cho phép với việc chi trả đã xảy ra; không dùng để tự xác định quyền lợi thật.
2. [HL7 FHIR R4 — PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html): Tra cứu liên kết khoản chi trả tổng với các khoản chi tiết để đối chiếu; phân biệt với ClaimResponse. Nguồn này không phải quy trình hoàn tiền người bệnh hoặc bằng chứng tự thân của kết quả hoàn trong bài.
3. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): Tra cứu cách mô tả hoạt động tạo/sửa một phiên bản, tác nhân và nguồn liên quan, hỗ trợ truy vết căn cứ từ bản bảo lãnh sang phiên bản phân bổ.
4. [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký sự kiện và quyết định kiểm soát truy cập, phục vụ kiểm tra ai thao tác trên đối tượng nào; nhật ký không thay thế chứng từ thu hoặc bằng chứng hoàn đã xác nhận.
