# Gửi yêu cầu bảo lãnh với người bệnh, dịch vụ và chi phí dự kiến

> **Trọng tâm bài học:** Lập gói bàn giao nội bộ đúng hồ sơ, đúng lượt, đúng dòng dịch vụ và đúng phiên bản dự toán để giải thích được từng số tiền dự kiến. **Nguyên tắc cốt lõi:** Chốt bản chụp bất biến, kiểm tra lại quyền tại lúc bàn giao và dùng khóa chống trùng để một nội dung chỉ tạo một mục hàng đợi mô phỏng; biên nhận kỹ thuật không thay thế quyết định bảo lãnh.

> **Phạm vi bài học:** Phân tích việc lập, kiểm tra và chuyển một gói yêu cầu bảo lãnh vào **hàng đợi hành chính giả lập**. “Gửi” trong toàn bài không phải gửi cho doanh nghiệp bảo hiểm, không xác minh quyền lợi, không xin phê duyệt thật và không thực hiện thanh toán. Mọi mã, dịch vụ, chứng từ và số tiền đều là dữ liệu học tập hư cấu. Không dùng thông tin định danh thật hay nội dung chẩn đoán, điều trị.

## Mục tiêu học tập

- Phân biệt ít nhất năm đối tượng: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ và kết quả.
- Thiết kế gói yêu cầu liên kết được tới một phiên bản dự toán và từng dòng dịch vụ.
- Chỉ ra những trường hợp phải chặn bàn giao thay vì đoán dữ liệu.
- Kiểm tra tổng dự kiến bằng các phần tiền được khai báo trong tình huống giả lập.
- Xử lý gửi lại, sửa dự toán và hủy dịch vụ mà không làm mất lịch sử.

## 1. Bối cảnh nghiệp vụ và điểm dừng

Trong vận hành cơ sở y tế, người lập yêu cầu cần diễn đạt được: yêu cầu đang nói đến đúng hồ sơ nào, phát sinh trong lượt nào, gồm những dịch vụ nào và chi phí được ước tính theo phiên bản nào. Nếu chỉ gửi một con số tổng hoặc một ảnh chụp bảng kê, bộ phận tiếp theo khó biết con số còn hiệu lực hay đã bị thay bởi việc hủy dịch vụ, thay đổi số lượng hoặc sửa thông tin nguồn.

Bài học này mô hình hóa một bàn giao có thể kiểm chứng:

1. Chọn đúng các tham chiếu nghiệp vụ đã được kiểm tra trong môi trường học tập.
2. Chốt danh sách dòng dịch vụ và phiên bản dự toán giả lập.
3. Kiểm tra dữ liệu tối thiểu, phạm vi truy cập và các mâu thuẫn.
4. Lưu một bản chụp bất biến, tạo đúng một mục trong hàng đợi mô phỏng.
5. Ghi nhận hàng đợi đã tiếp nhận về mặt kỹ thuật, hoặc chỉ ra lỗi cần sửa.

**Điểm dừng là biên nhận kỹ thuật giả lập.** Biên nhận không chứng minh bên thứ ba đã xem hồ sơ, đồng ý bảo lãnh, xác nhận điều kiện hưởng hay cam kết chi trả. Trạng thái lượt khám, lịch hẹn, kết quả và công nợ cũng không tự thay đổi theo biên nhận này.

## 2. Các đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bài | Quan hệ và giới hạn |
|---|---|---|
| Hồ sơ người bệnh | Đối tượng hành chính được tham chiếu bằng mã giả lập không mang ý nghĩa | Không phải lịch hẹn và không thay thế bằng số điện thoại |
| Lịch hẹn | Kế hoạch sử dụng một khung thời gian | Có thể bị trùng, hủy hoặc chưa chuyển thành lượt |
| Lượt khám | Phạm vi hoạt động đã được xác lập trong bài tập vận hành | Liên kết hồ sơ người bệnh và có thể có nhiều chỉ định |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong lượt | Có trạng thái riêng; chưa phải bằng chứng đã thực hiện hoặc được chi trả |
| Dòng dự toán | Dòng tiền dự kiến của một phạm vi dịch vụ theo phiên bản | Chứa số lượng, đơn giá giả lập và tổng dòng; không phải khoản đã thu |
| Kết quả | Đầu ra của một dịch vụ với quan hệ phiên bản | Bài này chỉ dùng tham chiếu và phiên bản khi cần, không đọc nội dung chuyên môn |
| Gói yêu cầu bảo lãnh | Bản chụp dữ liệu tối thiểu phục vụ bàn giao mô phỏng | Không phải hóa đơn, biên nhận thu tiền hoặc quyết định của bên thứ ba |

Một hồ sơ có thể có hai lịch hẹn trùng nhưng chỉ một lượt hợp lệ cho phạm vi đang xử lý. Nếu hệ thống lấy “lịch hẹn mới nhất” để suy lượt rồi gom mọi dịch vụ cùng hồ sơ, yêu cầu có thể chứa dịch vụ của lượt khác.

**Quy tắc phạm vi cho bài tập:** một gói chỉ chứa một hồ sơ hiệu lực và một lượt đã xác định. Mọi dòng dịch vụ phải truy ngược về đúng lượt đó. Đây là quy ước thiết kế của bài, không khẳng định mọi tổ chức ngoài đời đều dùng cùng một cấu trúc.

## 3. Vai trò, quyền truy cập và dữ liệu tối thiểu

Tách quyền xem dữ liệu nguồn, lập bản nháp, xác nhận bàn giao và đọc nhật ký. Một người có quyền mở lượt không mặc nhiên có quyền xuất toàn bộ hồ sơ.

| Vai trò giả lập | Được làm trong bài | Không được làm |
|---|---|---|
| Nhân viên lập gói | Chọn tham chiếu được cấp quyền, xem dòng dự toán cần dùng, lưu nháp | Đổi chủ thể hồ sơ, tự sửa số tiền nguồn hoặc mở nội dung kết quả |
| Nhân viên kiểm tra | Đối chiếu phạm vi, số học, phiên bản và căn cứ chia sẻ giả lập | Tuyên bố đủ điều kiện bảo hiểm hoặc biến phần đề nghị thành khoản được duyệt |
| Người bàn giao | Tạo mục hàng đợi mô phỏng từ gói đã hợp lệ | Gửi ra ngoài, chọn địa chỉ tùy ý hoặc thêm tệp không được phép |
| Bộ tiếp nhận mô phỏng | Trả trạng thái nhận kỹ thuật và mã tương quan giả lập | Ra quyết định bảo lãnh hay thực hiện giao dịch |
| Người kiểm tra nhật ký | Xem sự kiện và tham chiếu trong phạm vi được giao | Dùng nhật ký để xem lại toàn bộ nội dung hồ sơ |

**Bản chụp nội bộ** chỉ dùng danh sách trường cho phép dưới đây. Bản chụp nằm trong bộ dữ liệu học tập có kiểm soát quyền; không đẩy toàn bộ các trường này vào hàng đợi. Mục hàng đợi chỉ mang tham chiếu mờ tới bản chụp cùng các mã kiểm soát tối thiểu, như sản phẩm mẫu ở mục 7. Ví dụ danh sách trường của bản chụp:

| Nhóm | Trường được phép trong tình huống |
|---|---|
| Định danh gói | Mã gốc yêu cầu, phiên bản gói, thời điểm chốt, mã người lập giả lập |
| Chủ thể và phạm vi | Tham chiếu hồ sơ, phiên bản liên kết hồ sơ, tham chiếu lượt |
| Nguồn chi phí | Tham chiếu dự toán, phiên bản, đơn vị tiền tệ và phiên bản bảng giá giả lập |
| Dòng dịch vụ | Tham chiếu chỉ định, mã dịch vụ hư cấu, phiên bản dòng, số lượng và số tiền |
| Phân bổ dự kiến | Số tiền đề nghị bên thứ ba xem xét, số tiền dự kiến người bệnh chịu, trạng thái “chưa có quyết định” |
| Kiểm soát bàn giao | Tham chiếu căn cứ chia sẻ giả lập, hạn dùng nội bộ của gói theo bài tập, khóa chống gửi trùng |
| Truy vết | Mã sự kiện, mã tương quan và quan hệ thay thế gói cũ nếu có |

Không đưa họ tên, ngày sinh, số giấy tờ, số thẻ bảo hiểm thật, địa chỉ, số điện thoại, thông tin đăng nhập, thông tin thẻ thanh toán hoặc tệp kết quả vào gói. Trong bài tập, tham chiếu như `P-MOCK-81` chỉ trỏ tới dữ liệu được dựng sẵn và không liên kết tới con người thật.

Ở hệ thống thực, một mã khó đoán vẫn có thể truy ngược tới người bệnh. Vì vậy **mã tham chiếu không tự động làm dữ liệu trở thành vô danh**; quyền truy cập vẫn phải được kiểm tra ở mỗi thao tác đọc và bàn giao. Bài tập không cung cấp đánh giá pháp lý về căn cứ chia sẻ.

## 4. Chốt dự toán trước khi chốt yêu cầu

Yêu cầu cần ghi rõ “chi phí dự kiến của cái gì, ở phiên bản nào”, không chỉ “dự kiến bao nhiêu”.

Một dự toán giả lập cần thể hiện:

- Các dòng đang còn trong phạm vi.
- Số lượng và đơn vị của mỗi dòng.
- Đơn giá hư cấu cùng nguồn phiên bản.
- Khoản điều chỉnh dự kiến, nếu tình huống có khai báo.
- Quy tắc làm tròn nội bộ của bài tập.
- Tổng dự kiến và các phần tiền dự kiến theo từng bên.
- Thời điểm chốt và điều kiện cần lập phiên bản mới.

Trong tình huống chính, tiền được biểu diễn bằng số nguyên VND, không có khoản điều chỉnh, số lượng đều là số nguyên. Không phát sinh vấn đề làm tròn. Nếu mở rộng bài tập sang số lượng lẻ, người thiết kế phải quy định làm tròn ở cấp dòng hay cấp tổng, rồi dùng cùng một cách ở mọi màn hình và trong bản chụp.

Các kiểm tra số học:

```text
thành tiền dòng = số lượng × đơn giá giả lập
tổng dự kiến = tổng thành tiền các dòng còn hiệu lực + điều chỉnh đã khai báo
tổng dự kiến = đề nghị bên thứ ba xem xét + người bệnh dự kiến chịu
```

Đẳng thức cuối chỉ dùng vì tình huống này đã phân bổ đủ hai phần. Nếu một bài tập cho phép **phần chưa phân bổ**, phải có trường riêng và kiểm tra tổng ba phần. Không tự đưa phần chưa biết vào phần người bệnh để làm cho số học khớp.

“Đề nghị bên thứ ba xem xét” là một dữ kiện mô phỏng do đề bài cung cấp, không phải kết quả tính quyền lợi. Không suy một tỷ lệ bảo hiểm thật từ những con số này.

## 5. Luồng xử lý và các chốt kiểm tra

```mermaid
flowchart TD
    A[Chọn hồ sơ giả lập và lượt] --> B{Phạm vi và quyền hợp lệ?}
    B -- Không --> X[Dừng và ghi lỗi]
    B -- Có --> C[Chọn dòng dịch vụ và dự toán phiên bản cụ thể]
    C --> D{Nguồn còn hiệu lực và số học khớp?}
    D -- Không --> Y[Trả về nháp để xử lý nguồn]
    D -- Có --> E[Kiểm tra trường cho phép và căn cứ chia sẻ giả lập]
    E --> F{Kiểm tra đạt?}
    F -- Không --> X
    F -- Có --> G[Chốt bản chụp và khóa chống trùng]
    G --> H[Tạo mục hàng đợi hành chính mô phỏng]
    H --> I[Nhận biên nhận kỹ thuật giả lập]
    I --> J[Kết thúc phạm vi bài]
```

### 5.1. Kiểm tra trước khi cho phép bàn giao

- Hồ sơ và lượt tồn tại trong bộ dữ liệu mô phỏng; lượt thuộc đúng hồ sơ hiệu lực.
- Nếu đang có nghi vấn hồ sơ trùng, không tự gộp để vượt kiểm tra.
- Lịch hẹn trùng đã được phân định với lượt nào đang được dùng; không cộng dịch vụ chỉ vì cùng người.
- Từng chỉ định và dòng dự toán thuộc đúng lượt, không bị hủy hoặc thay thế.
- Phiên bản dự toán được xem khi lập nháp vẫn là phiên bản đang được chọn lúc chốt.
- Tổng dòng và tổng phân bổ khớp; không có giá trị âm, thiếu đơn vị hoặc thiếu phần phân bổ mà quy tắc bài không cho phép.
- Người thực hiện có quyền và tham chiếu căn cứ chia sẻ giả lập còn hợp lệ trong tình huống.
- Gói chỉ có trường được phép; không có tệp đính kèm tự do hay ghi chú chứa dữ liệu thật.
- Cùng khóa chống trùng chưa tạo một mục hàng đợi thành công trước đó.

Nếu dữ liệu thay đổi giữa lúc xem và lúc chốt, trả lỗi xung đột phiên bản. Không âm thầm cập nhật nháp sang giá mới rồi vẫn ghi rằng người lập đã kiểm tra giá cũ.

### 5.2. Chốt và xếp hàng là một hành vi có kiểm soát

Về nghiệp vụ, không được báo “đã bàn giao mô phỏng” nếu mới chỉ lưu nháp. Bản chụp và ý định xếp hàng phải được ghi nhận nhất quán, sao cho khi mô phỏng gián đoạn có thể tra lại xem đã có mục hàng đợi hay chưa.

Không cần tích hợp dịch vụ bên ngoài để kiểm thử nguyên tắc này. Có thể dùng các bản ghi trong bộ dữ liệu học tập:

- Một bản chụp bất biến cho gói đã chốt.
- Một bản ghi hàng đợi mô phỏng tham chiếu bản chụp.
- Một bản ghi sự kiện cho biết ai đã thao tác, khi nào, kết quả gì.

Nếu chưa nhận được biên nhận, trạng thái phải là “chưa rõ kết quả kỹ thuật”, không phải “bị từ chối bảo lãnh”.

## 6. Trạng thái yêu cầu và chống gửi trùng

| Trạng thái trong mô hình bài học | Ý nghĩa |
|---|---|
| NHÁP | Có thể chỉnh sửa lựa chọn trước khi chốt |
| SẴN_SÀNG_MÔ_PHỎNG | Đã qua kiểm tra trên phiên bản nguồn cụ thể |
| ĐÃ_XẾP_HÀNG_MÔ_PHỎNG | Đã có mục hàng đợi gắn với bản chụp |
| ĐÃ_NHẬN_KỸ_THUẬT_MÔ_PHỎNG | Bộ tiếp nhận giả lập đã ghi nhận mục hàng đợi |
| CẦN_ĐIỀU_CHỈNH | Có lỗi hoặc dữ liệu nguồn đã thay đổi, cần một bản nháp phù hợp |
| ĐÃ_THAY_THẾ | Gói cũ được giữ lại để truy vết nhưng không còn là bản hiện hành |

Đây là trạng thái hành chính của mô hình, không phải bộ mã chuẩn ngành và không mô tả phê duyệt của doanh nghiệp bảo hiểm.

**Quy tắc gửi lại:**

- Cùng một phiên bản gói, cùng bản chụp và cùng khóa chống trùng: tra hoặc trả lại kết quả kỹ thuật cũ, không thêm một yêu cầu nghiệp vụ thứ hai.
- Thay nội dung hoặc thay phiên bản dự toán: tạo phiên bản gói mới và khóa mới.
- Thử lại sau gián đoạn không được sửa trực tiếp bản chụp đã xếp hàng.
- Mã tương quan giúp nối các lần thử kỹ thuật; không thay cho mã gói hay phiên bản.
- “Đã thay thế” chỉ nói bản nào hiện hành trong mô hình nội bộ; không khẳng định một tổ chức bên ngoài đã hủy hay nhận bản thay thế.

## 7. Sản phẩm mẫu: bàn giao một dự toán 1.000.000 VND

### 7.1. Dữ kiện đầu vào

Tất cả mã sau là tham chiếu hư cấu, không chứa định danh người bệnh:

- Hồ sơ hiệu lực: `P-MOCK-81`, phiên bản liên kết `PL-v3`.
- Lượt đang xét: `ENC-MOCK-81`.
- Lịch hẹn `APT-MOCK-81A` đã được gắn với lượt này.
- Một lịch hẹn nghi trùng `APT-MOCK-81B` vẫn tồn tại nhưng không làm phát sinh thêm dòng dịch vụ trong yêu cầu.
- Dự toán `EST-MOCK-81/v1`, bảng giá giả lập `PRICE-MOCK-v4`.
- Tham chiếu căn cứ chia sẻ trong bộ bài tập: `SHARE-MOCK-6/v2`.
- Gói dự kiến: `GREQ-MOCK-81/v1`.

| Dòng | Tham chiếu chỉ định | Dịch vụ giả lập | Số lượng | Đơn giá VND | Thành tiền VND |
|---|---|---|---:|---:|---:|
| L1 | ORD-MOCK-A | SV-MOCK-A | 1 | 300.000 | 300.000 |
| L2 | ORD-MOCK-B | SV-MOCK-B | 2 | 250.000 | 500.000 |
| L3 | ORD-MOCK-C | SV-MOCK-C | 1 | 200.000 | 200.000 |
| **Tổng** | | | | | **1.000.000** |

Đề bài khai báo riêng hai phần tiền dự kiến:

- Đề nghị bên thứ ba xem xét: **700.000 VND**, chưa có quyết định.
- Người bệnh dự kiến chịu: **300.000 VND**, chưa phải thông báo thu hoặc khoản phải trả cuối cùng.

Kiểm tra: 300.000 + 500.000 + 200.000 = 1.000.000; 700.000 + 300.000 = 1.000.000. Không lấy 700.000 làm số tiền phải thu của bên thứ ba trong sổ công nợ.

### 7.2. Bản chụp tối thiểu minh họa

Đây là biểu diễn dữ liệu để đọc trong bài, **không phải mã gọi API hay cấu hình tích hợp**.

```json
{
  "mode": "ADMINISTRATIVE_MOCK_ONLY",
  "requestRef": "GREQ-MOCK-81",
  "requestVersion": 1,
  "personRef": "P-MOCK-81",
  "personLinkVersion": "PL-v3",
  "encounterRef": "ENC-MOCK-81",
  "estimateRef": "EST-MOCK-81",
  "estimateVersion": 1,
  "mockPriceVersion": "PRICE-MOCK-v4",
  "currency": "VND",
  "lines": [
    {"lineRef": "L1", "orderRef": "ORD-MOCK-A", "serviceCode": "SV-MOCK-A", "lineVersion": 1, "quantity": 1, "unitPrice": 300000, "amount": 300000},
    {"lineRef": "L2", "orderRef": "ORD-MOCK-B", "serviceCode": "SV-MOCK-B", "lineVersion": 1, "quantity": 2, "unitPrice": 250000, "amount": 500000},
    {"lineRef": "L3", "orderRef": "ORD-MOCK-C", "serviceCode": "SV-MOCK-C", "lineVersion": 1, "quantity": 1, "unitPrice": 200000, "amount": 200000}
  ],
  "estimatedTotal": 1000000,
  "proposedThirdPartyAmount": 700000,
  "estimatedPersonAmount": 300000,
  "allocationState": "MOCK_INPUT_NO_DECISION",
  "sharingBasisRef": "SHARE-MOCK-6/v2",
  "idempotencyKey": "MOCK-GREQ81-V1-EST81V1"
}
```

Các trường kiểm soát như người chốt và thời điểm chốt được lưu trong bản ghi kiểm toán nội bộ của bài tập. Không bổ sung tùy tiện toàn bộ hồ sơ nguồn để “phòng khi cần”. Bản chụp trên chỉ dùng đối chiếu số học và phạm vi trong môi trường học tập; nó không phải tài nguyên FHIR hay hồ sơ xin bảo lãnh thật.

**Mục hàng đợi tối thiểu:** dữ liệu bàn giao chỉ trỏ tới bản chụp, không chứa hồ sơ, dòng dịch vụ, số tiền, nội dung kết quả hoặc địa chỉ người nhận. Tất cả mã bên dưới là mã mờ hư cấu, chỉ có nghĩa trong bộ bài tập; đây vẫn chỉ là biểu diễn để đọc, không phải lệnh gửi.

```json
{
  "snapshotRef": "SNAP-MOCK-81-V1",
  "idempotencyKey": "MOCK-GREQ81-V1-EST81V1",
  "correlationRef": "CORR-MOCK-81"
}
```

Trong sổ tham chiếu nội bộ, `SNAP-MOCK-81-V1` gắn duy nhất với bản chụp bất biến `GREQ-MOCK-81/v1`. Bộ tiếp nhận giả lập chỉ được tra các bản chụp được cấp quyền trong bài tập. Mã tương quan nối các lần thử của cùng bàn giao; từng lần thử vẫn có mã sự kiện riêng trong nhật ký. Không có cổng bảo hiểm, tài khoản thanh toán hay kết nối mạng ngoài trong mô hình.

### 7.3. Kết quả kiểm thử bàn giao

1. Người lập chọn đúng hồ sơ và lượt, không chọn trực tiếp hai lịch hẹn để gom dịch vụ.
2. Người kiểm tra xác nhận dự toán v1 vẫn hiện hành và các tổng khớp.
3. Người bàn giao chốt bản chụp `GREQ-MOCK-81/v1`.
4. Hàng đợi mô phỏng tạo mục `Q-MOCK-81`.
5. Bộ tiếp nhận mô phỏng trả biên nhận `ACK-MOCK-81`, gắn với đúng gói v1.
6. Bấm lại thao tác với cùng khóa trả lại `Q-MOCK-81` và `ACK-MOCK-81`, không tạo mục thứ hai.

**Tiêu chí chấp nhận:** bản chụp có đủ ba dòng; tổng là 1.000.000 VND; không có định danh thật; chỉ có một mục hàng đợi cho cùng khóa; biên nhận gắn đúng phiên bản. Không sinh khoản thu, công nợ mới hoặc kết luận bảo lãnh.

### 7.4. Điểm phân tích thiết kế và bộ tiêu chí nghiệm thu

1. **Tách bản chụp khỏi mục hàng đợi:** giữ chi tiết tính tiền ở nơi được kiểm soát, trong khi hàng đợi chỉ mang ba tham chiếu mờ. Cách này giảm dữ liệu lan truyền mà vẫn tra được đúng nội dung đã chốt.
2. **Ràng buộc một hồ sơ hiệu lực, một lượt:** dùng quan hệ của từng chỉ định thay vì gom theo lịch hẹn. Nhờ đó lịch hẹn nghi trùng không tự nhân đôi dịch vụ.
3. **Chốt cả phiên bản và hai phép đối chiếu tổng:** kiểm tra tổng dòng và tổng phân bổ giúp phát hiện thiếu dòng hoặc sai phần dự kiến; lưu phiên bản giải thích được thay đổi sau đó. Khớp số học không chứng minh quyền lợi được duyệt.
4. **Phân biệt thử lại và thay thế:** giữ cùng khóa cho bản chụp không đổi để tránh nhân đôi; nội dung thay đổi tạo bản chụp, phiên bản gói và khóa mới để không che lấp lịch sử.
5. **Kiểm tra quyền ở thời điểm chốt:** quyền lúc lập nháp có thể hết hiệu lực. Chặn trước khi tạo mục hàng đợi và ghi sự kiện từ chối thay vì coi nháp cũ là bằng chứng đủ quyền.

| Mã | Given — điều kiện giả lập | When — thao tác | Then — đầu ra nghiệm thu |
|---|---|---|---|
| AC-01 | Đúng hồ sơ/lượt, đủ quyền; dự toán v1 còn hiệu lực; tổng dòng và phân bổ đều 1.000.000 VND | Chốt gói v1 | Có bản chụp bất biến, một mục `Q-MOCK-81` chứa ba trường mờ, biên nhận `ACK-MOCK-81` gắn gói v1; không sinh khoản phải thu |
| AC-02 | AC-01 đã đạt, nội dung và khóa không đổi | Bấm bàn giao lần nữa | Trả lại cùng mục hàng đợi và biên nhận; thêm sự kiện thử lại, không thêm yêu cầu nghiệp vụ |
| AC-03 | Nháp chọn dự toán v1, nguồn đã chuyển sang v2 trước lúc chốt | Thử bàn giao | Chặn do xung đột phiên bản; chưa tạo bản chụp bàn giao hoặc mục hàng đợi; yêu cầu đối chiếu lại, không lặng lẽ lấy giá mới |
| AC-04 | Gói chưa xếp hàng, quyền bàn giao hoặc căn cứ chia sẻ giả lập hết hiệu lực | Thử chốt | Không tạo mục hàng đợi; ghi mã lý do từ chối và người thao tác giả lập, không ghi nội dung hồ sơ vào nhật ký |
| AC-05 | Gói v1 đã nhận kỹ thuật; nguồn hủy L3 và cấp dự toán v2 với tổng 800.000 VND, hai phần 560.000 và 240.000 VND | Chốt gói thay thế sau khi kiểm tra đủ điều kiện | Giữ v1 nguyên vẹn, tạo v2 cùng khóa mới và quan hệ thay thế; đề nghị hoàn 200.000 VND vẫn chờ hoàn tất, không trừ thêm vào 800.000 VND |

Nhánh AC-05 nối tới mục 8.2; các nhánh hồ sơ trùng, kết quả điều chỉnh và thu hồi quyền được xét riêng dưới đây, không cộng dồn chúng thành một giao dịch thật.

## 8. Các nhánh ngoại lệ phải giữ được lịch sử

### 8.1. Nghi ngờ hồ sơ trùng

Nếu xuất hiện hồ sơ `P-MOCK-82` nghi trùng với `P-MOCK-81`, người lập không được tự đổi mã để gửi cho nhanh. Chuyển vấn đề tới quy trình rà soát hồ sơ trùng của bài tập, có người có quyền phê duyệt, lý do và nhật ký liên kết.

- Nếu chưa bàn giao: giữ nháp và chặn chốt cho tới khi chủ thể được xác định.
- Nếu đã bàn giao mô phỏng: giữ nguyên bản chụp v1; đánh dấu cần rà soát liên kết.
- Sau khi có quyết định gộp giả lập: lưu quan hệ mã cũ → mã hiệu lực và phiên bản liên kết mới; tạo gói thay thế nếu thông tin tham chiếu có thay đổi.
- Không xóa mã cũ, chuyển lẫn dịch vụ giữa các lượt hoặc làm mất nguồn của từng dòng.

### 8.2. Hủy dòng dịch vụ đã thu tiền giả lập

Sau biên nhận v1, tình huống giả định dòng L3 được hủy trong quy trình nguồn. Một bản ghi thu giả lập trước đó có số tiền 200.000 VND và được gắn riêng với L3. Quy trình khác đã tạo một **đề nghị hoàn tiền giả lập** 200.000 VND, chưa hoàn tất.

Lúc này dự toán mới `EST-MOCK-81/v2` bỏ L3:

| Chỉ tiêu | v1 | v2 |
|---|---:|---:|
| Tổng dự kiến VND | 1.000.000 | 800.000 |
| Đề nghị bên thứ ba xem xét VND, dữ kiện đề bài | 700.000 | 560.000 |
| Người bệnh dự kiến chịu VND, dữ kiện đề bài | 300.000 | 240.000 |

Hai phần của v2 do đề bài khai báo mới, không phải tự động tính quyền lợi hay hứa thanh toán. Kiểm tra 560.000 + 240.000 = 800.000.

Tạo `GREQ-MOCK-81/v2` tham chiếu dự toán v2 và gói bị thay thế v1. Không sửa ba dòng trong bản chụp v1 thành hai dòng.

Phải tách rõ:

- **Chi phí dự kiến còn hiệu lực:** 800.000 VND.
- **Tiền đã thu giả lập cho L3:** 200.000 VND.
- **Đề nghị hoàn giả lập:** 200.000 VND, còn chờ hoàn tất.
- **Tiền thu ròng đã ghi nhận trong nhánh này:** vẫn là 200.000 VND cho tới khi có bản ghi hoàn tất giả lập; khi hoàn tất đủ 200.000 thì thu ròng bằng 0.

Không trừ đề nghị hoàn lần nữa vào dự toán 800.000 để ra 600.000. Không ghi “đã hoàn” chỉ vì đã tạo đề nghị. Không suy phần còn phải thu của toàn lượt chỉ từ những dữ kiện này.

### 8.3. Điều chỉnh kết quả có phiên bản

Nếu dịch vụ có kết quả giả lập `RES-MOCK-A/v1` được thay bằng `RES-MOCK-A/v2`, chỉ kiểm tra ảnh hưởng tới những trường hành chính đã thực sự được phép dùng.

- Không đọc hoặc sao chép nội dung kết quả vào gói.
- Nếu gói không có tham chiếu kết quả và dự toán không đổi, không tự tạo yêu cầu tài chính mới chỉ vì kết quả có phiên bản mới.
- Nếu tham chiếu phiên bản kết quả là trường hành chính bắt buộc của một biến thể bài tập, tạo gói thay thế có liên kết phiên bản cũ và mới theo quy tắc đã công bố; không sửa lịch sử.
- Không suy tăng, giảm quyền lợi hoặc kết luận chuyên môn từ việc kết quả được điều chỉnh.

### 8.4. Thu hồi quyền trước lúc bàn giao

Một bản nháp đã được kiểm tra hôm trước không có nghĩa người bàn giao còn quyền hôm nay. Nếu quyền thao tác hoặc tham chiếu căn cứ chia sẻ giả lập đã hết hiệu lực trước chốt, chặn xếp hàng. Nếu đã xếp hàng mô phỏng, ghi sự kiện và thực hiện quy trình xử lý nội bộ giả lập; không xóa nhật ký và không khẳng định có thể thu hồi dữ liệu khỏi một bên ngoài.

## 9. Truy vết cần trả lời được câu hỏi nào?

Nhật ký không cần lưu lại mọi dữ liệu nguồn. Nó cần đủ để nối chuỗi:

```text
hồ sơ + phiên bản liên kết
  → lượt
  → chỉ định + phiên bản dòng
  → dự toán + phiên bản
  → bản chụp yêu cầu + phiên bản
  → mục hàng đợi mô phỏng
  → lần thử và biên nhận kỹ thuật
```

Mỗi sự kiện ghi mã người thao tác giả lập, vai trò, thời điểm mô phỏng, hành động, kết quả, lý do có cấu trúc và các tham chiếu liên quan. Không dùng ghi chú tự do để chép tên người bệnh, thông tin bảo hiểm hoặc nội dung kết quả.

Các câu hỏi đối soát quan trọng:

- Vì sao gói v1 có L3 nhưng gói v2 không có?
- Gói v2 dùng dự toán nào và hai phần tiền dự kiến đến từ dữ kiện nào?
- Hai lần bấm tạo ra một mục hàng đợi hay hai mục?
- Biên nhận thuộc gói nào, không chỉ thuộc hồ sơ nào?
- Ai đã xác nhận liên kết hồ sơ sau quy trình gộp giả lập?
- Đề nghị hoàn tiền đã hoàn tất hay vẫn chỉ là một đề nghị?

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục trong mô hình |
|---|---|---|
| Gửi cả hồ sơ vì “có thể cần” | Vượt phạm vi truy cập và tăng dữ liệu không cần thiết | Dùng danh sách trường cho phép và tham chiếu hư cấu |
| Chỉ lưu tổng tiền | Không giải thích được dòng nào bị hủy hoặc thay giá | Lưu bản chụp từng dòng cùng phiên bản dự toán |
| Xem biên nhận kỹ thuật như phê duyệt | Thông báo sai cho người bệnh, ghi nhận tài chính không có căn cứ | Tách trạng thái kỹ thuật khỏi quyết định và khoản tiền |
| Cộng dịch vụ từ mọi lịch hẹn cùng hồ sơ | Gửi trùng hoặc sai lượt | Kiểm tra liên kết theo lượt và chỉ định |
| Gửi lại bằng mã mới sau khi chờ lâu | Tạo hai yêu cầu cho cùng nội dung | Tra cứu bằng khóa chống trùng rồi thử lại đúng phiên bản |
| Sửa trực tiếp bản chụp đã xếp hàng | Mất bằng chứng nội dung đã bàn giao | Tạo phiên bản thay thế, giữ quan hệ trước/sau |
| Trừ khoản hoàn vào cả dự toán lẫn tiền thu | Sai tổng dự kiến hoặc ghi giảm hai lần | Tách sổ dự toán và luồng thu/hoàn giả lập |
| Tự coi phần chưa biết là người bệnh chịu | Che khuất sự chưa chắc chắn | Chặn hoặc khai báo phần chưa phân bổ theo quy tắc bài |

## 11. Bài thực hành

### Bài 1: Xác định gói hợp lệ

Bộ dữ liệu mới có hồ sơ `P-MOCK-90`, lượt `ENC-MOCK-90`, dự toán `EST-MOCK-90/v3`. Dòng A có 2 đơn vị × 150.000 VND; dòng B có 1 đơn vị × 450.000 VND. Tổng dự kiến là 750.000 VND. Đề bài khai báo đề nghị bên thứ ba xem xét 500.000 VND và người bệnh dự kiến chịu 250.000 VND.

Có thêm dòng C 100.000 VND thuộc lượt `ENC-MOCK-91` của cùng hồ sơ. Hãy nêu gói được chứa những dòng nào, các tổng cần kiểm tra và lý do không thêm dòng C.

### Bài 2: Xung đột phiên bản và gửi lại

Nháp của gói `GREQ-MOCK-90/v1` đang chọn dự toán v3. Ngay trước chốt, dữ liệu nguồn chuyển sang v4. Người dùng bấm bàn giao hai lần, nhưng chưa có mục hàng đợi nào được tạo.

Hãy chỉ ra phải dừng ở chốt kiểm tra nào, vì sao không được tự cập nhật giá và trường hợp nào mới được tái sử dụng khóa chống trùng.

### Bài 3: Đọc đúng trạng thái tiền

Một dòng dịch vụ giả lập bị hủy. Dự toán còn hiệu lực là 600.000 VND. Dòng bị hủy đã thu giả lập 120.000 VND, đề nghị hoàn 120.000 VND đã lập nhưng chưa hoàn tất. Tổng các phần tiền dự kiến trong dự toán mới đã bằng 600.000 VND.

Hãy nêu tổng dự kiến cần dùng trong gói mới, tiền thu ròng đã ghi nhận riêng cho dòng bị hủy và thông tin còn thiếu trước khi được ghi “đã hoàn”.

### Bài 4: Thiết kế kiểm tra quyền và dữ liệu bàn giao

Tình huống độc lập có bản nháp `GREQ-MOCK-97/v1` cho `P-MOCK-97`, lượt `ENC-MOCK-97`, dự toán `EST-MOCK-97/v1` còn hiệu lực. Một dòng có 1 × 420.000 VND; đề bài khai báo bên thứ ba dự kiến 300.000 VND và người bệnh dự kiến 120.000 VND. Không có hồ sơ trùng hay khoản thu. Bản chụp đã chuẩn bị có mã `SNAP-MOCK-97-V1`, khóa dự kiến `MOCK-GREQ97-V1`, mã tương quan `CORR-MOCK-97`.

Xét **ba lần thử độc lập**, không kế thừa kết quả của nhau: (a) `U-MOCK-97` chỉ có quyền lập nháp, không có quyền bàn giao; (b) `V-MOCK-97` có quyền bàn giao nhưng tham chiếu căn cứ chia sẻ giả lập đã hết hiệu lực trước chốt; (c) `V-MOCK-97` có quyền và tham chiếu căn cứ chia sẻ còn hiệu lực, mọi kiểm tra khác đều đạt. Chưa lần nào có mục hàng đợi.

Hãy lập ba dòng Given–When–Then nêu cho phép hay chặn, số mục hàng đợi sau mỗi lần thử và sự kiện kiểm toán cần có. Với lần (c), viết biểu diễn mục hàng đợi đúng ba trường mờ của mô hình; chỉ ra vì sao không chép dòng 420.000 VND vào đó. Không thực hiện gửi hay gọi hệ thống nào.

<details>
<summary>Gợi ý tự đối chiếu bài thực hành</summary>

- **Bài 1:** Chỉ gồm A và B, đều thuộc lượt 90. Kiểm tra 2 × 150.000 + 450.000 = 750.000 và 500.000 + 250.000 = 750.000. C không được thêm chỉ vì cùng hồ sơ; nó thuộc lượt khác.
- **Bài 2:** Chặn tại kiểm tra phiên bản nguồn trước chốt. Nháp chưa được người có quyền đối chiếu với v4 nên không thể tự cập nhật rồi coi là đã xác nhận. Vì chưa có mục hàng đợi, cả hai lần bấm không được tạo mục nào khi xung đột chưa xử lý. Khóa chỉ tái sử dụng cho cùng bản chụp, cùng phiên bản đã xác định; nội dung thay đổi phải dùng gói/khóa mới theo quy tắc của mô hình.
- **Bài 3:** Gói mới dùng 600.000 VND, không trừ thêm 120.000. Tiền thu ròng đã ghi nhận riêng dòng hủy vẫn là 120.000 VND. Cần bản ghi hoàn tất hoàn tiền giả lập gắn đúng giao dịch và số tiền trước khi ghi “đã hoàn”; đề nghị hoàn chưa phải kết quả hoàn.
- **Bài 4:** Kiểm tra 1 × 420.000 = 420.000 và 300.000 + 120.000 = 420.000 chỉ xác nhận số học, không bỏ qua kiểm tra quyền. Given (a) chỉ có quyền nháp, When chốt, Then chặn và có 0 mục hàng đợi; ghi sự kiện từ chối do thiếu quyền bàn giao. Given (b) căn cứ chia sẻ hết hiệu lực, When chốt, Then chặn và có 0 mục; ghi lý do hết hiệu lực. Given (c) đủ quyền, nguồn và căn cứ hợp lệ, When chốt, Then tạo đúng 1 mục, lưu sự kiện chốt/xếp hàng và nhận kỹ thuật nếu bộ tiếp nhận giả lập đã xác nhận. Nhật ký chỉ chứa mã tác nhân, vai trò, thời điểm mô phỏng, hành động, kết quả, mã lý do và tham chiếu. Mục hàng đợi (c) như sau; chi tiết 420.000 VND ở bản chụp được cấp quyền, không cần lan sang hàng đợi:

```json
{
  "snapshotRef": "SNAP-MOCK-97-V1",
  "idempotencyKey": "MOCK-GREQ97-V1",
  "correlationRef": "CORR-MOCK-97"
}
```

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao có hai lịch hẹn cho một hồ sơ không có nghĩa gói phải chứa hai bộ dịch vụ?
2. Biên nhận kỹ thuật chứng minh điều gì, và có thể dùng nó để chốt phần tiền người bệnh chịu không?
3. Mã gói/phiên bản, khóa chống trùng và mã tương quan đảm nhiệm ba vai trò khác nhau nào?
4. Hai dự toán cùng tổng tiền có đủ để kết luận hai bản chụp giống nhau không? Vì sao?
5. Tại sao dùng mã mờ trong một hệ thống thật vẫn cần kiểm tra quyền và giới hạn trường?
6. Kết quả được sửa từ v1 sang v2 nhưng gói không dùng tham chiếu kết quả và dự toán không đổi: có tự tạo gói tài chính mới không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lịch hẹn chỉ là kế hoạch; gói bám một lượt đã xác định và các chỉ định thuộc lượt đó. Gom theo số lịch hẹn sẽ có nguy cơ nhân đôi hoặc lẫn dịch vụ giữa các lượt.
2. Biên nhận chỉ xác nhận bộ tiếp nhận mô phỏng đã ghi nhận đúng gói/phiên bản. Nó không phải quyết định bảo lãnh, nên không được biến phần tiền dự kiến thành trách nhiệm chi trả cuối cùng.
3. Mã gói và phiên bản xác định tài liệu nghiệp vụ cụ thể; khóa chống trùng ngăn tạo thêm mục cho cùng bản chụp; mã tương quan nối các lần thử kỹ thuật. Một mã không thay thế đầy đủ hai chức năng còn lại.
4. Không. Danh sách dòng, số lượng, phiên bản giá hoặc phân bổ có thể đổi nhưng tổng trùng nhau. Phải đối chiếu nội dung và phiên bản, không chỉ một con số.
5. Mã vẫn có thể nối ngược về một người khi có quyền tra cứu hoặc dữ liệu liên kết. Giới hạn trường và kiểm tra quyền giúp không mở rộng phạm vi chỉ vì định danh không đọc được trực tiếp.
6. Không tự tạo gói mới trong điều kiện này vì dữ liệu hành chính của gói không thay đổi. Giữ lịch sử sửa kết quả tại quy trình nguồn; không đọc nội dung hay suy quyền lợi từ lần sửa. Nếu biến thể bài bắt buộc tham chiếu phiên bản kết quả thì mới xử lý theo quy tắc thay thế đã công bố.

</details>

## 13. Checklist nghiệm thu

- [ ] Xác nhận toàn bộ dữ liệu là hư cấu; không có địa chỉ người nhận, cấu hình cổng, thao tác gửi ra ngoài hay thanh toán thật.
- [ ] Gói chỉ bám một hồ sơ hiệu lực và một lượt; kiểm tra từng chỉ định thuộc đúng lượt thay vì gom theo lịch hẹn.
- [ ] Lưu phiên bản liên kết hồ sơ, dự toán, bảng giá và từng dòng cần đối chiếu; chặn khi nguồn đổi trước chốt.
- [ ] Đối chiếu tổng dòng và tổng các phần dự kiến đúng đơn vị; khai báo rõ phần chưa phân bổ nếu biến thể cho phép, không tự đẩy sang người bệnh.
- [ ] Giữ chi tiết trong bản chụp nội bộ được kiểm soát; mục hàng đợi chỉ có `snapshotRef`, `idempotencyKey`, `correlationRef` hư cấu.
- [ ] Kiểm tra quyền và căn cứ chia sẻ giả lập còn hiệu lực tại lúc chốt; thử thiếu quyền cho kết quả không tạo mục hàng đợi.
- [ ] Thử lại cùng bản chụp/khóa chỉ trả một mục hàng đợi; thay nội dung thì dùng phiên bản, bản chụp và khóa mới.
- [ ] Gắn biên nhận đúng gói/phiên bản; thiếu biên nhận phải là chưa rõ kết quả kỹ thuật, không gắn nhãn từ chối hoặc được bảo lãnh.
- [ ] Nhánh hồ sơ nghi trùng chặn chốt hoặc giữ nguyên bản chụp đã chốt; quyết định gộp giả lập có người phê duyệt, lý do, liên kết cũ–mới và nhật ký.
- [ ] Nhánh hủy L3 giữ v1, lập v2 800.000 VND; đề nghị hoàn 200.000 VND không làm giảm thu ròng trước khi có bản ghi hoàn tất.
- [ ] Nhánh sửa kết quả giữ quan hệ phiên bản tại nguồn, không sao chép nội dung hoặc tự thay phần tiền khi dữ liệu hành chính không đổi.
- [ ] Nhật ký trả lời được ai, vai trò nào, hành động gì, kết quả nào và gói/phiên bản nào mà không chứa nội dung hồ sơ; đọc được cả các nhánh bị chặn.

## 14. Tóm tắt

Một gói yêu cầu tốt không phải gói có nhiều thông tin nhất. Đó là gói **đúng chủ thể, đúng lượt, đúng dòng dịch vụ, đúng phiên bản dự toán và đủ dữ liệu tối thiểu**. Việc bàn giao mô phỏng phải có kiểm tra quyền, kiểm tra số học, chống gửi trùng và biên nhận gắn với bản chụp cụ thể.

Đừng biến con số dự kiến thành nghĩa vụ cuối cùng, biên nhận kỹ thuật thành phê duyệt hoặc đề nghị hoàn thành tiền đã hoàn. Giữ tách biệt các đối tượng và bảo toàn quan hệ phiên bản là điều giúp bộ phận tiếp theo hiểu chính xác mình đang tiếp nhận điều gì.

## 15. Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu khái niệm và ranh giới dữ liệu; mô hình bài học không triển khai giao dịch bảo hiểm, không ánh xạ đầy đủ một hồ sơ FHIR và không thay thế quy định áp dụng tại cơ sở.

1. [HL7 FHIR R4 — Claim, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/claim.html): Tra sự phân biệt mục đích `claim`, `preauthorization`, `predetermination` và quan hệ yêu cầu–phản hồi; không đồng nhất mục hàng đợi nội bộ với yêu cầu gửi bên chi trả.
2. [HL7 FHIR R4 — CoverageEligibilityRequest](https://hl7.org/fhir/R4/coverageeligibilityrequest.html): Tra ranh giới giữa xác minh hiệu lực/quyền lợi và yêu cầu xét các dịch vụ. Bài này không thực hiện cả việc xác minh lẫn xin quyết định thật.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cấu trúc sự kiện, tác nhân, hành động, thời điểm và kết quả phục vụ kiểm toán quyền/truy cập, thay vì coi nhật ký là bản sao toàn bộ hồ sơ.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cách liên kết hoạt động, tác nhân và nguồn tạo/sửa một phiên bản; dùng để đối chiếu yêu cầu truy nguồn dự toán và giữ liên kết bản chụp trước–sau.
