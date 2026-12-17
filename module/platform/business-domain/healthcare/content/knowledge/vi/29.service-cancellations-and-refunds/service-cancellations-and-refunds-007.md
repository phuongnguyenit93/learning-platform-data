# Hoàn một phần trong giao dịch đã thanh toán nhiều dịch vụ

> **Trọng tâm bài học:** Ghi nhận một yêu cầu hoàn một phần đã được phê duyệt vào đúng phân bổ của giao dịch nhiều dịch vụ, đồng thời chứng minh mọi phân bổ ngoài phạm vi không đổi. **Nguyên tắc cốt lõi:** Tách đề xuất, giữ chỗ nội bộ và xác nhận; mỗi chuyển trạng thái phải khớp yêu cầu, phân bổ, giá trị và dấu vết mờ thay vì chỉ khớp tổng giao dịch.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt giao dịch, dòng chỉ định dịch vụ, phân bổ thanh toán và dòng hoàn.
- Tính riêng giá trị đã xác nhận hoàn, giữ chỗ nội bộ và chưa cam kết trên từng phân bổ.
- Theo dõi một yêu cầu từ đề xuất đến giữ chỗ và xác nhận mà không ghi nhận hai lần.
- Chứng minh bằng số liệu rằng hoàn một phần ở một dòng không làm đổi các dòng khác.
- Đặc tả bằng chứng, quyền truy cập và các nhánh ngoại lệ cần có trong bài kiểm thử.

## 1. Bối cảnh và phạm vi phân tích

Một giao dịch thanh toán có thể được phân bổ cho nhiều dòng dịch vụ. Khi một phần giá trị của một dòng được phê duyệt hoàn lại, không thể chỉ ghi một con số hoàn ở cấp giao dịch rồi coi mọi dòng dịch vụ đã được xử lý. Phân tích nghiệp vụ cần trả lời được: phần hoàn thuộc phân bổ nào, phần nào mới là đề xuất, phần nào đang được giữ chỗ nội bộ và phần nào đã được xác nhận ghi nhận.

> Bài học chỉ dùng sổ quản trị giả lập và các đầu vào mờ đã được cung cấp. Số được phê duyệt là dữ kiện đầu vào, không phải kết luận về quyền được hoàn. Không có người bệnh thật, dữ liệu thanh toán thật, thao tác hoàn thật, hướng dẫn cổng thanh toán hoặc ngân hàng. Các phép tính dưới đây là kiểm tra tính nhất quán dữ liệu, không phải tư vấn tài chính, pháp lý, chẩn đoán hay điều trị.

Trong mô hình này, một yêu cầu hoàn một phần **đã được phê duyệt**. Nhiệm vụ của người phân tích là mô tả cách sổ quản trị ghi nhận đúng yêu cầu đó, đồng thời bảo toàn các phân bổ không liên quan. Bài không quyết định dịch vụ nào được hủy, ai đủ điều kiện được hoàn hoặc cần hoàn qua phương tiện nào.

## 2. Phân biệt các đối tượng trước khi cộng trừ

Trong phạm vi BUSINESS_DOMAIN_HEALTHCARE, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là các đối tượng khác nhau. Hồ sơ phục vụ nhận diện; lịch hẹn mô tả kế hoạch; lượt khám là lần tiếp nhận/vận hành; chỉ định là yêu cầu thực hiện dịch vụ; kết quả là thông tin đầu ra có thể có phiên bản. **Không đối tượng nào trong số đó thay thế định danh phân bổ thanh toán.**

Bài này không chứa các đối tượng nhận diện người bệnh. Các mã dòng chỉ định bên dưới chỉ là mã mờ của tình huống học tập, không cho biết loại dịch vụ hay tình trạng lâm sàng.

| Đối tượng | Vai trò trong sổ giả lập | Điều không được suy diễn |
|---|---|---|
| Giao dịch `PAY-07` | Gốc để đối chiếu tổng giá trị đã phân bổ | Không đồng nghĩa với một lịch hẹn hoặc một dịch vụ |
| Dòng dịch vụ `LINE-A`, `LINE-B`, `LINE-C` | Xác định dòng chỉ định mà phân bổ hướng tới | Không dùng tên dịch vụ để thay thế mã dòng |
| Phân bổ `AL-A`, `AL-B`, `AL-C` | Liên kết giao dịch với một dòng dịch vụ và giá trị gốc | Không ghi đè giá trị gốc để biểu diễn hoàn |
| Yêu cầu `REQ-07` | Yêu cầu hoàn một phần đã được phê duyệt | Phê duyệt không phải là xác nhận đã ghi nhận hoàn |
| Dòng hoàn `REF-07` | Gắn một phần giá trị hoàn với đúng một phân bổ | Không được treo lơ lửng chỉ ở cấp giao dịch |
| Dấu vết xác nhận `EVT-07` | Tham chiếu mờ cho việc xác nhận trong mô phỏng | Không phải chỉ dẫn thực hiện giao dịch thật |

Quan hệ chính là `giao dịch 1 → nhiều phân bổ`. Một phân bổ có thể có nhiều dòng hoàn theo thời gian. Nếu một yêu cầu bao phủ nhiều phân bổ thì phải tách các dòng hoàn và kiểm tra từng dòng; không dồn thành một dòng không xác định được nguồn. Tình huống chính chỉ hoàn ở `AL-B` để làm rõ việc bảo toàn phần không liên quan.

```mermaid
flowchart LR
    P["PAY-07: giao dịch giả lập"] --> A["AL-A: 400 đv"]
    P --> B["AL-B: 350 đv"]
    P --> C["AL-C: 250 đv"]
    A --> LA["LINE-A"]
    B --> LB["LINE-B"]
    C --> LC["LINE-C"]
    A --> RA["Hoàn cũ đã xác nhận: 100 đv"]
    B --> HB["Giữ chỗ khác đang mở: 80 đv"]
    B --> RB["REQ-07: hoàn một phần 120 đv"]
```

Các đối tượng trong sơ đồ không thể hiện quan hệ với kết quả hoặc lịch hẹn. Hủy một lịch hẹn trùng, gộp hồ sơ trùng đã được duyệt hay điều chỉnh kết quả có lưu vết đều không tự động đổi các phân bổ này. Nếu các quy trình khác phát sinh một yêu cầu hoàn, yêu cầu vẫn phải có đầu vào đã được phê duyệt và tham chiếu rõ ràng theo mô hình riêng này.

## 3. Từ vựng trạng thái: ba tác động không được trộn lẫn

### 3.1. Đề xuất (`PROPOSED`)

Đề xuất là bản mô tả giá trị muốn ghi nhận cho một phân bổ. Trong tình huống này, con số 120 đv đã có phê duyệt đầu vào, nhưng dòng đề xuất chưa chiếm chỗ và chưa tạo giá trị hoàn đã xác nhận.

Đề xuất có thể hiện trên hàng chờ công việc, nhưng không được trừ khỏi số còn lại và cũng không được cộng vào tổng hoàn đã xác nhận. Không thể lấy tổng các đề xuất đang mở để kết luận tổng nghĩa vụ hay tổng giá trị đã hoàn.

### 3.2. Giữ chỗ nội bộ (`RESERVED`)

Giữ chỗ là khóa một phần năng lực ghi nhận trên **sổ quản trị giả lập** để hai yêu cầu không cùng sử dụng một phần giá trị. Nó chỉ làm giảm số chưa cam kết trong mô hình. Nó không chứng minh giá trị đã được hoàn, không biểu diễn phong tỏa tiền thật và không phải cam kết của bên thứ ba.

Tại thời điểm giữ chỗ phải đọc lại phiên bản phân bổ cùng các dòng hoàn và giữ chỗ liên quan. Việc một đề xuất từng hợp lệ ở ảnh chụp cũ không bảo đảm nó còn đủ khoảng trống để giữ chỗ ở ảnh chụp mới.

### 3.3. Đã xác nhận ghi nhận (`CONFIRMED`)

Xác nhận làm tăng giá trị hoàn đã xác nhận và đồng thời bỏ đúng phần giữ chỗ của yêu cầu đó. Đây là **một chuyển trạng thái nhất quán**, không phải hai thao tác độc lập có thể dừng giữa chừng.

Trong bài, xác nhận chỉ đến từ một sự kiện giả lập được bộ tình huống chấp nhận, có mã duy nhất, tham chiếu yêu cầu, phân bổ và số lượng khớp. Không dựa vào thời gian chờ, người bấm nút hay nhãn “đã duyệt” để tự suy ra xác nhận.

```mermaid
stateDiagram-v2
    [*] --> PROPOSED: Có đầu vào đã phê duyệt
    PROPOSED --> RESERVED: Đủ khoảng trống và đúng phiên bản
    PROPOSED --> CLOSED: Rút đề xuất, chưa tác động số dư
    RESERVED --> CONFIRMED: Nhận xác nhận giả lập hợp lệ
    RESERVED --> RELEASED: Có quyết định giải phóng nội bộ hợp lệ
    RESERVED --> RESERVED: Chưa rõ kết quả, giữ nguyên để đối chiếu
    CONFIRMED --> CONFIRMED: Lặp lại cùng sự kiện, không cộng thêm
```

`CLOSED` và `RELEASED` đều không làm tăng hoàn đã xác nhận. `RELEASED` trả lại khoảng trống nội bộ đã giữ cho đúng yêu cầu. Nếu kết quả còn mơ hồ, bài toán chỉ ghi nhận “chờ đối chiếu”, không hướng dẫn gửi lại hoặc thực hiện bất kỳ lệnh hoàn nào ngoài đời.

## 4. Đại lượng và bất biến của mô hình

Mọi số liệu trong bài dùng **đv**, là đơn vị nguyên quy ước của bài tập, không phải tiền tệ. Không có thuế, phí, tỷ giá, làm tròn hay quy tắc phân chia theo hợp đồng. Bài toán nhận sẵn giá trị theo từng phân bổ; không tự chia tỷ lệ trên tổng giao dịch.

Với phân bổ `i`:

- `Aᵢ`: giá trị phân bổ gốc, bất biến trong tình huống.
- `Rᵢ`: tổng giá trị hoàn đã xác nhận gắn với phân bổ đó.
- `Hᵢ`: tổng giữ chỗ nội bộ đang hoạt động, chưa xác nhận, chưa giải phóng.
- `Nᵢ = Aᵢ − Rᵢ`: giá trị còn lại sau các hoàn đã xác nhận.
- `Fᵢ = Aᵢ − Rᵢ − Hᵢ`: khoảng trống chưa cam kết nội bộ.
- `Qᵢ`: giá trị đề xuất của yêu cầu đang xem; không nằm trong `Rᵢ` hoặc `Hᵢ` khi còn `PROPOSED`.

Các bất biến được chọn cho bài học:

```text
Aᵢ >= 0; Rᵢ >= 0; Hᵢ >= 0
Rᵢ + Hᵢ <= Aᵢ
Nᵢ = Aᵢ - Rᵢ
Fᵢ = Nᵢ - Hᵢ

Tổng giá trị giao dịch = Σ Aᵢ
Σ Aᵢ = Σ Rᵢ + Σ Nᵢ
Σ Aᵢ = Σ Rᵢ + Σ Hᵢ + Σ Fᵢ
```

Để giữ chỗ cho đề xuất `q > 0`, cần `q <= Fᵢ` trên phiên bản hiện hành. Để xác nhận theo luồng của bài, phải có giữ chỗ đang hoạt động của chính yêu cầu với đúng giá trị `q`; không dùng giữ chỗ của yêu cầu khác để bù.

Phê duyệt nghiệp vụ là đầu vào cần có, còn `q <= Fᵢ` chỉ là điều kiện nhất quán sổ. Đủ khoảng trống **không đồng nghĩa** được phép hoàn. Ngược lại, có phê duyệt không cho phép ghi vượt phần giá trị đang có trong mô hình.

## 5. Bộ dữ liệu giả lập đã được phê duyệt

### 5.1. Ảnh chụp ban đầu S0

Giao dịch `PAY-07` có tổng giá trị 1.000 đv, được phân bổ đầy đủ cho ba dòng. Bộ tình huống đã chấp nhận các bản ghi sau làm đầu vào:

| Phân bổ | Dòng dịch vụ | `A` gốc | `R` đã xác nhận | `H` đang giữ | `N = A − R` | `F = A − R − H` |
|---|---|---:|---:|---:|---:|---:|
| `AL-A` | `LINE-A` | 400 | 100 | 0 | 300 | 300 |
| `AL-B` | `LINE-B` | 350 | 0 | 80 | 350 | 270 |
| `AL-C` | `LINE-C` | 250 | 0 | 0 | 250 | 250 |
| **Tổng** | | **1.000** | **100** | **80** | **900** | **820** |

Dòng hoàn cũ 100 đv của `AL-A` đã được xác nhận từ trước. Giữ chỗ 80 đv của `AL-B` thuộc một yêu cầu khác `REQ-OLD`; yêu cầu hiện tại không được sửa, sử dụng hoặc giải phóng nó. `AL-C` không liên quan đến yêu cầu hiện tại.

### 5.2. Đầu vào mờ cho yêu cầu hiện tại

| Trường | Giá trị được cung cấp | Cách sử dụng |
|---|---|---|
| Mã yêu cầu | `REQ-07` | Theo dõi duy nhất một yêu cầu |
| Mã dòng hoàn | `REF-07` | Gắn lịch sử thay đổi của dòng |
| Mã phê duyệt mờ | `APR-07` | Bộ tình huống xác nhận đã phê duyệt đúng dòng và số lượng |
| Giao dịch nguồn | `PAY-07` | Kiểm tra liên kết, không thao tác thanh toán |
| Phân bổ đích | `AL-B` | Chỉ dòng này chịu tác động số học |
| Giá trị đã phê duyệt | 120 đv | Không tính lại từ tên dịch vụ hay phần trăm |
| Phiên bản sổ ban đầu | `V10` | Phát hiện ảnh chụp cũ |
| Mã xác nhận giả lập dự kiến | `EVT-07` | Chỉ dùng khi bộ tình huống cung cấp sự kiện xác nhận hợp lệ |

Không có dữ kiện về phương tiện thanh toán, tài khoản, người bệnh, bên bảo hiểm hoặc bên chịu viện phí. Vì vậy bài không tự gán 120 đv cho người bệnh hay bên bảo hiểm. Nếu một đặc tả khác cần các chiều này thì phải nhận đầu vào riêng đã được phê duyệt; không suy ra từ người tạo yêu cầu hoặc tổng tiền giao dịch.

## 6. Sản phẩm mẫu: hoàn một phần 120 đv theo đúng phân bổ

**Bối cảnh và đầu vào:** S0 ở mục 5.1, yêu cầu đã phê duyệt ở mục 5.2 và sự kiện xác nhận mờ do bộ tình huống cung cấp. **Bộ đầu ra nghiệm thu:** dòng hoàn có đủ liên kết, chuỗi ảnh chụp S0–S3, bảng đối chiếu cuối ca, dấu vết phiên bản và các tiêu chí AC-01–AC-10 ở mục 9. Đây là đặc tả sổ giả lập đầu-cuối, không phải hướng dẫn hoàn hay thanh toán thực tế.

### Bước 1. Lập dòng đề xuất, không chạm vào các tổng đã ghi nhận

Tạo biểu diễn nghiệp vụ của `REF-07` ở trạng thái `PROPOSED`, tham chiếu `REQ-07`, `APR-07`, `PAY-07`, `AL-B`, 120 đv. Đề xuất không sửa `A`, `R`, `H`, `N`, `F` ở S0.

Đối chiếu liên kết phải cho cùng kết quả: `AL-B` thuộc `PAY-07` và hướng đến `LINE-B`. Không tìm dòng theo thứ tự hiển thị hoặc nhãn dịch vụ vì hai dòng có thể trùng nhãn nhưng vẫn là hai chỉ định khác nhau.

### Bước 2. Giữ chỗ đúng 120 đv trên phiên bản hiện hành

Trên `V10`, `F_B = 350 − 0 − 80 = 270`. Yêu cầu 120 đv không vượt khoảng trống 270 đv. Khi giữ chỗ thành công:

```text
A_B vẫn bằng 350
R_B vẫn bằng 0
H_B: 80 -> 200  (80 của REQ-OLD + 120 của REQ-07)
N_B vẫn bằng 350
F_B: 270 -> 150
```

Sổ chuyển sang `V11`. Giá trị hoàn đã xác nhận ở cấp giao dịch vẫn là 100 đv. Không hiển thị “đã hoàn 220 đv” ở thời điểm này, vì 120 đv của yêu cầu hiện tại chưa xác nhận.

### Bước 3. Nhận xác nhận giả lập và chuyển trạng thái nhất quán

Bộ tình huống cung cấp `EVT-07` khớp `REQ-07`, `REF-07`, `AL-B`, 120 đv và được chấp nhận là xác nhận trong mô phỏng. Sổ hiện hành phải có giữ chỗ 120 đv của chính `REQ-07`.

Trong một chuyển trạng thái từ `V11` sang `V12`:

```text
REF-07: RESERVED -> CONFIRMED
R_B: 0 -> 120
Giữ chỗ của REQ-07: 120 -> 0, đã tiêu thụ bởi xác nhận
H_B tổng: 200 -> 80
N_B: 350 -> 230
F_B vẫn bằng 150
```

`F_B` không đổi ở bước xác nhận vì 120 đv đã được giữ từ trước. Chuyển từ giữ chỗ sang xác nhận không được trừ thêm 120 đv một lần nữa khỏi khoảng trống.

### Bước 4. Đối chiếu S3 và chứng minh phần không liên quan còn nguyên

| Phân bổ | `A` gốc | `R` đã xác nhận | `H` đang giữ | `N` còn lại | `F` chưa cam kết |
|---|---:|---:|---:|---:|---:|
| `AL-A` | 400 | 100 | 0 | 300 | 300 |
| `AL-B` | 350 | 120 | 80 | 230 | 150 |
| `AL-C` | 250 | 0 | 0 | 250 | 250 |
| **Tổng** | **1.000** | **220** | **80** | **780** | **700** |

Các kiểm chứng cần thực hiện cùng nhau:

- `1.000 = 220 + 780`: tổng gốc bằng hoàn đã xác nhận cộng phần còn lại.
- `1.000 = 220 + 80 + 700`: giữ chỗ được tách khỏi phần chưa cam kết.
- Chỉ `R_B` tăng thêm 120 đv. Không phân bổ lại 120 đv theo tỷ lệ 400:350:250.
- `A_A = 400`, `A_B = 350`, `A_C = 250` không bị ghi đè thành giá trị ròng.
- Mọi giá trị của `AL-A`, `AL-C` bằng S0. Giữ chỗ `REQ-OLD` vẫn là 80 đv.
- `LINE-B` không tự đổi sang “hủy toàn bộ”. Trạng thái thực hiện dịch vụ không phải kết quả của phép trừ 120 khỏi 350.

### 6.1. Bảng nhìn nhanh theo trạng thái của cùng yêu cầu

| Ảnh chụp | Trạng thái `REF-07` | Đề xuất đang chờ của yêu cầu | Giữ chỗ của yêu cầu | Hoàn xác nhận của yêu cầu | `R` toàn giao dịch | `H` toàn giao dịch |
|---|---|---:|---:|---:|---:|---:|
| S0 | Chưa có dòng | 0 | 0 | 0 | 100 | 80 |
| S1 | `PROPOSED` | 120 | 0 | 0 | 100 | 80 |
| S2 | `RESERVED` | 0 | 120 | 0 | 100 | 200 |
| S3 | `CONFIRMED` | 0 | 0 | 120 | 220 | 80 |

Giá trị được yêu cầu 120 vẫn tồn tại trong hồ sơ lịch sử ở mọi trạng thái. Cột “đề xuất đang chờ” chỉ phục vụ phân loại hàng chờ, không phải một số dư để cộng với số đã xác nhận rồi trừ khỏi giao dịch.

### 6.2. Các lựa chọn thiết kế và lý do

| Điểm phân tích | Thiết kế được chọn | Vì sao cần trong sản phẩm mẫu |
|---|---|---|
| Địa chỉ của phần hoàn | Khóa liên kết bằng bộ mã giao dịch, phân bổ, yêu cầu và dòng hoàn; kiểm tra sự kiện mờ khớp đủ các mã cùng 120 đv | Nhãn dịch vụ hoặc tổng giao dịch không phân biệt được hai dòng trùng tên; liên kết sai vẫn có thể cho tổng đúng |
| Bảo toàn nguồn | Giữ nguyên ba giá trị phân bổ gốc, ghi hoàn và giữ chỗ thành các lớp riêng | Có thể tái dựng S0 và chứng minh 120 đv chỉ tác động AL-B, không phân chia lại cho AL-A hay AL-C |
| Một bước xác nhận nhất quán | S2 → S3 tăng R_B và tiêu thụ giữ chỗ của REQ-07 cùng nhau, chuyển V11 → V12 | Tránh ảnh chụp trung gian vừa giữ vừa xác nhận cùng 120 đv; vì vậy F_B vẫn là 150 |
| Phạm vi yêu cầu | Tách giữ chỗ 80 đv của REQ-OLD khỏi 120 đv của REQ-07 | Giải phóng hoặc xác nhận REQ-07 không được làm mất giữ chỗ của yêu cầu khác |
| Ngoại lệ có bằng chứng | Bản lặp trả kết quả cũ; sai mã, sai giá trị, sai phiên bản hoặc xác nhận trễ đi vào đối chiếu, không đổi số dư | Không dùng khoảng trống còn lại để hợp thức hóa một sự kiện thiếu căn cứ; các ca lỗi có đầu ra quan sát được |

Sản phẩm chỉ được coi là đạt khi bảng cuối ca và lịch sử chi tiết cùng khớp. Ví dụ, tổng R = 220 chưa đủ: phải chứng minh chính R_B tăng 120, REQ-OLD vẫn giữ 80 và AL-A/AL-C không đổi. Mục 7 mô tả từng nhánh biên; mục 9 biến chúng thành điều kiện nghiệm thu tách biệt.

## 7. Ngoại lệ và quyết định nghiệp vụ cần đặc tả

### 7.1. Hai yêu cầu cùng dùng ảnh chụp cũ

Giả sử sau S2 có một đề xuất khác 200 đv cho `AL-B`, dựa trên S0 với `F_B = 270`. Trên sổ hiện hành S2, `F_B = 150`, nên không được giữ chỗ 200 đv. Kết quả mong đợi là báo xung đột phiên bản hoặc thiếu khoảng trống nội bộ và không đổi số liệu.

Không chuyển 50 đv sang `AL-C` để đủ tổng; không lấy phần của `AL-A` vì giao dịch vẫn còn tổng giá trị. Giới hạn phải được kiểm tra tại đúng phân bổ, không chỉ tại tổng giao dịch.

### 7.2. Nhận lại cùng một xác nhận

Nếu `EVT-07` được nhập lại với cùng liên kết và số lượng sau S3, sổ trả về kết quả đã có. Không tạo thêm dòng hoàn và không tăng `R_B` lên 240. Cùng mã sự kiện nhưng khác số lượng hoặc khác phân bổ là xung đột dữ liệu cần được đối chiếu, không phải một xác nhận mới hợp lệ.

### 7.3. Sự kiện đến nhưng không có giữ chỗ tương ứng

Ví dụ sự kiện ghi 130 đv, nhưng giữ chỗ của `REQ-07` chỉ có 120 đv. Không tự dùng 10 đv còn trống để hợp thức hóa; phạm vi phê duyệt và tham chiếu không khớp. Theo mô hình này, sự kiện bị chặn khỏi số dư và chuyển vào hàng chờ đối chiếu, có lưu dấu vết.

Tương tự, xác nhận 120 đv gắn `AL-C` không được chấp nhận chỉ vì `AL-C` có đủ 250 đv. Đúng tổng chưa đủ; phải đúng nguồn và đúng dòng.

### 7.4. Kết quả chưa rõ hoặc giải phóng giữ chỗ

Nếu sau S2 chưa có xác nhận hợp lệ, giữ nguyên `R_B = 0`, `H_B = 200`. Hiển thị “chưa có xác nhận” cho `REQ-07`, không hiển thị “đã hoàn”, “thất bại chắc chắn” hoặc tự xóa giữ chỗ do quá thời gian.

Nếu bộ tình huống cung cấp quyết định giải phóng nội bộ hợp lệ cho `REQ-07`, chỉ bỏ 120 đv của yêu cầu này: `H_B` về 80, `F_B` về 270, `R_B` vẫn là 0. Không giải phóng giữ chỗ 80 đv của `REQ-OLD`.

Nếu xác nhận đến sau khi giữ chỗ đã được giải phóng, nó không đi qua luồng xác nhận bình thường. Giữ nguyên số dư và chuyển đối chiếu vì có thể đã có yêu cầu khác dùng khoảng trống vừa được trả lại. Bài không tự đặt cách xử lý tiếp và không thực hiện thao tác hoàn thật.

### 7.5. Yêu cầu sửa dòng đã xác nhận

Không sửa trực tiếp 120 thành một con số khác trong dòng `CONFIRMED`, không xóa `EVT-07` và không hạ trạng thái thành đề xuất để làm lại. Nếu có sai lệch, cần một quy trình điều chỉnh riêng có liên kết đến bản ghi trước, đầu vào và phê duyệt riêng. Bài này chỉ yêu cầu phát hiện, khóa việc sửa âm thầm và lưu dấu vết để đối chiếu, không hướng dẫn nghiệp vụ điều chỉnh thật.

## 8. Dữ liệu tối thiểu, quyền truy cập và bằng chứng

### 8.1. Những trường cần có trong đặc tả sổ

| Nhóm | Trường tối thiểu | Mục đích |
|---|---|---|
| Định danh | Mã giao dịch, phân bổ, dòng dịch vụ, yêu cầu, dòng hoàn | Không nhầm các quan hệ một-nhiều |
| Đầu vào | Giá trị phê duyệt, đơn vị quy ước, tham chiếu phê duyệt mờ | Khóa phạm vi giá trị được xem xét |
| Trạng thái | Trạng thái dòng hoàn, giá trị giữ chỗ còn hoạt động | Phân biệt đang chờ và đã xác nhận |
| Kiểm soát đồng thời | Phiên bản nguồn, phiên bản sau chuyển trạng thái | Không dùng lại ảnh chụp cũ |
| Dấu vết | Mã sự kiện duy nhất, loại thay đổi, vai trò thực hiện, mốc thứ tự | Đối chiếu lịch sử, nhận biết bản lặp |
| Kiểm tra | Kết quả chấp nhận/từ chối, lý do mờ, liên kết sai lệch | Giải thích vì sao số dư không đổi |

Không cần họ tên, ngày sinh, mã hồ sơ thật, kết quả chuyên môn, số thẻ hoặc tài khoản để giải bài. Ví dụ chỉ lưu vai trò và các mã mờ trong một bộ dữ liệu giả lập. Không đọc rộng hồ sơ chỉ để tìm lý do cho một con số vốn đã được phê duyệt đầu vào.

### 8.2. Ma trận quyền cho ứng dụng mô phỏng

| Vai trò giả lập | Được xem/làm | Không được làm |
|---|---|---|
| Người lập đề xuất | Xem phân bổ được giao; tạo đề xuất theo đầu vào đã duyệt | Tự sửa số phê duyệt, đổi phân bổ hoặc gắn xác nhận |
| Bộ kiểm tra sổ | Kiểm tra phiên bản, giữ chỗ, áp dụng sự kiện giả lập hợp lệ | Quyết định quyền được hoàn hoặc suy luận kết quả thực hiện dịch vụ |
| Người đối chiếu | Xem lịch sử liên quan và các sai lệch trong phạm vi được giao | Xóa lịch sử hay đổi trực tiếp dòng đã xác nhận |
| Người xem tổng hợp | Xem số đã xác nhận, số giữ chỗ và số chưa cam kết được tách riêng | Xem dữ liệu ngoài phạm vi hoặc dùng tổng đề xuất như số đã hoàn |

Đây là phân quyền mẫu cho bài tập, không phải chính sách áp dụng sẵn cho một cơ sở. Vai trò vận hành không tự tạo quyền truy cập dữ liệu chuyên môn hoặc quyền quyết định phần viện phí của các bên. Trách nhiệm chi trả là chiều dữ liệu độc lập, không có trong đầu vào bài này.

### 8.3. Bằng chứng cho một chuyển trạng thái

Một bản ghi lịch sử đủ để tự đối chiếu cần cho biết: yêu cầu nào, phân bổ nào, số lượng bao nhiêu, trạng thái trước/sau, phiên bản trước/sau, sự kiện nào được áp dụng và vai trò nào ghi nhận trong mô phỏng. Với S2 → S3, phải thấy `R_B` tăng 120 và giữ chỗ của `REQ-07` giảm 120 trong cùng chuyển trạng thái.

Ngoài bảng tổng, nên có ảnh so sánh các phân bổ ngoài phạm vi: `AL-A` và `AL-C` không đổi; giữ chỗ `REQ-OLD` không đổi. Một phép kiểm tra tổng đúng không đủ phát hiện lỗi đổi nhầm 120 đv giữa hai phân bổ.

## 9. Tiêu chí chấp nhận có thể kiểm thử

| Mã | Cho trước / Khi | Kết quả mong đợi |
|---|---|---|
| AC-01 | S0; lập đề xuất `REQ-07` 120 đv | Tổng `R=100`, `H=80`, `F=820`; đề xuất không tác động số dư |
| AC-02 | S1; giữ chỗ 120 đv với đúng phiên bản | `AL-B`: `R=0`, `H=200`, `F=150`; có đúng một giữ chỗ 120 của `REQ-07` |
| AC-03 | S2; nhận `EVT-07` hợp lệ | `AL-B`: `R=120`, `H=80`, `N=230`, `F=150`; tổng `R=220` |
| AC-04 | S3; nhận lại cùng `EVT-07` | Trả lại kết quả cũ, mọi số dư và số dòng hoàn không đổi |
| AC-05 | S2; giữ chỗ mới 200 đv vào `AL-B` từ ảnh chụp S0 | Bị chặn; không lấy giá trị từ `AL-A` hoặc `AL-C` |
| AC-06 | S2; có quyết định giải phóng hợp lệ cho `REQ-07` | `AL-B`: `R=0`, `H=80`, `F=270`; giữ nguyên `REQ-OLD` |
| AC-07 | S2; sự kiện cho 130 đv hoặc cho sai phân bổ | Không thay số dư; tạo dấu vết sai lệch để đối chiếu |
| AC-08 | S2; chưa có xác nhận hợp lệ | Vẫn giữ chỗ, không tự coi là xác nhận hoặc tự giải phóng |
| AC-09 | Hoàn thành AC-03 | Tất cả phân bổ gốc và mọi số liệu của `AL-A`, `AL-C` bằng S0 |
| AC-10 | Đổi nhãn dòng dịch vụ hoặc có nhãn trùng | Liên kết vẫn theo mã phân bổ/mã dòng; không chuyển hoàn sang dòng khác |

Các nhánh AC-03 và AC-06 là hai diễn tiến độc lập từ S2, không cộng dồn. Tương tự, AC-05 không tạo thêm giữ chỗ thành công trong ca chính.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Giảm thẳng A_B từ 350 còn 230 | Trộn giá trị nguồn với giá trị ròng; mất khả năng tái dựng phân bổ gốc | Giữ A_B = 350; ghi riêng R_B = 120 và suy ra N_B = 230 |
| Chia 120 đv theo tỷ lệ 400:350:250 | Chỉ nhìn tổng giao dịch, bỏ qua phân bổ đã được phê duyệt; AL-A và AL-C bị đổi ngoài phạm vi | Chỉ gắn REF-07 với AL-B, so sánh AL-A/AL-C trước và sau |
| Báo đã xác nhận 220 đv ngay ở S1 hoặc S2 | Đồng nhất đề xuất hay giữ chỗ với xác nhận; báo cáo sai trạng thái | S1/S2 vẫn báo R toàn giao dịch = 100; hiển thị riêng hàng chờ và giữ chỗ của REQ-07 |
| Trừ thêm 120 khỏi F_B khi xác nhận | Không tiêu thụ giữ chỗ đồng thời với tăng R; cùng giá trị bị tính hai lần | S2 → S3: R_B tăng 120, H_B giảm 120 trong cùng bước; tính lại F_B = 350 − 120 − 80 = 150 |
| Xóa cả 200 đv giữ chỗ trên AL-B | Theo dõi giữ chỗ chỉ theo phân bổ mà không theo yêu cầu; mất 80 đv của REQ-OLD | Chỉ tiêu thụ hoặc giải phóng 120 đv của REQ-07; REQ-OLD vẫn giữ 80 |
| Chỉ đối chiếu tổng 1.000 đv | Các sai lệch giữa dòng có thể bù nhau; tổng đúng nhưng hoàn nhầm nguồn | Kiểm tra hai phương trình tổng, từng phân bổ và ảnh so sánh các dòng ngoài phạm vi |
| Dùng nhãn hủy dịch vụ làm xác nhận hoàn | Trộn vòng đời chỉ định với vòng đời dòng hoàn; có thể cộng R khi chưa có sự kiện phù hợp | Chỉ nhận xác nhận giả lập khớp REQ-07, REF-07, AL-B, 120 đv; trạng thái LINE-B không tự đổi theo phép trừ |
| Tự gán người nhận hoặc bên chịu phí từ người tạo yêu cầu | Đầu vào thiếu chiều trách nhiệm chi trả nhưng người phân tích tự lấp chỗ trống; kết quả bị gán sai chủ thể | Không gán 120 đv cho người bệnh hay bảo hiểm; đánh dấu thiếu đầu vào nếu một đặc tả khác cần chiều này |

## Bài thực hành

Các bài sau đều là biến thể riêng, không nối tiếp nhau trừ khi nêu rõ. Chỉ tính sổ quản trị giả lập; không quyết định quyền hoàn hay thao tác giao dịch thật.

### Bài A. Chờ xác nhận

Dùng S0 và yêu cầu đã phê duyệt 120 đv như ca chính. Dòng đã đi đến S2 nhưng chưa có sự kiện xác nhận hợp lệ.

1. Tính tổng `R`, `H`, `N`, `F` toàn giao dịch.
2. Chỉ rõ màn hình nào được hiển thị 120 đv và dưới nhãn nào.
3. Giải thích vì sao không thể báo tổng đã xác nhận là 220 đv.

### Bài B. Xác nhận một phần nhỏ hơn trong ca độc lập

Quay về S0. Một yêu cầu khác đã được phê duyệt 70 đv cho `AL-B`; đó là toàn bộ giá trị của yêu cầu mới này, không phải phần còn lại của `REQ-07`. Giữ chỗ rồi xác nhận đủ 70 đv; giữ chỗ cũ `REQ-OLD = 80` không đổi.

Tính các đại lượng của `AL-B` và tổng giao dịch sau xác nhận. Kiểm tra hai phương trình bảo toàn, rồi nêu những dòng bắt buộc không được thay đổi.

### Bài C. Bản lặp và sai liên kết

Dùng S3 của ca chính:

- Nhận lại `EVT-07`, cùng yêu cầu, cùng phân bổ và cùng 120 đv.
- Sau đó nhận một bản ghi cũng mang `EVT-07` nhưng ghi `AL-C`.

Phân loại từng bản ghi. Có bản ghi nào được tăng tổng hoàn đã xác nhận không? Vì sao chỉ kiểm tra “120 nhỏ hơn 250” sẽ sai?

### Bài D. Trả lại khoảng trống nội bộ

Từ S2 của ca chính, nhận quyết định giải phóng hợp lệ cho riêng `REQ-07`. Không có xác nhận.

Tính `R_B`, `H_B`, `N_B`, `F_B`, tổng các đại lượng toàn giao dịch và giá trị giữ chỗ của `REQ-OLD`. Nêu việc cần làm nếu sau đó một xác nhận trễ 120 đv đến.

### Bài E. Thiết kế bộ kiểm thử bảo toàn phạm vi

Bộ dữ liệu riêng có giao dịch GI-05 gồm X: A=500, R=50, H=100 của yêu cầu KHAC; Y: A=300, R=0, H=0; Z: A=200, R=0, H=0. Yêu cầu MOI có đầu vào mờ PD-05 đã phê duyệt 180 đv cho X, dòng hoàn RF-05 và sự kiện xác nhận mờ EX-05. Ảnh chụp đầu mang phiên bản K1; bộ tình huống quy ước giữ chỗ thành công sang K2, xác nhận thành công sang K3. Không có chiều bên chi trả.

Thiết kế ít nhất năm hàng Cho trước–Khi–Thì gồm: lập đề xuất; giữ chỗ; xác nhận; nhận lại EX-05; sự kiện EX-SAI ghi Y thay X. Mỗi hàng nêu trạng thái, số dư cần quan sát, phiên bản, bằng chứng liên kết và những gì không được đổi. Nhánh EX-SAI bắt đầu riêng từ K2, còn bản lặp bắt đầu từ K3; không cộng các nhánh. Cuối cùng tính bảng tổng sau xác nhận hợp lệ và nêu giới hạn truy cập cho người chỉ được xem tổng hợp.

<details>
<summary>Đáp án gợi ý bài thực hành A–E</summary>

**A:** Toàn giao dịch có `R=100`, `H=200`, `N=900`, `F=700`. Trên màn hình theo dõi `REQ-07`, hiển thị “Giữ chỗ nội bộ 120 đv, chưa có xác nhận”; màn hình tổng hợp hiển thị riêng `R=100` và `H=200`, trong đó có 120 đv của yêu cầu này. Giá trị 120 đv không nằm trong hoàn đã xác nhận. Đề xuất ban đầu còn trong lịch sử nhưng không cộng thành một khoản cam kết thứ hai. Không có sự kiện xác nhận nên tổng xác nhận vẫn là 100.

**B:** `AL-B`: `A=350`, `R=70`, `H=80`, `N=280`, `F=200`. Toàn giao dịch: `A=1.000`, `R=170`, `H=80`, `N=830`, `F=750`. Có `1.000 = 170 + 830 = 170 + 80 + 750`. `AL-A`, `AL-C`, toàn bộ các giá trị phân bổ gốc và giữ chỗ của `REQ-OLD` không đổi. Bài B không cộng thêm 120 đv của ca chính.

**C:** Bản đầu là bản lặp, trả lại kết quả cũ. Bản thứ hai xung đột cùng mã sự kiện nhưng khác liên kết, phải được đối chiếu. Cả hai không tăng `R`; tổng vẫn 220. Đủ khoảng trống trên `AL-C` không hợp thức hóa việc dùng sai phân bổ và sai sự kiện.

**D:** `AL-B`: `R=0`, `H=80`, `N=350`, `F=270`. Toàn giao dịch: `R=100`, `H=80`, `N=900`, `F=820`. `REQ-OLD` vẫn giữ 80 đv. Xác nhận trễ không còn giữ chỗ tương ứng nên bị chặn khỏi luồng bình thường và chuyển đối chiếu, không tự động ghi nhận hay tự tạo lại giữ chỗ.

**E:** Ban đầu X có N=450, F=350; tổng A=1.000, R=50, H=100, N=950, F=850. Bộ kiểm thử có thể viết như sau:

| Cho trước – Khi | Kết quả phải quan sát |
|---|---|
| K1 – lập đề xuất MOI 180 cho X | RF-05 là PROPOSED; R/H/F của X vẫn 50/100/350. Chưa chuyển phiên bản số dư K1; dấu vết đề xuất riêng liên kết PD-05, MOI, RF-05, X |
| K1 có đề xuất – giữ chỗ đúng phạm vi | RF-05 là RESERVED; X có R=50, H=280, N=450, F=170; K2. Giữ chỗ KHAC vẫn 100, giữ chỗ MOI là 180 |
| K2 – EX-05 khớp MOI, RF-05, X, 180 | RF-05 là CONFIRMED; X có R=230, H=100, N=270, F=170; K3. Một dấu vết thể hiện cùng lúc tăng R 180 và tiêu thụ giữ chỗ MOI 180 |
| K3 – nhập lại chính EX-05, cùng nội dung | Trả kết quả đã có ở K3; không tạo thêm dòng hoàn hay tăng R. Có thể ghi dấu vết tiếp nhận bản lặp nhưng không phát sinh phiên bản số dư mới |
| K2 – EX-SAI ghi Y thay X cho cùng MOI/RF-05, 180 | Chuyển đối chiếu sai liên kết; RF-05 vẫn RESERVED, X vẫn R=50/H=280/F=170, Y vẫn R=0/H=0/F=300, phiên bản số dư K2. Không lấy khoảng trống của Y để chấp nhận |

Sau xác nhận hợp lệ, tổng R=230, H=100, N=770, F=670; có 1.000 = 230 + 770 = 230 + 100 + 670. Trong cả năm hàng, Y vẫn A=300/R=0/H=0/N=300/F=300; Z vẫn A=200/R=0/H=0/N=200/F=200; mọi A gốc và giữ chỗ KHAC=100 không đổi. Không hàng nào được gán thêm bên chi trả; dấu vết ghi đúng giao dịch GI-05, yêu cầu MOI, dòng RF-05 và phân bổ được nhận hoặc bị chặn. Người xem tổng hợp chỉ xem các tổng tách lớp trong phạm vi được giao, không sửa dòng hoàn, mở rộng dữ liệu hay tự gán bên chi trả. Cách kiểm thử này bắt được lỗi chuyển nhầm nguồn dù tổng vẫn đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một giao dịch có ba dòng dịch vụ không thể chỉ lưu một con số hoàn ở cấp giao dịch?
2. N và F khác nhau ở điểm nào khi còn một giữ chỗ nội bộ đang mở?
3. Đã có phê duyệt và q nhỏ hơn F có đủ để kết luận dòng hoàn đã CONFIRMED không? Vì sao?
4. Tại sao F_B không đổi khi REQ-07 chuyển từ RESERVED sang CONFIRMED?
5. Cùng một mã sự kiện xuất hiện lần nữa: khi nào trả kết quả cũ, khi nào phải đối chiếu?
6. Nếu lịch hẹn bị hủy hoặc kết quả chuyên môn được điều chỉnh phiên bản, những thay đổi đó có tự quyết định phần hoàn và bên chịu viện phí không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Một tổng không chỉ ra phân bổ nguồn nên có thể đúng tổng nhưng tác động nhầm dòng. Cần dòng hoàn liên kết tới đúng phân bổ, yêu cầu và dấu vết để đối chiếu từng dòng cùng các phần ngoài phạm vi.
2. N chỉ trừ phần đã xác nhận: N = A − R. F trừ thêm giữ chỗ đang mở: F = N − H, nên N − F = H; bỏ qua H làm nhiều yêu cầu cùng sử dụng một khoảng trống.
3. Không. Phê duyệt là đầu vào, q ≤ F chỉ cho phép kiểm tra nhất quán để giữ chỗ trên phiên bản hiện hành; CONFIRMED còn cần sự kiện giả lập hợp lệ khớp yêu cầu, dòng hoàn, phân bổ, giá trị và giữ chỗ của chính yêu cầu.
4. R_B tăng 120 nhưng H_B giảm đúng 120 trong cùng chuyển trạng thái. Vì tổng R_B + H_B không đổi nên F_B = A_B − R_B − H_B vẫn là 150, không được trừ lần hai.
5. Cùng mã và cùng nội dung liên kết, giá trị đã áp dụng thì trả kết quả cũ, không tăng số dư. Cùng mã nhưng khác liên kết hoặc giá trị là xung đột cần đối chiếu; mã giống nhau không đủ chứng minh nội dung tương đương.
6. Không. Lịch hẹn, kết quả, dòng chỉ định, dòng hoàn và trách nhiệm chi trả là các chiều khác nhau; ca này chỉ có phần hoàn được phê duyệt cho AL-B và không có đầu vào bên chi trả. Tự suy từ thay đổi ở quy trình khác sẽ tạo thông tin không có căn cứ.

</details>

## Checklist trước khi xuất bản

- [ ] Đã tách giao dịch, phân bổ, dòng chỉ định và dòng hoàn, không dùng lịch hẹn hay kết quả làm mã thay thế.
- [ ] Giá trị cần hoàn là đầu vào đã phê duyệt, không phải phép suy luận về quyền được hoàn.
- [ ] Giá trị gốc bất biến; đề xuất, giữ chỗ nội bộ và xác nhận có tác động riêng.
- [ ] Kiểm tra giới hạn ở từng phân bổ và tại phiên bản hiện hành.
- [ ] Xác nhận tiêu thụ đúng giữ chỗ của chính yêu cầu, không tác động yêu cầu khác.
- [ ] Có xử lý bản lặp, sai liên kết, chưa rõ kết quả và xác nhận đến trễ.
- [ ] Kiểm tra cả phương trình tổng và sự bất biến của các phân bổ ngoài phạm vi.
- [ ] Không tự đổi trạng thái thực hiện dịch vụ, phiên bản kết quả hoặc trách nhiệm chi trả.
- [ ] Dấu vết đủ tái dựng chuyển trạng thái nhưng không chứa dữ liệu người bệnh hay thanh toán thật.
- [ ] Người xem tổng hợp không thể sửa dòng hoàn hoặc truy cập dữ liệu ngoài phạm vi; quyền truy cập không được suy ra từ vai trò tạo yêu cầu.
- [ ] Ca xác nhận và ca giải phóng chạy từ ảnh chụp độc lập; kiểm thử chứng minh nhập lại cùng sự kiện không làm tăng R hoặc số dòng hoàn.

## Ghi nhớ

Điểm cốt lõi là **hoàn một phần phải có địa chỉ phân bổ rõ ràng**. Một giao dịch nhiều dịch vụ chỉ được đối chiếu đúng khi mỗi yêu cầu giữ đúng phạm vi của mình và ba lớp đề xuất, giữ chỗ nội bộ, xác nhận không bị cộng trộn.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách biểu diễn liên kết và dấu vết trong dữ liệu y tế; không xác lập quyền hoàn, quy trình hoàn thực tế hay phần viện phí từng bên. A/R/H/N/F, các trạng thái và quy tắc phiên bản ở bài này là quy ước của sổ giả lập, không phải tên trường hoặc luồng bắt buộc của FHIR.

1. [HL7 FHIR R5 — PaymentReconciliation](https://hl7.org/fhir/R5/paymentreconciliation.html): Tra cứu Scope and Usage, Boundaries and Relationships và cấu trúc allocation để tham khảo việc gắn một khoản tổng với các mục đích phân bổ riêng. Không suy tài nguyên đối soát này thành xác nhận hoàn cho REQ-07.
2. [HL7 FHIR R5 — AuditEvent](https://hl7.org/fhir/R5/auditevent.html): Tra cứu Background and Context cùng agent, entity và outcome để thiết kế dấu vết tác nhân, đối tượng, kết quả và truy cập khi đối chiếu dòng hoàn. Nhật ký tiếp nhận bản lặp không phải một lần tăng giá trị đã xác nhận.
3. [HL7 FHIR R5 — Provenance](https://hl7.org/fhir/R5/provenance.html): Tra cứu Scope and Usage, Boundaries and Relationships và target để phân biệt nguồn gốc/phiên bản của bản ghi với sự kiện truy cập. Dùng tham chiếu không nhập nhằng tới phiên bản khi cần tái dựng quá trình tạo hoặc sửa thông tin.
