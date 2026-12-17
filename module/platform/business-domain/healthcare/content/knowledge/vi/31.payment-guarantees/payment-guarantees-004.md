# Bảo lãnh một phần và khoản người bệnh phải thanh toán trực tiếp

> **Trọng tâm:** Phân tích cách một hệ thống vận hành cơ sở y tế biểu diễn phần bảo lãnh, phần trực tiếp đã được xác nhận và phần chưa xác định bên chịu trong cùng một phạm vi dịch vụ. Không biến phần chưa được bảo lãnh thành khoản người bệnh phải trả chỉ bằng phép trừ.

## Mục tiêu học tập

- Phân biệt yêu cầu bảo lãnh, phản hồi bảo lãnh và bản phân bổ phần từng bên trong một lượt khám giả lập.
- Đọc một bản phân bổ theo từng dòng dịch vụ, chỉ ra đủ ba phần: bảo lãnh, trực tiếp đã xác nhận và chưa xác định.
- Kiểm tra tổng trong **cùng một phiên bản và cùng phạm vi**, không cộng dồn các phiên bản thay thế nhau.
- Mô tả luồng nhận bản điều chỉnh, hủy dịch vụ có sự kiện đã thu giả lập, xử lý thông điệp trùng và liên kết dữ liệu sau gộp hồ sơ.
- Viết tiêu chí nghiệm thu để số liệu, nhãn hiển thị, quyền truy cập và lịch sử đều phản ánh đúng nguồn đã phê duyệt.

## 1. Bối cảnh và phạm vi

Toàn bộ mã, số tiền, vai trò và sự kiện dưới đây là **dữ liệu giả lập**. Các con số là đầu vào đã được một nguồn có thẩm quyền giả lập phê duyệt, được xem như hộp đen. Bài học không diễn giải điều khoản bảo hiểm thật, không xác định quyền lợi thật, không hướng dẫn thu tiền, thanh toán, hoàn tiền, chẩn đoán, điều trị hay tư vấn tài chính, pháp lý. Trạng thái bảo lãnh không được dùng trong bài này để quyết định khả năng tiếp cận dịch vụ chăm sóc.

Kiến thức BA nền tảng đã thuộc BUSINESS_ANALYSIS. Bài này chỉ đi sâu vào nghiệp vụ phân bổ bảo lãnh một phần trong BUSINESS_DOMAIN_HEALTHCARE, không trình bày lại kỹ thuật lấy yêu cầu chung.

## 2. Bảo lãnh một phần không chỉ có hai con số

Trong mô hình học tập, **bảo lãnh một phần** nghĩa là nguồn giả lập mới xác nhận một phần giá trị thuộc phạm vi đang xét là phần bảo lãnh. Từ thông tin này chưa thể kết luận ai chịu phần còn lại.

Với một dòng dịch vụ, dùng bốn đại lượng, cùng đơn vị tiền mô phỏng gọi là **ĐV**:

| Ký hiệu | Ý nghĩa trong mô hình | Điều không được suy diễn |
|---|---|---|
| `E` | Giá trị ròng của dòng dịch vụ theo bản dữ liệu đã phê duyệt | Không tự lấy bảng giá hiện tại thay cho giá trị đã chốt trong nguồn |
| `G` | Phần bảo lãnh đã được nguồn có thẩm quyền giả lập xác nhận | Không có nghĩa bên bảo lãnh đã chuyển tiền |
| `D` | Phần trực tiếp của người bệnh đã được nguồn đó xác nhận riêng | Không phải lệnh thu, bằng chứng đã thu hay kết luận công nợ |
| `U` | Phần chưa xác định bên chịu trong phạm vi đang xét | Không phải nợ người bệnh, không mặc định chuyển sang `D` |

Quy ước phân bổ của **bộ dữ liệu mô phỏng này**:

```text
E = G + D + U
E, G, D, U đều không âm và dùng cùng đơn vị ĐV.
```

Đây là đẳng thức kiểm tra cấu trúc dữ liệu học tập, không phải công thức xác định nghĩa vụ thanh toán trong thực tế. Nguồn bên ngoài cung cấp cả `G`, `D`, `U`; hệ thống chỉ kiểm tra chúng có khớp với `E` hay không. Nếu nguồn gửi thiếu hoặc mâu thuẫn, hệ thống ghi nhận đầu vào chưa hợp lệ, không tự phân loại phần chênh lệch thành `D`.

Ví dụ: `E = 2.000.000`, `G = 1.000.000`, `D = 400.000`, `U = 600.000` ĐV. Câu “chưa được bảo lãnh 1.000.000 ĐV” có thể đúng về phép trừ nhưng gây hiểu nhầm về bên chịu. Cách hiển thị cần tách rõ:

- Phần bảo lãnh đã xác nhận: 1.000.000 ĐV.
- Phần trực tiếp đã xác nhận: 400.000 ĐV.
- Phần chưa xác định bên chịu: 600.000 ĐV.
- Đơn vị: ĐV mô phỏng; phạm vi và phiên bản đang hiển thị được ghi kèm.

Ngay cả khi `U = 0`, trạng thái “phân bổ đầy đủ” cũng chỉ nói về tính đầy đủ của phân loại, không đồng nghĩa đã có thu, chi, công nợ hay kết quả đối soát tiền thực nhận.

## 3. Xác định đúng đối tượng và phạm vi

### 3.1. Các đối tượng không được dùng thay nhau

| Đối tượng | Ví dụ giả lập | Vai trò đối với bảo lãnh một phần |
|---|---|---|
| Hồ sơ người bệnh | `MOCK-PAT-01` | Tham chiếu danh tính giả lập; không phải khóa duy nhất của bản phân bổ |
| Lịch hẹn | `MOCK-APT-01` | Ngữ cảnh đặt lịch; lịch hẹn trùng không tự sinh thêm giá trị phân bổ |
| Lượt khám | `MOCK-ENC-01` | Gom các hoạt động thuộc một lượt; không mặc nhiên gom mọi lượt của cùng hồ sơ |
| Chỉ định/dòng dịch vụ | `MOCK-ORD-A`, `MOCK-ORD-B` | Đơn vị cần ánh xạ để biết phần nào thuộc phạm vi bản phân bổ |
| Kết quả | `MOCK-RES-A`, phiên bản 1 hoặc 2 | Chỉ liên kết định danh và phiên bản khi cần; sửa kết quả không tự thay con số bảo lãnh |
| Yêu cầu bảo lãnh | `MOCK-GREQ-01` | Yêu cầu cho một tập dòng dịch vụ xác định |
| Phản hồi bảo lãnh | `MOCK-GRESP-01` | Bằng chứng nguồn giả lập về quyết định đã được phê duyệt |
| Bản phân bổ | `MOCK-ALLOC-01`, phiên bản 1, 2, 3 | Biểu diễn `E/G/D/U` của phạm vi và phiên bản tương ứng |
| Sự kiện tiền giả lập | `MOCK-EVT-C01` | Dấu vết nhập từ hệ thống đối soát mô phỏng; tách khỏi bản phân bổ |

Một hồ sơ có thể có nhiều lịch hẹn và lượt khám. Một lượt có thể có nhiều yêu cầu bảo lãnh; các yêu cầu có thể trùng hoặc chỉ giao nhau một phần về dòng dịch vụ. Vì vậy, không tổng hợp chỉ theo mã người bệnh hoặc chỉ theo trạng thái “đã bảo lãnh”.

### 3.2. Khóa phạm vi tối thiểu

Một bản phân bổ cần nêu rõ:

1. Mã lượt khám giả lập và danh sách mã dòng dịch vụ nguồn.
2. Phiên bản danh mục dòng dịch vụ/giá trị ròng mà nguồn đã dùng.
3. Mã yêu cầu, mã phản hồi và tham chiếu phê duyệt giả lập.
4. Phiên bản phân bổ và phiên bản trước bị thay thế, nếu có.
5. Đơn vị tính, giá trị từng dòng và tổng phạm vi.
6. Thời điểm nguồn xác lập và thời điểm hệ thống tiếp nhận dưới dạng dữ liệu mô phỏng.

Nếu chỉ có một giá trị bảo lãnh chung cho cả lượt mà thiếu ánh xạ dòng, không được tự chia đều cho các dòng. Nếu chỉ có `G` mà không có phân loại phần còn lại, trạng thái phải thể hiện thiếu dữ liệu phân bổ, không trình bày một `D` được suy ra.

## 4. Mô hình dữ liệu và kiểm soát phiên bản

### 4.1. Lưu căn cứ, không tự tính quyền lợi

Hệ thống vận hành tiếp nhận dữ liệu đã phê duyệt từ nguồn giả lập, ghi nhận nguyên trạng và kiểm tra tính nhất quán. Nó không mở rộng bản xác nhận sang dịch vụ khác, không suy điều kiện áp dụng và không tự giải thích lý do của bên bảo lãnh.

Một bản ghi minh họa:

```json
{
  "allocationId": "MOCK-ALLOC-01",
  "version": 2,
  "replacesVersion": 1,
  "encounterId": "MOCK-ENC-01",
  "scopeVersion": "MOCK-SCOPE-02",
  "approvalRef": "MOCK-APPROVAL-02",
  "approvalSource": "MOCK-APPROVED-INPUT",
  "unit": "MOCK_DV",
  "recordType": "REPLACEMENT_SNAPSHOT",
  "lines": [
    {"orderId": "MOCK-ORD-A", "net": 1200000, "guaranteed": 900000, "directConfirmed": 200000, "unassigned": 100000},
    {"orderId": "MOCK-ORD-B", "net": 800000, "guaranteed": 500000, "directConfirmed": 200000, "unassigned": 100000}
  ]
}
```

Các nhãn `MOCK-APPROVAL-*` là dữ liệu bài tập, không phải chữ ký thật. Việc một thông điệp có trường `approvalRef` không tự chứng minh nó được phê duyệt; trong hệ thống thiết kế, kênh tiếp nhận và quyền xác nhận của nguồn cũng phải được kiểm soát. Trong bài tập, giả định nguồn và quyền đó đã được kiểm chứng bên ngoài.

Đối với bản ghi trên:

```text
Dòng A: 1.200.000 = 900.000 + 200.000 + 100.000
Dòng B:   800.000 = 500.000 + 200.000 + 100.000
Toàn bộ: 2.000.000 = 1.400.000 + 400.000 + 200.000 ĐV
```

Tổng dùng để phát hiện sai lệch, không thay thế dữ liệu dòng. Một tổng toàn lượt khớp vẫn có thể che việc gán nhầm phần trực tiếp giữa hai dòng dịch vụ.

### 4.2. Bản chụp thay thế khác sự kiện tăng giảm

Bài này dùng **bản chụp thay thế**: phiên bản 2 mô tả toàn bộ phạm vi của phiên bản đó và thay thế phiên bản 1 trong cách nhìn hiện hành. Không lấy tổng phiên bản 1 cộng phiên bản 2.

Báo cáo lịch sử có thể cho xem cả hai nhưng cần gắn nhãn “đã thay thế” với phiên bản cũ. Báo cáo hiện hành chỉ chọn một chuỗi phiên bản hợp lệ cho mỗi phạm vi, sau khi kiểm tra liên kết thay thế và quyền của nguồn. Không chọn đơn giản theo bản ghi đến sau cùng, vì thông điệp cũ có thể đến muộn.

Nếu thiết kế dùng sự kiện tăng giảm thay vì bản chụp, phải có đặc tả riêng. Không diễn giải cùng một thông điệp lúc là bản chụp, lúc là số tăng thêm.

### 4.3. Hai trục trạng thái độc lập

| Trục | Ví dụ trạng thái trong mô phỏng | Ý nghĩa |
|---|---|---|
| Tiếp nhận dữ liệu | Chờ kiểm tra, hợp lệ, cần làm rõ, đã thay thế | Bản ghi có đủ căn cứ để được dùng trong cách nhìn hiện hành hay không |
| Đầy đủ phân bổ | Còn phần chưa xác định, đã xác định đủ | Với bản hợp lệ, còn `U` hay không |

Đối soát các sự kiện tiền giả lập là trục thứ ba riêng. Một bản “hợp lệ, còn phần chưa xác định” có thể đồng thời có một sự kiện đã thu được nhập từ nguồn khác. Không dùng trạng thái tiếp nhận để khẳng định đã nhận tiền; không dùng sự kiện đã thu để suy ra phần nào được bảo lãnh.

## 5. Luồng nghiệp vụ nhận và cập nhật bản phân bổ

```mermaid
flowchart TD
    A["Nhận bản phân bổ từ nguồn giả lập đã phê duyệt"] --> B{"Đúng phạm vi, phiên bản và nguồn?"}
    B -->|Không| X["Ghi nhận cần làm rõ và giữ nguyên cách nhìn hợp lệ trước đó"]
    B -->|Có| C{"Đủ các dòng và E bằng G cộng D cộng U?"}
    C -->|Không| X
    C -->|Có| D{"Thông điệp đã xử lý?"}
    D -->|Có, nội dung giống| Y["Trả lại kết quả tiếp nhận, không cộng thêm"]
    D -->|Cùng mã nhưng khác nội dung| X
    D -->|Chưa| E["Ghi bản mới và liên kết bản bị thay thế"]
    E --> F["Cập nhật cách nhìn hiện hành theo phạm vi"]
    F --> G["Hiển thị G, D, U và căn cứ phiên bản cho đúng vai trò"]
    G --> H["Ghi nhật ký truy cập và thay đổi"]
```

Điểm bàn giao giữa các bên trong mô hình:

- **Nguồn phê duyệt giả lập:** chịu trách nhiệm cung cấp trọn bộ giá trị và căn cứ. Bài học không mô phỏng cách nguồn quyết định các giá trị đó.
- **Nhóm tiếp nhận dữ liệu:** xác định thông điệp có đúng mã, phạm vi và chuỗi phiên bản; chuyển ngoại lệ dữ liệu đến vai trò được phép làm rõ, không tự sửa `D` để khớp tổng.
- **Nhóm vận hành lượt khám:** tra cứu trạng thái được cấp quyền, biết dòng nào còn chưa xác định; không biến nhãn này thành quyết định cho phép hay từ chối chăm sóc.
- **Nhóm đối soát mô phỏng:** đối chiếu các bản phân bổ với sự kiện tiền nhập từ nguồn khác, chỉ ghi nhận khớp/chưa khớp theo dữ kiện, không tạo hành động thu hay hoàn tiền trong bài học.
- **Vai trò kiểm tra:** truy vết phiên bản, căn cứ và người thao tác với phạm vi đọc phù hợp.

Một giao diện có thể có bản hợp lệ cũ và bản mới đang cần làm rõ. Khi đó phải ghi rõ “đang hiển thị bản hợp lệ phiên bản 2; phiên bản 3 chưa được chấp nhận”, thay vì âm thầm thay tổng hoặc trộn các dòng của hai bản.

## 6. Sản phẩm mẫu: bảo lãnh một phần rồi hủy một dòng dịch vụ

### 6.1. Dữ liệu đầu vào

Tất cả dữ liệu chỉ phục vụ học tập, không gắn với người thật, cơ sở thật hoặc quy tắc bảo hiểm thật. Mỗi bản ở dưới do nguồn giả lập phê duyệt độc lập; người học không được suy ra quyền lợi theo tỷ lệ từ bản trước.

- Hồ sơ: `MOCK-PAT-01`.
- Lịch hẹn: `MOCK-APT-01`; lượt khám: `MOCK-ENC-01`.
- Dòng A: `MOCK-ORD-A`, giá trị ròng 1.200.000 ĐV.
- Dòng B: `MOCK-ORD-B`, giá trị ròng 800.000 ĐV.
- Phạm vi ban đầu gồm đúng hai dòng trên, tổng `E = 2.000.000` ĐV.
- Không có đầu vào nào cho phép kết luận về quyền lợi thực tế, hạn mức thực tế hay số tiền cần thu.

### 6.2. Mốc M1: bản phân bổ phiên bản 1

| Dòng | `E` | `G` | `D` đã xác nhận | `U` chưa xác định |
|---|---:|---:|---:|---:|
| A | 1.200.000 | 700.000 | 200.000 | 300.000 |
| B | 800.000 | 300.000 | 200.000 | 300.000 |
| **Tổng ĐV** | **2.000.000** | **1.000.000** | **400.000** | **600.000** |

Bản hợp lệ nhưng còn 600.000 ĐV chưa xác định bên chịu. Phần trực tiếp đã xác nhận là 400.000 ĐV, không phải 1.000.000 ĐV và cũng không đồng nghĩa số còn phải thu.

**Cần thiết kế:** người xem có thể mở phạm vi dòng, phiên bản và tham chiếu nguồn tương ứng với tổng. Trên màn hình không được có một nhãn “người bệnh còn nợ 1.000.000” được tự sinh từ `E - G`.

### 6.3. Mốc M2: nguồn phát hành phiên bản 2 thay thế phiên bản 1

| Dòng | `E` | `G` | `D` đã xác nhận | `U` chưa xác định |
|---|---:|---:|---:|---:|
| A | 1.200.000 | 900.000 | 200.000 | 100.000 |
| B | 800.000 | 500.000 | 200.000 | 100.000 |
| **Tổng ĐV** | **2.000.000** | **1.400.000** | **400.000** | **200.000** |

Ở phiên bản 2, `G` tăng 400.000 ĐV và `U` giảm 400.000 ĐV so với phiên bản 1. Đây là mô tả chênh lệch giữa hai bản đã được nguồn phê duyệt, không phải phép tính quyền lợi mới của hệ thống tiếp nhận. `D` vẫn bằng 400.000 ĐV vì nguồn xác nhận như vậy.

**Tiêu chí chấp nhận tại M2:**

1. Cách nhìn hiện hành chỉ dùng phiên bản 2: `E/G/D/U = 2.000.000/1.400.000/400.000/200.000` ĐV.
2. Phiên bản 1 được giữ trong lịch sử, có liên kết đến bản thay thế.
3. Gửi lại đúng thông điệp phiên bản 2 không làm tăng bất kỳ tổng nào.
4. Một bản sao phiên bản 1 đến muộn không làm hệ thống lùi về số cũ.
5. Chưa có dữ liệu chứng minh tiền thực nhận, nên không hiện “đã nhận bảo lãnh 1.400.000 ĐV”.

### 6.4. Mốc M3: tiếp nhận sự kiện đã thu giả lập của dòng B

Hệ thống nhận từ nguồn đối soát mô phỏng một sự kiện lịch sử `MOCK-EVT-C01`: nguồn ghi nhận **đã thu giả lập 200.000 ĐV**, liên kết dòng B và mã tham chiếu `MOCK-RCP-01`. Đây là sự kiện nhập sẵn để học cách truy vết, không phải yêu cầu thực hiện thu tiền.

Sau tiếp nhận:

- Bản phân bổ hiện hành vẫn là phiên bản 2 và không đổi `G/D/U`.
- Lưu riêng mã sự kiện, nguồn, số tiền, đơn vị và dòng B.
- Không lấy 200.000 ĐV này để trừ `U` của dòng A hoặc dòng B.
- Không dùng sự kiện đã thu làm căn cứ xác nhận phần trực tiếp của một dòng khác.

Hệ thống cần thể hiện “phân bổ đã xác nhận” và “sự kiện tiền do nguồn mô phỏng báo về” ở hai nhóm thông tin riêng, tránh một trường duy nhất tên “còn lại”.

### 6.5. Mốc M4: dòng B bị hủy theo đầu vào đã phê duyệt

Nguồn giả lập gửi phiên bản phạm vi mới và bản phân bổ phiên bản 3 thay thế phiên bản 2. Trong phiên bản 3, dòng B có giá trị ròng và các phần phân bổ bằng 0; dòng A được giữ nguyên theo đúng đầu vào nguồn:

| Dòng | `E` | `G` | `D` đã xác nhận | `U` chưa xác định |
|---|---:|---:|---:|---:|
| A | 1.200.000 | 900.000 | 200.000 | 100.000 |
| B, đã hủy trong phạm vi mới | 0 | 0 | 0 | 0 |
| **Tổng ĐV** | **1.200.000** | **900.000** | **200.000** | **100.000** |

Đối chiếu sự khác nhau giữa phiên bản 2 và 3:

```text
E giảm 800.000 ĐV.
G giảm 500.000 ĐV.
D giảm 200.000 ĐV.
U giảm 100.000 ĐV.
Tổng ba phần giảm: 500.000 + 200.000 + 100.000 = 800.000 ĐV.
```

Không chuyển 500.000 ĐV bảo lãnh cũ của B sang dòng A; không dùng nó để xóa 100.000 ĐV chưa xác định của A. Mọi thay đổi bên chịu cần bản đầu vào mới đã được nguồn phê duyệt cho đúng dòng và phạm vi.

Sự kiện `MOCK-EVT-C01` vẫn tồn tại trong lịch sử, dù `D` hiện hành của B bằng 0. Hủy dòng dịch vụ và cập nhật phân bổ không được xóa bằng chứng sự kiện đã thu giả lập. Hồ sơ đối soát cần gắn nhãn **cần làm rõ sự kiện sau hủy** và chuyển đến vai trò đối soát được phép. Bài học không suy ra hành động hay thời điểm hoàn tiền.

Nếu sau đó nguồn có thẩm quyền giả lập báo một sự kiện hoàn trả đã ghi nhận `MOCK-EVT-R01` là 200.000 ĐV và liên kết rõ về `MOCK-EVT-C01`, hệ thống có thể ghi thêm sự kiện này và đối chiếu cặp tham chiếu. Đó là tiếp nhận kết quả nguồn báo về, không phải thao tác chi trả. Không cập nhật `D` của dòng A, không cộng hoặc trừ sự kiện này vào bản phân bổ phiên bản 3.

### 6.6. Mốc M5: điều chỉnh kết quả, giữ đúng ranh giới

Nguồn nghiệp vụ gửi liên kết `MOCK-RES-A` phiên bản 2 thay thế phiên bản 1, thuộc cùng dòng A. Bài học chỉ dùng mã và số phiên bản, không chứa nội dung kết quả chuyên môn.

- Lưu liên kết kết quả mới và dấu vết phiên bản trước.
- Không đổi bản phân bổ chỉ vì phiên bản kết quả thay đổi.
- Nếu có thay đổi tài chính theo đầu vào riêng, cần một bản phân bổ mới có căn cứ riêng; không suy nó từ nội dung kết quả.
- Màn hình bảo lãnh không cần tải hoặc hiển thị kết quả chuyên môn để kiểm tra đẳng thức phân bổ.

**Kết quả cuối tình huống:** bản phân bổ hiện hành là phiên bản 3, còn `U = 100.000` ĐV chưa xác định bên chịu; đây không phải nợ người bệnh. Các sự kiện tiền mô phỏng và lịch sử kết quả vẫn truy vết được độc lập.

### 6.7. Bộ đầu ra bàn giao và lý do thiết kế

Đầu ra cuối nhánh chính M1–M5 dưới đây giả định **chưa nhận sự kiện hoàn trả**. Nhánh nhận `MOCK-EVT-R01` ở M4 là lựa chọn kiểm thử riêng, không mặc định xảy ra.

| Thành phần đầu ra | Giá trị/trạng thái phải bàn giao cho vai trò được phép |
|---|---|
| Bản hiện hành | `MOCK-ALLOC-01`, phiên bản 3 thay thế 2, thuộc `MOCK-ENC-01`; liên kết bản phạm vi và căn cứ nguồn gửi cùng phiên bản 3 |
| Dòng A và tổng hiện hành | `E/G/D/U = 1.200.000/900.000/200.000/100.000` ĐV; nhãn còn phần chưa xác định bên chịu |
| Dòng B | Đã hủy trong phạm vi mới; `E/G/D/U = 0/0/0/0`; vẫn tra được các giá trị lịch sử |
| Lịch sử phân bổ | Chuỗi 1 → 2 → 3; bản 1 và 2 đã thay thế, không cộng vào tổng hiện hành |
| Luồng sự kiện đối soát | Giữ `MOCK-EVT-C01` 200.000 ĐV của B và `MOCK-RCP-01`; nhãn cần làm rõ sự kiện sau hủy; không có kết luận đã hoàn |
| Lịch sử kết quả | `MOCK-RES-A` phiên bản 2 thay thế 1; chỉ hiển thị định danh/phiên bản trong phạm vi được cấp |
| Bằng chứng kiểm tra | Lưu nguồn, định danh thông điệp, quan hệ phiên bản, người/vai trò tiếp nhận và kết quả kiểm tra; các AC ở mục 9 phải quan sát được |

Bốn lựa chọn phân tích thiết kế tạo ra bộ đầu ra này:

1. **Phân bổ theo dòng trước khi tổng hợp:** tránh tổng đúng nhưng phần trực tiếp bị gán nhầm dòng. Khi hủy B, có thể đối chiếu riêng B mà không tự san giá trị sang A.
2. **Bản chụp có chuỗi thay thế:** biểu diễn rõ bản nào đang có hiệu lực và giữ được lịch sử. Nhờ vậy bản cũ đến muộn hay bản 2 gửi lại không làm tăng tổng hoặc lùi dữ liệu.
3. **Tách ba phần và tách sự kiện tiền:** giữ `U` độc lập vì chưa có căn cứ xác định bên chịu; giữ sự kiện đã thu ngoài `G/D/U` vì đó là loại bằng chứng khác, không phải bản phân bổ.
4. **Tách quyền và liên kết kết quả:** người đối soát có thể kiểm tra phạm vi, số và phiên bản mà không đọc nội dung kết quả; thay đổi kết quả không tự tạo thay đổi phân bổ.

**Kiểm thử ngoại lệ đầu-cuối:** Giả sử đang hiển thị phiên bản 2, một thông điệp tự nhận là phiên bản 3 nhưng thiếu căn cứ phạm vi mới được gửi đến. Khi kiểm tra không đạt, hệ thống giữ bản 2 cùng nhãn phiên bản rõ ràng, lưu thông điệp cần làm rõ và chưa công bố tổng của bản 3. Sau khi nhận đúng bản 3 đã xác minh quan hệ thay thế và phạm vi, hệ thống mới có bộ đầu ra trên. Cả hai bước chỉ thay đổi trạng thái dữ liệu, không đặt điều kiện tiếp cận chăm sóc.

## 7. Các nhánh ngoại lệ cần đặc tả

### 7.1. Chưa có phản hồi hoặc chỉ có một phần dữ liệu

“Đang chờ”, “không nhận được thông điệp” và “nguồn chỉ gửi `G`” không phải cùng một trạng thái. Không có phản hồi không đồng nghĩa giá trị bảo lãnh bằng 0; giá trị bảo lãnh bằng 0 cũng không tự xác nhận toàn bộ `D`.

Hiển thị tình trạng dữ liệu và phần còn thiếu. Nếu có bản hợp lệ trước đó, giữ rõ nhãn phiên bản của bản đó; nếu chưa có, không hiển thị một bảng `G/D/U` như đã được xác nhận.

### 7.2. Tổng đúng nhưng dòng sai

Một thông điệp vẫn có thể có tổng `D = 400.000` ĐV trong khi phân bổ nhầm toàn bộ vào dòng A. Kiểm tra căn cứ ánh xạ từng dòng, không chấp nhận chỉ vì tổng toàn lượt khớp. Dữ liệu sai ánh xạ chuyển sang cần làm rõ, không tự sửa theo tỷ lệ.

### 7.3. Hai phản hồi giao nhau về phạm vi

Nếu hai nguồn hoặc hai yêu cầu cùng nhắc đến dòng B, cần xác định chúng là bản thay thế hay các phần phân bổ đồng thời đã được nguồn phê duyệt. Thiếu căn cứ thì chưa hình thành một cách nhìn hợp nhất đáng tin cậy.

Không cộng hai số `G` chỉ vì chúng có mã phản hồi khác nhau; không mặc định hai phản hồi cùng hợp lệ tạo ra quyền lợi kép. Lưu tham chiếu và chặn việc xuất bản cách nhìn tổng hợp đang mâu thuẫn, nhưng không gắn việc xử lý dữ liệu này với quyết định tiếp cận chăm sóc.

### 7.4. Lịch hẹn trùng

Hai lịch hẹn giả lập cùng tham chiếu một hồ sơ không mặc nhiên tạo hai lượt hoặc hai dòng dịch vụ có giá trị. Kiểm tra nguồn gốc dòng và mã lượt trước khi nhận vào phạm vi. Không lấy số lịch hẹn để nhân số phân bổ.

### 7.5. Gộp hồ sơ trùng

Gộp `MOCK-PAT-OLD` vào `MOCK-PAT-01` chỉ được phản ánh sau một quyết định gộp có người có thẩm quyền giả lập phê duyệt và có nhật ký. Giữ liên kết mã nguồn, lịch sử đối tượng cũ và mã dòng gốc.

Nếu hai hồ sơ cùng chứa bản sao dòng `MOCK-ORD-B`, thay tham chiếu hồ sơ không tạo thêm một dòng có giá trị 800.000 ĐV. Ngược lại, hai dòng thực sự khác nhau không được loại bỏ chỉ vì cùng mã hồ sơ sau gộp. Phân biệt bản sao dữ liệu với nghiệp vụ độc lập thông qua căn cứ nguồn đã xác nhận.

### 7.6. Dữ liệu điều chỉnh đến không đúng thứ tự

Phiên bản 3 có thể đến trước khi hệ thống biết phiên bản 2. Không tự đoán chuỗi thay thế. Lưu trạng thái chờ xác minh liên kết; chỉ cập nhật cách nhìn sau khi nguồn và quan hệ phiên bản được xác nhận đủ theo đặc tả. Giữ riêng thời điểm nguồn phát hành và thời điểm tiếp nhận để người kiểm tra hiểu trình tự.

### 7.7. Thông điệp trùng mã nhưng khác nội dung

Thông điệp có cùng mã sự kiện/phiên bản mà đổi số liệu là xung đột, không phải bản gửi lại thông thường. Không ghi đè im lặng hoặc ghi nhận lần thứ hai như giá trị tăng thêm. Ghi dấu xung đột và yêu cầu nguồn giả lập xác nhận một bản điều chỉnh mới có định danh rõ.

## 8. Quyền truy cập và nhật ký

Không vì đây là màn hình bảo lãnh mà mọi vai trò đều được đọc toàn bộ hồ sơ người bệnh. Một ma trận minh họa cần được cơ sở giả lập phê duyệt trước khi áp dụng trong bài tập:

| Vai trò giả lập | Được xem theo phân công | Không được làm chỉ từ quyền này |
|---|---|---|
| Tiếp nhận lượt | Mã lượt, trạng thái dữ liệu, tham chiếu yêu cầu trong phạm vi được giao | Đọc nội dung kết quả, thay đổi `G/D/U` |
| Xử lý hồ sơ bảo lãnh | Phạm vi dòng, bản phân bổ, tham chiếu phê duyệt cần cho hồ sơ được giao | Tự giải thích quyền lợi thật hoặc sửa số đã phê duyệt |
| Đối soát mô phỏng | Bản phân bổ và các sự kiện tiền mô phỏng cần đối chiếu | Truy cập nội dung kết quả, tự khởi tạo thu/chi hoặc suy công nợ |
| Kiểm tra độc lập | Lịch sử và căn cứ trong phạm vi kiểm tra được cấp | Sửa bản hiện hành hoặc xem mọi hồ sơ ngoài phạm vi |
| Người xem phần trực tiếp giả lập | Phần được phép công bố của đúng lượt đã xác thực | Xem dữ liệu người khác hoặc ghi đè căn cứ nguồn |

Quyền xem tổng, xem chi tiết dòng, xem căn cứ và xác nhận tiếp nhận là các quyền khác nhau. Tham chiếu phê duyệt có thể cho biết có căn cứ mà không buộc sao chép toàn bộ tài liệu gốc vào giao diện tổng hợp.

Nhật ký cần đủ để trả lời:

- Ai hoặc dịch vụ nào tiếp nhận, xem hay xuất thông tin; dựa trên vai trò và phạm vi nào?
- Đối tượng nào, bản nguồn nào, phiên bản trước/sau nào liên quan?
- Lý do cập nhật và kết quả tiếp nhận là gì?
- Thông điệp nào bị coi là gửi lại, thông điệp nào bị xung đột?
- Ai xác nhận quyết định gộp hồ sơ hoặc làm rõ ngoại lệ dữ liệu?

Không ghi nội dung kết quả chuyên môn hoặc tài liệu cá nhân vào nhật ký tổng hợp chỉ để dễ tìm kiếm. Dữ liệu trong bài tập phải tiếp tục dùng mã `MOCK-*` và các giá trị mô phỏng, kể cả khi xuất bảng đối chiếu.

## 9. Tiêu chí nghiệm thu gắn với nghiệp vụ

| Mã | Đầu vào/điều kiện giả lập | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Nhận phiên bản 1 đầy đủ | Hiển thị riêng `G = 1.000.000`, `D = 400.000`, `U = 600.000` ĐV và đúng phạm vi |
| AC-02 | Chỉ nhận `G = 1.000.000` nhưng chưa có xác nhận `D/U` | Báo thiếu dữ liệu phân bổ; không tự tạo phần trực tiếp 1.000.000 ĐV |
| AC-03 | Nhận phiên bản 2 thay thế hợp lệ | Hiện tổng phiên bản 2; phiên bản 1 chỉ ở lịch sử, không cộng hai bản |
| AC-04 | Gửi lại nguyên thông điệp phiên bản 2 | Không đổi tổng và không tạo thêm một bản nghiệp vụ có hiệu lực |
| AC-05 | Cùng mã thông điệp nhưng số khác | Ghi nhận xung đột, giữ cách nhìn hợp lệ cũ và căn cứ xử lý |
| AC-06 | Nhận sự kiện đã thu giả lập 200.000 ĐV của B | Lưu vào luồng sự kiện đối soát riêng; `G/D/U` không đổi |
| AC-07 | Nhận hủy B và bản phân bổ phiên bản 3 | `E/G/D/U = 1.200.000/900.000/200.000/100.000` ĐV; sự kiện đã thu vẫn còn |
| AC-08 | Chưa có sự kiện nguồn báo hoàn trả sau hủy | Có ngoại lệ đối soát cần làm rõ, không tuyên bố đã hoàn, không tự tạo hành động tiền |
| AC-09 | Nhận liên kết kết quả A phiên bản 2 | Lịch sử kết quả được giữ, bản phân bổ không tự thay đổi |
| AC-10 | Người dùng ngoài phạm vi mở mã lượt | Không trả tổng, chi tiết hoặc căn cứ ngoài quyền; ghi nhận theo quy định giả lập |
| AC-11 | Gộp hồ sơ có phê duyệt, gặp bản sao cùng dòng nguồn | Không nhân đôi dòng và tổng; có liên kết truy vết trước/sau gộp |
| AC-12 | Bản cũ đến muộn hoặc bản mới thiếu liên kết | Không lùi hay trộn dữ liệu; thể hiện rõ bản đang hiển thị và bản cần làm rõ |

Các tiêu chí trên kiểm tra hành vi hệ thống với dữ liệu giả lập. Chúng không phải tiêu chí quyết định quyền lợi, công nợ, chỉ định dịch vụ hoặc cho phép tiếp cận chăm sóc trong thực tế.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách tránh trong mô hình |
|---|---|---|
| Gọi `E - G` là khoản người bệnh phải trả | Biến phần chưa xác định thành nghĩa vụ đã xác nhận | Chỉ dùng `D` đã được nguồn phê duyệt; luôn tách `U` |
| Dùng “còn lại” cho cả chưa phân bổ và chênh lệch sự kiện tiền | Người đọc không biết số đang nói về bên chịu hay sự kiện đã ghi nhận | Đặt nhãn và đơn vị rõ, tách hai luồng dữ liệu |
| Đồng nhất bảo lãnh với tiền đã nhận | Báo cáo mô tả sai tình trạng đối soát | Dùng mã sự kiện tiền và căn cứ riêng, không suy từ `G` |
| Cộng các bản chụp thay thế | Tổng tăng giả sau mỗi lần cập nhật | Chọn một phiên bản hợp lệ hiện hành, giữ bản cũ trong lịch sử |
| Tự san phần bảo lãnh giữa các dòng | Ánh xạ bên chịu không còn đúng nguồn | Yêu cầu bản phân bổ mới theo dòng; không chia tỷ lệ tùy ý |
| Xóa lịch sử sau khi hủy dịch vụ | Mất căn cứ kiểm tra sự kiện đã thu và điều chỉnh | Lưu dòng bị hủy, bản cũ và các tham chiếu nguồn |
| Gộp theo hồ sơ mà không giữ mã dòng gốc | Nhân đôi hoặc làm mất nghiệp vụ | Giữ nguồn gốc dòng và quyết định gộp có phê duyệt |
| Dùng trạng thái bảo lãnh làm quyền truy cập chăm sóc | Vượt phạm vi bài và trộn quyết định dữ liệu với nghiệp vụ chăm sóc | Chỉ phản ánh tình trạng dữ liệu; không thêm điều kiện tiếp cận dịch vụ |
| Mở nội dung kết quả cho người chỉ cần đối soát | Lộ thông tin không cần thiết | Chỉ dùng mã và liên kết phiên bản cần thiết theo quyền |

## 11. Bài thực hành

Các bài dưới đây độc lập với nhau và với tình huống M1–M5. Không cộng các bộ số liệu lại. Mọi số là ĐV mô phỏng và mọi phân loại đều là đầu vào đã được nguồn giả lập phê duyệt, trừ chỗ nêu rõ dữ liệu đang thiếu.

### Bài 1. Nhãn hiển thị

Nguồn gửi một dòng `E = 900.000`, `G = 500.000`, `D = 150.000`, `U = 250.000`.

1. Kiểm tra tổng.
2. Viết ba nhãn số liệu cho màn hình.
3. Giải thích vì sao không được hiển thị “người bệnh còn nợ 400.000”.

### Bài 2. Thay thế và gửi lại

Hai bản chụp của cùng một phạm vi:

| Phiên bản | `E` | `G` | `D` | `U` |
|---|---:|---:|---:|---:|
| 1 | 1.500.000 | 800.000 | 300.000 | 400.000 |
| 2, thay thế 1 | 1.500.000 | 1.000.000 | 300.000 | 200.000 |

Phiên bản 2 đến hai lần với nội dung và định danh giống nhau. Hãy nêu bản hiện hành, tổng hiển thị, cách xử lý lần gửi lại và bằng chứng cần giữ cho lịch sử.

### Bài 3. Hủy dòng có sự kiện tiền giả lập

Bản đã phê duyệt có hai dòng:

| Dòng | `E` | `G` | `D` | `U` |
|---|---:|---:|---:|---:|
| X | 600.000 | 300.000 | 100.000 | 200.000 |
| Y | 400.000 | 200.000 | 100.000 | 100.000 |

Nguồn đối soát mô phỏng đã báo một sự kiện đã thu 100.000 ĐV của Y. Nguồn phê duyệt sau đó gửi bản mới: Y bị hủy, mọi phần của Y bằng 0, X không đổi. Chưa có sự kiện nguồn báo hoàn trả.

Hãy nêu tổng hiện hành, trạng thái phần chưa xác định, cách lưu sự kiện cũ và hai điều hệ thống không được tự kết luận.

### Bài 4. Thiếu đầu vào

Nguồn gửi `E = 700.000`, `G = 300.000`; không có giá trị `D/U` và không có phân loại phần còn lại. Người xử lý đề xuất tạo `D = 400.000`, `U = 0` cho khớp tổng.

Hãy chỉ ra vì sao đề xuất chưa hợp lệ và viết tiêu chí nghiệm thu để ngăn việc này. Bàn giao một bảng quyết định hai dòng cho hai trường hợp: có bản hợp lệ trước đó và chưa có bản hợp lệ trước đó; với mỗi dòng, nêu nhãn hiển thị và hành vi được phép. Viết thêm một tiêu chí Given–When–Then bảo vệ cả hai trường hợp. Không điền quyền lợi hoặc số phải trả thay cho nguồn.

### Tự đối chiếu bài tập

<details>
<summary>Mở sau khi tự làm</summary>

**Bài 1:** `500.000 + 150.000 + 250.000 = 900.000` ĐV. Ba nhãn lần lượt là “bảo lãnh đã xác nhận 500.000”, “trực tiếp đã xác nhận 150.000”, “chưa xác định bên chịu 250.000”. `E - G = 400.000` gồm cả `D` và `U`, không phải kết luận công nợ. Không có dữ kiện về sự kiện tiền hoặc nghĩa vụ còn lại.

**Bài 2:** chỉ phiên bản 2 hiện hành, với `1.500.000/1.000.000/300.000/200.000` ĐV. Lần gửi lại không làm tăng tổng. Lưu định danh thông điệp, kết quả nhận lại và liên kết phiên bản 2 thay thế 1; bản 1 giữ trong lịch sử. Không cộng `G` thành 1.800.000 hoặc 2.800.000 ĐV.

**Bài 3:** tổng mới bằng chính dòng X: `E/G/D/U = 600.000/300.000/100.000/200.000` ĐV. `U = 200.000` chưa xác định bên chịu, không phải nợ người bệnh. Giữ sự kiện đã thu giả lập 100.000 ĐV của Y, liên kết dòng bị hủy và ngoại lệ đối soát. Không tự tuyên bố đã hoàn trả; không tự trừ số này vào `U` hoặc `D` của X, cũng không tạo hành động tiền.

**Bài 4:** dữ liệu đủ để biết có chênh lệch 400.000 ĐV nhưng thiếu xác nhận cách phân loại. Không được tự biến chênh lệch thành `D`. Tiêu chí mẫu: “Khi nhận đầu vào chỉ có `E/G` và thiếu xác nhận `D/U`, hệ thống ghi nhận bản phân bổ thiếu dữ liệu, không xuất bản `D = E - G`, giữ rõ bản hợp lệ trước đó nếu có và chuyển yêu cầu làm rõ đến vai trò được phép.”

| Điều kiện | Nhãn hiển thị và hành vi được phép |
|---|---|
| Có bản hợp lệ trước đó | Hiện bản hợp lệ cũ kèm đúng phiên bản; tách nhãn bản mới thiếu dữ liệu, lưu căn cứ và yêu cầu làm rõ; không trộn hai bản |
| Chưa có bản hợp lệ trước đó | Hiện chưa có bản phân bổ hợp lệ; ghi nhận đầu vào thiếu, không xuất bảng `G/D/U` như đã được xác nhận |

**Given** đầu vào thiếu `D/U`, dù có hay chưa có bản hợp lệ cũ; **When** người xử lý đề xuất dùng `D = E - G`; **Then** hệ thống không công bố giá trị suy diễn, giữ đúng nhãn theo bảng và ghi nhận yêu cầu làm rõ. Hai nhánh phải khác cách hiển thị vì chỉ nhánh đầu có dữ liệu hợp lệ để tham chiếu.

</details>

## 12. Câu hỏi tự kiểm tra

1. Bảo lãnh một phần khác với việc đã biết đầy đủ phần người bệnh chịu ở điểm nào?
2. Vì sao cần có phần `U`, và vì sao không nên đặt nhãn `U` là nợ?
3. Một bản phân bổ có tổng khớp đã đủ để chấp nhận chưa?
4. Vì sao bản chụp phiên bản 2 không được cộng với phiên bản 1?
5. Hủy dịch vụ đã có sự kiện đã thu giả lập làm thay đổi những đối tượng nào và không được xóa đối tượng nào?
6. Sửa phiên bản kết quả có tự thay `G/D/U` hay không?
7. Sau gộp hồ sơ, cần giữ những khóa và căn cứ nào để tránh tính trùng?
8. Vì sao người xử lý bảo lãnh không mặc nhiên được xem nội dung kết quả?

<details>
<summary>Gợi ý đối chiếu câu hỏi</summary>

1. Phần bảo lãnh được xác nhận chưa xác định toàn bộ bên chịu phần còn lại; cần đầu vào riêng cho `D` và `U`.
2. `U` làm lộ rõ khoảng chưa được phân loại; không có xác nhận bên chịu nên không thể coi là nợ người bệnh.
3. Chưa đủ: còn phải đúng nguồn, phạm vi, dòng, đơn vị, căn cứ và chuỗi phiên bản.
4. Chúng là hai cách mô tả thay thế của một phạm vi chứ không phải hai khoản phát sinh độc lập.
5. Cập nhật trạng thái/phạm vi dòng theo nguồn và nhận bản phân bổ mới; giữ lịch sử dòng, bản phân bổ cũ và sự kiện đã thu giả lập, mở ngoại lệ đối soát nếu cần.
6. Không. Chỉ cập nhật liên kết và lịch sử kết quả; thay đổi phân bổ cần căn cứ phê duyệt riêng.
7. Mã dòng nguồn, mã lượt, liên kết hồ sơ cũ/mới, mã thông điệp và quyết định gộp có phê duyệt, cùng lịch sử bản phân bổ.
8. Quyền đọc phải gắn mục đích và phạm vi. Đối chiếu số phân bổ chỉ cần định danh dòng và căn cứ phù hợp, không cần nội dung kết quả chuyên môn.

</details>

## 13. Checklist nghiệm thu

- [ ] Đã tách hồ sơ, lịch hẹn, lượt khám, dòng dịch vụ, kết quả, yêu cầu và bản phân bổ.
- [ ] Đã định nghĩa phạm vi, đơn vị, nguồn có thẩm quyền giả lập và căn cứ phiên bản.
- [ ] `G`, `D`, `U` là đầu vào đã được nguồn xác nhận, không phải quyền lợi tự tính.
- [ ] Đã kiểm tra đẳng thức theo từng dòng và tổng trong cùng một bản hợp lệ.
- [ ] Đã tách “chưa xác định” khỏi “trực tiếp đã xác nhận” và khỏi mọi kết luận công nợ.
- [ ] Đã tách bản phân bổ khỏi sự kiện tiền mô phỏng, không hướng dẫn thu hoặc chi.
- [ ] Đã xử lý bản thay thế, bản cũ đến muộn, gửi lại và thông điệp xung đột.
- [ ] Đã kiểm thử hủy dòng có sự kiện đã thu giả lập mà vẫn giữ đầy đủ dấu vết.
- [ ] Đã kiểm thử lịch hẹn trùng, gộp hồ sơ có phê duyệt và sửa kết quả có phiên bản.
- [ ] Đã giới hạn quyền đọc/sửa/xuất, không lấy nội dung kết quả ngoài nhu cầu.
- [ ] Không dùng trạng thái bảo lãnh làm điều kiện tiếp cận chăm sóc.
- [ ] Không dùng dữ liệu thật, điều khoản bảo hiểm thật hoặc đưa lời khuyên chẩn đoán, điều trị, tài chính, pháp lý.

**Điểm nhớ:** bảo lãnh một phần là bài toán nguồn xác nhận, phạm vi và phiên bản. Hệ thống phải nói rõ phần nào đã được phân loại, phần nào còn chưa xác định và căn cứ nào đứng sau các số đó, thay vì tự quyết định ai phải trả phần chênh lệch.

## 14. Tài liệu tham khảo

Các nguồn chính thức dưới đây hỗ trợ tra cứu cấu trúc phản hồi, căn cứ phiên bản và nhật ký. `E/G/D/U`, các trạng thái tiếng Việt và đơn vị ĐV là quy ước riêng của bài tập, **không phải công thức hoặc ánh xạ trường do FHIR quy định**. JSON ở mục 4 là mô hình nội bộ minh họa, không phải một tài nguyên FHIR hợp lệ; bài không dùng nguồn tham khảo để giải thích điều khoản hay quyền lợi bảo hiểm thật.

1. [HL7 FHIR R4 — ClaimResponse, Scope and Usage; Resource Content](https://hl7.org/fhir/R4/claimresponse.html). Tra cứu cách cấu trúc phản hồi gắn với yêu cầu và các dòng nguồn để phân biệt dữ liệu phản hồi với cách nhìn tổng hợp nội bộ.
2. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html). Tra cứu liên kết tài nguyên/phiên bản đích với hoạt động, nguồn và tác nhân để thiết kế dấu vết thay thế bản phân bổ.
3. [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sự kiện và truy cập, đồng thời phân biệt bằng chứng sử dụng dữ liệu với căn cứ hình thành dữ liệu trong Provenance.
