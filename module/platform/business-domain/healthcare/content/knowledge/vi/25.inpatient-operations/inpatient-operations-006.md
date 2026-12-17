# Bàn giao chỉ định, kết quả và thuốc còn chờ khi chuyển khoa

> **Trọng tâm bài học:** Thiết kế gói metadata hành chính để từng đầu việc đang chờ giữ đúng định danh, phiên bản và chủ theo dõi trong suốt quá trình gửi–nhận. **Nguyên tắc cốt lõi:** Chỉ ACK nghiệp vụ hợp lệ cho đúng dòng và phiên bản mới làm đổi chủ theo dõi; ACK kỹ thuật, việc mở danh sách hoặc việc đổi khoa không thay thế bằng chứng đó. Khi có bản thay thế hay gửi lại, phải bảo toàn lịch sử, trách nhiệm liên tục và sổ tài chính độc lập.

## Mục tiêu học tập

- Phân biệt hồ sơ, lịch hẹn, đợt nội trú, đối tượng nguồn và công việc theo dõi bằng khóa cùng vòng đời riêng.
- Thiết kế danh mục bàn giao có phiên bản và bằng chứng ACK từng dòng, bảo đảm mỗi dòng luôn có một chủ theo dõi chính.
- Kiểm chứng việc kế thừa ACK cho dòng không đổi, từ chối ACK cũ và chống xử lý lặp khi gửi lại.
- Đặc tả nhánh ngoại lệ khi thiếu quyền, nguồn chưa xác nhận hoặc định danh đang tranh chấp mà không mở payload niêm kín.
- Đối soát phần phí, tiền đang giữ và nghĩa vụ hoàn của từng bên mà không suy ra từ trạng thái bàn giao.

## 1. Phạm vi: bàn giao việc theo dõi, không suy diễn quyết định chuyên môn

Trong vận hành nội trú, thay đổi khoa quản lý không làm mọi công việc đang chờ tự biến mất. Một thông điệp về chỉ định có thể chưa được hệ thống đích tiếp nhận; một tham chiếu kết quả có thể vừa có phiên bản thay thế; một đầu việc liên quan thuốc có thể vẫn đang chờ bộ phận phụ trách xác nhận về mặt hành chính. Nếu chỉ đổi mã khoa trên màn hình, các đầu việc này dễ rơi vào tình trạng bên gửi tưởng đã giao, bên nhận chưa biết mình phải theo dõi.

Bài học tập trung vào câu hỏi nghiệp vụ: **đối tượng nào đang chờ, phiên bản nào được bàn giao, ai xác nhận và đơn vị nào đang chịu trách nhiệm theo dõi hành chính?** Không học lại kỹ thuật BA tổng quát đã có trong BUSINESS_ANALYSIS.

> Tất cả mã, khoa, vai trò, số tiền và tình huống dưới đây đều giả lập. Đây là mô hình phân tích phiên bản, xác nhận tiếp nhận và trách nhiệm theo dõi hành chính; không phải hướng dẫn chuyển khoa thực tế. Nội dung chỉ định, kết quả và thuốc được niêm kín, không xuất hiện trong bộ dữ liệu. Không có tiêu chí ưu tiên chuyên môn, hướng dẫn chăm sóc, chẩn đoán, điều trị, tên thuốc, liều lượng hoặc cách dùng. Xác nhận trong bài không cho phép thực hiện một hành vi chuyên môn.

Trong mô hình này, “chủ theo dõi” là một vai trò được giao quản lý trạng thái, nhắc việc và đối soát thông tin của đầu việc. Khái niệm đó **không đại diện cho trách nhiệm chuyên môn hoặc trách nhiệm pháp lý của người hành nghề**. Những trách nhiệm ấy thuộc quy trình và thẩm quyền riêng, ngoài phạm vi bài học.

## 2. Phân biệt các đối tượng trước khi thiết kế bàn giao

Không thể suy ra toàn bộ chuỗi công việc từ một mã người bệnh hoặc một dòng “đã chuyển khoa”. Các đối tượng có vòng đời và khóa riêng:

| Đối tượng | Vai trò trong phân tích vận hành | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh | Liên kết định danh hành chính qua nhiều lần tương tác | Lịch hẹn, đợt nội trú hoặc gói bàn giao |
| Lịch hẹn | Cam kết về một lịch làm việc dự kiến | Bằng chứng đã có lượt khám hoặc đã thực hiện dịch vụ |
| Lượt khám/đợt nội trú | Ngữ cảnh nghiệp vụ mà đầu việc tham chiếu đến | Từng chỉ định, từng kết quả hoặc từng khoản thu |
| Chỉ định | Đối tượng nguồn có định danh và phiên bản do hệ thống có thẩm quyền quản lý | Công việc theo dõi việc gửi/nhận chỉ định |
| Kết quả | Đối tượng có định danh, phiên bản và quan hệ thay thế | Một thông báo “có kết quả” hoặc bản sao trên màn hình |
| Đầu việc hành chính liên quan thuốc | Dòng theo dõi với tham chiếu niêm kín và đơn vị xử lý xác định | Nội dung thuốc hoặc xác nhận đã cấp phát/đã sử dụng |
| Gói bàn giao | Ảnh chụp danh sách đầu việc tại một mốc, có phiên bản | Bản sao đầy đủ hồ sơ hoặc quyết định chuyển khoa |
| Chứng từ tài chính | Ghi nhận phí, thu, điều chỉnh và hoàn trả | Trạng thái tiếp nhận đầu việc hoặc khoa đang theo dõi |

Trong ví dụ, một đợt giả lập giữ mã `DEMO-ENC-25` khi thay đổi đơn vị theo dõi từ `DEMO-KHOA-A` sang `DEMO-KHOA-B`. Đây là giả định của mô hình học tập, không phải quy tắc chung cho mọi cơ sở. Nếu hệ thống thực tế tạo một lượt tiếp nhận mới, BA phải mô tả quan hệ lượt nguồn–lượt đích và quy tắc đối soát, không tự chép toàn bộ đối tượng thành bản mới.

Đặc biệt, một việc theo dõi có thể hoàn tất trong khi đối tượng nguồn còn đang chờ, hoặc ngược lại. Ví dụ, việc “xác nhận đã nhận tham chiếu” hoàn tất không có nghĩa dịch vụ tương ứng đã hoàn thành. Hai loại trạng thái cần được lưu và hiển thị độc lập.

## 3. Kiểm kê cái gì còn chờ?

Danh sách bàn giao không nên được dựng bằng cách lấy mọi dòng chưa mang chữ “xong”. Trước hết cần xác định nguồn trạng thái có thẩm quyền và ý nghĩa của từng hàng đợi.

### 3.1. Ba nhóm theo dõi hành chính

| Nhóm giả lập | Đơn vị nguồn cung cấp trạng thái | Nội dung tối thiểu trong bàn giao | Điều không được suy ra |
|---|---|---|---|
| `ORDER_LINK` | Hệ thống quản lý đối tượng chỉ định | Mã tham chiếu niêm kín, phiên bản, trạng thái liên kết/giao nhận | Chưa ACK đồng nghĩa cần tạo chỉ định mới |
| `RESULT_LINK` | Hệ thống quản lý phiên bản kết quả | Mã tham chiếu niêm kín, phiên bản hiện hành, quan hệ thay thế nếu có | Đã gửi thông báo đồng nghĩa người có thẩm quyền đã xem nội dung |
| `PHARMACY_ADMIN` | Hàng đợi hành chính của bộ phận phụ trách | Mã việc niêm kín, phiên bản, đơn vị thực hiện và chủ theo dõi | Khoa nhận được phép cấp phát hoặc sử dụng thuốc |

Chỉ kiểm kê metadata hành chính được phép dùng. Trạng thái chuyên môn và nội dung bên trong không được giải mã để xếp thứ tự, quyết định xử lý hoặc tự động đóng việc trong bài này.

### 3.2. Tách ba vai trò thường bị gộp

- **Đơn vị quản lý đối tượng nguồn:** phát hành phiên bản hợp lệ, thông báo thay đổi và lưu quan hệ phiên bản.
- **Đơn vị thực hiện đầu việc gốc:** phụ trách công việc thuộc phạm vi được giao của chính họ. Việc thay đổi khoa theo dõi không tự thay đổi đơn vị này.
- **Chủ theo dõi hành chính:** theo dõi giao nhận, tình trạng chờ, sai lệch và việc có người nhận trách nhiệm quản lý trạng thái.

Một hàng `PHARMACY_ADMIN` có thể vẫn do `DEMO-DON-VI-P` thực hiện, còn chủ theo dõi thay từ vai trò của khoa A sang vai trò của khoa B. Không tạo hàng xử lý mới cho đơn vị P chỉ vì đổi chủ theo dõi. Nếu cần thay đổi đơn vị thực hiện, đó là một nghiệp vụ được phê duyệt riêng, không suy ra từ ACK của gói.

### 3.3. Lập danh sách bằng đối soát có mốc

Tại mốc kiểm kê giả lập, mỗi nguồn trả danh sách cùng mã phiên bản hoặc dấu mốc đọc của nguồn đó. Gói lưu các mốc này để giải thích “danh sách được chụp dựa trên dữ liệu nào”. Một dấu thời gian của máy gửi, đứng riêng, không chứng minh ba nguồn đã được đọc nhất quán.

Nếu không lấy được trạng thái từ một nguồn, đánh dấu `SOURCE_UNCONFIRMED` cho phạm vi đó. Không diễn giải lỗi kết nối thành “không có việc chờ”, không phát hành danh sách như thể đã kiểm kê đầy đủ. Quy trình xử lý ngoại lệ hành chính phải có người được giao theo dõi sai lệch này.

## 4. Gói bàn giao cần mang những dữ liệu nào?

Gói chỉ chứa các tham chiếu và bằng chứng cần cho xác nhận. Không gửi toàn bộ hồ sơ, nội dung kết quả, dữ liệu thuốc hoặc bản đính kèm chuyên môn qua kênh bàn giao hành chính.

### 4.1. Dữ liệu ở cấp gói

| Trường | Ý nghĩa | Quy tắc minh họa |
|---|---|---|
| `handover_ref` | Mã gói giả lập ổn định qua các lần sửa | Không đổi khi chỉ tăng phiên bản |
| `handover_version` | Phiên bản ảnh chụp danh sách | Phiên bản đã phát hành không bị ghi đè |
| `encounter_ref` | Mã đợt giả lập | Kiểm tra liên kết với mọi dòng |
| `source_unit`, `target_unit` | Đơn vị theo dõi nguồn và đích | Phải khớp phạm vi người xác nhận |
| `source_watermarks` | Mốc đọc của các nguồn | Dùng khi tìm thay đổi sau ảnh chụp |
| `item_manifest` | Danh mục dòng và phiên bản được gửi | Có tổng số theo từng nhóm để đối soát |
| `prepared_by`, `prepared_at` | Vai trò lập và thời điểm ghi nhận | Không thay cho bằng chứng người nhận |
| `lifecycle_state` | Trạng thái gói hành chính | Không dùng làm trạng thái chuyên môn |

### 4.2. Dữ liệu ở cấp dòng

Mỗi dòng cần có `item_ref`, `item_version`, `kind`, `sealed_object_ref`, `source_system`, `administrative_state`, `performing_unit`, `tracking_owner` và trạng thái ACK. Khi bị từ chối hoặc cần đối soát, lưu mã lý do hành chính, người ghi nhận và phiên bản liên quan.

Ví dụ một cấu trúc học tập, không phải thông điệp tích hợp dùng trực tiếp:

```json
{
  "simulation_only": true,
  "handover_ref": "DEMO-HO-25",
  "handover_version": 3,
  "encounter_ref": "DEMO-ENC-25",
  "source_unit": "DEMO-KHOA-A",
  "target_unit": "DEMO-KHOA-B",
  "item": {
    "item_ref": "DEMO-W-03",
    "item_version": 2,
    "kind": "PHARMACY_ADMIN",
    "sealed_object_ref": "DEMO-SEALED-P03",
    "administrative_state": "WAITING_SOURCE_ACK",
    "performing_unit": "DEMO-DON-VI-P",
    "tracking_owner": "DEMO-ROLE-A",
    "handover_ack": "PENDING"
  }
}
```

`WAITING_SOURCE_ACK` chỉ có nghĩa hệ thống chưa có xác nhận hành chính theo định nghĩa tình huống. Nó không mô tả tình trạng thuốc ngoài đời. `sealed_object_ref` chỉ là mã mù trong bộ dữ liệu giả lập, không phải đường dẫn mở hồ sơ thật.

## 5. Hai loại ACK và ranh giới đổi chủ theo dõi

**ACK kỹ thuật** xác nhận thông điệp đã đến một điểm nhận kỹ thuật. **ACK nghiệp vụ hành chính** xác nhận một vai trò hợp lệ đã nhận quản lý theo dõi một dòng xác định, thuộc gói và phiên bản xác định. Một hệ thống gửi thành công không thể tự ký thay khoa nhận.

### 5.1. Điều kiện để ACK có giá trị

Trong thiết kế minh họa, ACK được chấp nhận khi đồng thời thỏa mãn:

1. Đúng mã gói, phiên bản gói, mã dòng và phiên bản dòng đã phát hành hiện hành cho yêu cầu đó.
2. Đúng đơn vị đích, đúng vai trò đang có quyền tiếp nhận tại thời điểm xác nhận.
3. Liên kết đợt giả lập còn hợp lệ; không có tranh chấp định danh chưa giải quyết.
4. Dòng chưa bị một cập nhật nguồn mới làm thay đổi nội dung hành chính cần xác nhận.
5. Yêu cầu không trùng một thao tác đã ghi nhận thành công; nếu là gửi lại thì trả về kết quả cũ theo quy tắc chống lặp.

Bằng chứng ACK phải cho biết **ai nhận cái gì ở phiên bản nào**, không chỉ lưu `acknowledged: true`.

### 5.2. Đổi chủ là một giao dịch theo dòng

Trước khi có ACK nghiệp vụ hợp lệ, chủ theo dõi hiện tại tiếp tục xuất hiện trên dòng. Khi ACK thành công, hệ thống ghi cùng một ranh giới giao dịch:

- Bằng chứng ACK của người nhận.
- Phiên bản dòng đã được nhận.
- Chủ theo dõi mới và thời điểm hiệu lực hành chính.
- Sự kiện kiểm toán liên quan.

Nếu thao tác thất bại, không được chỉ ghi một nửa như “đã ACK nhưng chưa gán chủ”. Một dòng không được có hai chủ theo dõi chính cùng hiệu lực, cũng không bị bỏ trống chủ trong khoảng giữa gửi và nhận. Nhiều bên có thể cùng có quyền xem hoặc phối hợp; điều đó không đồng nghĩa có nhiều chủ chính.

Các quy tắc trên chỉ phân định theo dõi hành chính trong mô hình, không chuyển giao trách nhiệm chuyên môn bằng một nút bấm.

### 5.3. Chấp nhận từng phần phải thể hiện đúng

Một gói ba dòng có thể có hai dòng được nhận, một dòng còn tranh chấp. Nếu cho phép nhận từng phần, màn hình phải hiển thị từng chủ theo dõi và trạng thái gói `PARTIALLY_ACKED`. Không đánh dấu cả gói `ACKED` bằng một hộp kiểm chung.

Nếu cơ sở chọn mô hình nhận toàn gói, đó là một lựa chọn nghiệp vụ khác: toàn bộ dòng vẫn giữ chủ cũ cho tới khi giao dịch nhận cả gói thành công. Không trộn hai mô hình trong cùng một quy trình mà không nói rõ.

Bài này dùng mô hình **nhận từng dòng**. Trạng thái tổng hợp được tính từ các dòng hiện hành, không được sửa trực tiếp để che một dòng còn chờ.

```mermaid
stateDiagram-v2
    [*] --> PREPARED: Lập ảnh chụp giả lập
    PREPARED --> PUBLISHED: Phát hành phiên bản
    PUBLISHED --> PARTIALLY_ACKED: Một phần dòng có ACK hợp lệ
    PUBLISHED --> ACKED: Tất cả dòng có ACK hợp lệ
    PARTIALLY_ACKED --> ACKED: Nhận các dòng hiện hành còn lại
    PUBLISHED --> SUPERSEDED: Phát hành phiên bản thay thế
    PARTIALLY_ACKED --> SUPERSEDED: Phát hành phiên bản thay thế
    ACKED --> [*]
    SUPERSEDED --> [*]
```

Sơ đồ chỉ mô tả trạng thái gói hành chính. Nếu có thay đổi mới sau `ACKED`, tạo lượt đối soát bổ sung có liên kết với gói cũ; không sửa lịch sử gói đã hoàn tất.

## 6. Không làm mất việc khi dữ liệu thay đổi giữa gửi và nhận

### 6.1. Kết quả có phiên bản thay thế

Giả sử dòng kết quả đang tham chiếu `DEMO-R02/v1`, sau đó nguồn có thẩm quyền công bố metadata của `v2` thay thế `v1`. Hệ thống bàn giao không mở nội dung để so sánh hoặc đánh giá khác biệt chuyên môn. Nó chỉ cần:

- Ghi quan hệ `v2 replaces v1` theo thông tin nguồn đã xác thực.
- Giữ nguyên bằng chứng lần gửi và ACK cũ nếu đã có.
- Tạo mục đối soát cho phiên bản mới và người chịu trách nhiệm theo dõi mục đó.
- Không dùng ACK cho `v1` để tuyên bố đã nhận `v2`.
- Không xóa phiên bản cũ hoặc thay mã tham chiếu một cách âm thầm.

Bằng chứng nhận phiên bản cũ vẫn là sự kiện lịch sử có giá trị giải thích. Nó không phải bằng chứng đã nhận phiên bản hiện hành.

### 6.2. Thay đổi gói trong lúc có ACK từng phần

Khi phát hành gói phiên bản mới:

- Dòng thay đổi cần một xác nhận phù hợp với phiên bản mới.
- Dòng đã ACK và không đổi không bị trả chủ về nguồn. Bằng chứng ACK trước đó được liên kết như bằng chứng kế thừa, ghi rõ gói gốc và phiên bản dòng.
- Dòng chưa ACK không được tự chuyển sang “đã nhận” chỉ vì có gói mới.
- Dòng không còn nằm trong danh mục phải có lý do và sự kiện đối soát; “biến mất khỏi màn hình” không phải bằng chứng đã xử lý.

Như vậy, tăng phiên bản gói không có nghĩa thu hồi mọi trách nhiệm đã được nhận. Nó chỉ làm rõ tập metadata nào cần được xác nhận bổ sung.

### 6.3. Gửi lại và thông điệp đến sai thứ tự

Cần phân biệt `event_ref` dùng chống xử lý lặp với phiên bản đối tượng dùng kiểm tra tính hiện hành. Cùng một sự kiện gửi lại không tạo thêm ACK hoặc đổi chủ lần thứ hai. Một sự kiện mới nhưng tham chiếu phiên bản cũ cũng không được vượt qua kiểm tra phiên bản chỉ vì có mã sự kiện mới.

Nếu một yêu cầu ACK chưa từng được ghi nhận thành công trỏ đến phiên bản cũ sau khi bản thay thế đã phát hành, hệ thống ghi nhận việc từ chối về mặt hành chính với lý do `STALE_VERSION`; giữ người theo dõi hiện tại và yêu cầu đối soát phiên bản. Không quay ngược dữ liệu cho khớp thông điệp đến muộn. Riêng việc gửi lại đúng yêu cầu đã thành công chỉ trả kết quả lịch sử, không ghi một lần nhận mới và không làm ACK cũ có hiệu lực cho phiên bản thay thế.

Nếu hệ thống đích chưa sẵn sàng hoặc người nhận chưa có quyền, đưa dòng vào hàng đợi ngoại lệ của đầu mối điều phối hành chính được chỉ định. Theo dõi thời gian chờ để quản lý tồn đọng, không dùng bài này để xác định mức độ ưu tiên lâm sàng.

## 7. Sản phẩm mẫu: ba dòng chờ và một ACK cũ

### 7.1. Dữ kiện đủ để đối soát

Trong môi trường mô phỏng, gói `DEMO-HO-25/v3` liên kết đợt `DEMO-ENC-25`, từ khoa A đến khoa B. Không có người bệnh thật hoặc thao tác chuyển khoa thật.

| Dòng | Loại | Phiên bản dòng tại gói v3 | Đơn vị thực hiện gốc | Chủ theo dõi ban đầu | Trạng thái hành chính |
|---|---|---:|---|---|---|
| `DEMO-W-01` | `ORDER_LINK` | 1 | `DEMO-DON-VI-S` | `DEMO-ROLE-A` | Chờ xác nhận liên kết ở nguồn đích |
| `DEMO-W-02` | `RESULT_LINK` | 1 | `DEMO-DON-VI-R` | `DEMO-ROLE-A` | Chờ xác nhận đã nhận tham chiếu phiên bản |
| `DEMO-W-03` | `PHARMACY_ADMIN` | 2 | `DEMO-DON-VI-P` | `DEMO-ROLE-A` | Chờ xác nhận hành chính từ nguồn |

Giả định vai trò `DEMO-ROLE-B` có quyền nhận theo dõi cả ba nhóm tại khoa B, nhưng không có quyền sửa đối tượng nguồn hoặc mở payload niêm kín. Các đơn vị S, R, P vẫn giữ phạm vi thực hiện gốc của mình.

### 7.2. Chuỗi sự kiện hành chính

| Bước | Sự kiện giả lập | Kết quả cần nhìn thấy |
|---|---|---|
| 1 | Gói v3 được phát hành; kênh truyền báo đã nhận kỹ thuật | Ba dòng vẫn do vai trò A theo dõi; không dòng nào có ACK nghiệp vụ |
| 2 | Vai trò B ACK dòng W-01/v1 đúng gói v3 | W-01 đổi chủ theo dõi sang B; W-02 và W-03 vẫn là A; gói nhận từng phần |
| 3 | Nguồn R phát hành metadata phiên bản thay thế của W-02, từ v1 sang v2 | Không đọc payload; giữ lineage v1→v2; chuẩn bị gói v4 |
| 4 | Phát hành gói v4 với W-02/v2; W-01/v1 và W-03/v2 không đổi | Kế thừa bằng chứng đã nhận W-01; W-02 và W-03 vẫn chờ, không đổi đơn vị thực hiện gốc |
| 5 | Một ACK đến muộn cho W-02/v1 thuộc gói v3 | Từ chối `STALE_VERSION`; W-02 vẫn do A theo dõi |
| 6 | Vai trò B ACK đúng W-02/v2 và W-03/v2 thuộc gói v4 | Hai dòng đổi chủ theo dõi sang B; ba dòng hiện hành có bằng chứng hợp lệ |
| 7 | Mạng gửi lại nguyên yêu cầu ACK W-03 đã thành công | Trả kết quả đã ghi nhận, không sinh lần đổi chủ hoặc đầu việc xử lý gốc mới |

Kết thúc chuỗi, có **ba đầu việc logic**, không phải bốn. Riêng W-02 có hai phiên bản được giữ để truy vết. Không cộng số phiên bản thành số dịch vụ phải thực hiện, không coi việc nhận gói là hoàn tất các chỉ định, kết quả hoặc đầu việc thuốc.

Gói v4 được tổng hợp là `ACKED` nhờ ba bằng chứng: bằng chứng W-01 kế thừa có liên kết rõ ràng, ACK mới cho W-02/v2 và ACK mới cho W-03/v2. Gói v3 giữ lịch sử đã bị thay thế; không sửa thành “chưa từng có ai nhận”.

### 7.3. Chứng cứ nghiệm thu của tình huống

Một báo cáo đối soát tối thiểu phải trả lời được:

- Ba mã đầu việc logic có được bảo toàn không?
- Dòng nào từng do A theo dõi, thời điểm hành chính nào B nhận và bằng chứng nào làm căn cứ?
- Vì sao ACK W-02/v1 không được dùng cho v2?
- Có lần nào một dòng không có chủ theo dõi hoặc có hai chủ chính cùng hiệu lực không?
- Có sinh lại đầu việc gốc tại S, R hoặc P chỉ vì nhận gói không?
- Có nội dung niêm kín nào bị lộ qua log, thông báo hoặc tệp xuất không?

Các câu hỏi này kiểm tra tính toàn vẹn của luồng hành chính, không kiểm tra một quyết định chăm sóc hay điều trị.

### 7.4. Sản phẩm đầu ra và lý do thiết kế

Bảng đối soát sau là đầu ra hoàn chỉnh tại cuối bước 7, không chứa nội dung đối tượng nguồn. Các mã bằng chứng `DEMO-ACK-*` được đặt cho tình huống học tập, không phải bằng chứng từ hệ thống thật.

| Dòng hiện hành trong gói v4 | Đơn vị thực hiện giữ nguyên | Chủ theo dõi cuối | Bằng chứng được dùng | Dấu vết phải giữ |
|---|---|---|---|---|
| `DEMO-W-01/v1` | `DEMO-DON-VI-S` | `DEMO-ROLE-B` | `DEMO-ACK-01`, nhận ở gói v3, được liên kết kế thừa vào v4 | Lần đổi chủ A→B tại bước 2; không đổi chủ lần hai khi kế thừa |
| `DEMO-W-02/v2` | `DEMO-DON-VI-R` | `DEMO-ROLE-B` | `DEMO-ACK-02`, nhận đúng v2 ở gói v4 tại bước 6 | Quan hệ v1→v2; ACK muộn của v1 bị từ chối tại bước 5; A giữ theo dõi đến bước 6 |
| `DEMO-W-03/v2` | `DEMO-DON-VI-P` | `DEMO-ROLE-B` | `DEMO-ACK-03`, nhận ở gói v4 tại bước 6 | Yêu cầu gửi lại ở bước 7 trỏ về kết quả cũ; chỉ một lần đổi chủ |

**Kết luận báo cáo:** gói v4 là `ACKED`; ba dòng logic hiện hành đều có bằng chứng hợp lệ và một chủ chính B. Gói v3 là `SUPERSEDED`, vẫn truy ra được lịch sử. Báo cáo không kết luận đối tượng nguồn đã hoàn tất và không tạo khoản thu mới. Nhánh phí `DEMO-FEE-C1` ở mục 8.2 là ca độc lập, không cộng vào ba dòng hoặc dùng để suy trạng thái của chúng.

Các điểm phân tích thiết kế:

1. **Khóa dòng ổn định, phiên bản tách riêng:** W-02/v1 và W-02/v2 là hai phiên bản của một đầu việc logic. Cách này giữ đủ lineage mà không nhân đôi công việc nguồn hoặc số dịch vụ.
2. **ACK gắn đúng phạm vi và có nguồn bằng chứng:** W-01 được kế thừa vì dòng không đổi, đích nhận và phạm vi nhận vẫn giữ nguyên; liên kết về ACK gốc chứng minh việc nhận, không tạo một ACK giả ở v4. Nếu phạm vi nhận thay đổi, không áp dụng giả định kế thừa này.
3. **Đổi chủ cùng giao dịch ghi nhận ACK:** trước bước 6, W-02 và W-03 vẫn do A theo dõi; sau khi giao dịch thành công mới là B. Thiết kế ngăn khoảng trống hoặc hai chủ chính đồng thời, không đụng đơn vị thực hiện S/R/P.
4. **Tách chống lặp khỏi kiểm tra phiên bản:** mã yêu cầu cũ với nội dung cũ trả kết quả đã lưu; mã yêu cầu mới cho phiên bản cũ vẫn bị kiểm tra và từ chối. Vì vậy một ACK đến muộn không thể hợp thức hóa v2.

Tiêu chí nghiệm thu cụ thể cho sản phẩm:

| Mã | Given | When | Then |
|---|---|---|---|
| `DEMO-AC-01` | Gói v3 mới phát hành, A là chủ của ba dòng | Chỉ có xác nhận từ kênh truyền | Cả ba chủ vẫn là A; không phát sinh ACK nghiệp vụ |
| `DEMO-AC-02` | W-01/v1 đã được B nhận ở v3, dòng và phạm vi nhận không đổi | Phát hành v4 | W-01 vẫn có chủ B; v4 liên kết ACK gốc; không tạo đổi chủ mới |
| `DEMO-AC-03` | W-02/v2 đã hiện hành ở v4, A còn theo dõi | ACK cho W-02/v1 thuộc v3 đến muộn | Ghi từ chối `STALE_VERSION`; A giữ chủ; không sửa hoặc xóa lịch sử v1 |
| `DEMO-AC-04` | Hai dòng còn chờ có tham chiếu hiện hành, B có quyền | B ACK đúng từng dòng ở v4 | Ghi bằng chứng và đổi chủ cùng giao dịch; tổng hợp v4 thành `ACKED` sau dòng cuối |
| `DEMO-AC-05` | Yêu cầu nhận W-03 đã thành công | Gửi lại cùng khóa và cùng nội dung | Trả kết quả cũ, giữ một bằng chứng nhận và một lần đổi chủ; không sinh việc gốc mới |

Nhánh ngoại lệ của ca là ACK cũ tại bước 5. Nếu có thêm cập nhật nguồn trước lúc ghi ACK ở bước 6, phải kiểm tra lại phiên bản trong ranh giới giao dịch; khi không còn khớp thì giữ chủ hiện tại và mở đối soát thay vì ghi nhận theo ảnh chụp đã cũ.

## 8. Quyền truy cập và tài chính phải đi theo quy tắc riêng

### 8.1. Nhận theo dõi không phải nhận toàn quyền dữ liệu

| Vai trò giả lập | Quyền cần cho bài toán | Quyền không được suy ra từ ACK |
|---|---|---|
| Điều phối khoa A | Lập gói, đọc metadata trong phạm vi, xem ACK và sai lệch cần theo dõi | Sửa kết quả, sửa nội dung thuốc hoặc ký thay khoa B |
| Điều phối khoa B | Xem danh mục được phân công, ACK dòng hợp lệ, theo dõi ngoại lệ | Đọc toàn bộ hồ sơ lịch sử hoặc mở payload niêm kín |
| Đơn vị nguồn S/R/P | Cung cấp phiên bản và trạng thái thuộc phạm vi của mình | Tự thay đổi chủ theo dõi của khoa nhận ngoài quy trình |
| Nhân sự tài chính | Đọc tham chiếu phí và chứng từ được phân quyền | Xem nội dung chỉ định, kết quả hoặc thuốc để suy luận xử lý |
| Kiểm toán được ủy quyền | Xem sự kiện và bằng chứng theo phạm vi kiểm tra | Sửa ACK hoặc xóa dấu vết cũ |

Kiểm tra quyền phải diễn ra cả khi mở danh sách, gửi ACK và xuất báo cáo. Một đường dẫn đã gửi trước đó không bảo đảm người mở còn quyền tại thời điểm truy cập. Không nhúng payload vào email thông báo, log lỗi hoặc tên tệp.

Khi việc phân công thay đổi, quyền xem trong giao diện hoạt động phải theo chính sách hiện hành. Bằng chứng lịch sử vẫn được lưu dưới cơ chế truy cập phù hợp; không duy trì quyền rộng chỉ vì người dùng từng lập gói. Một hành vi truy cập hợp lệ cũng không đồng nghĩa đã ACK trách nhiệm theo dõi.

### 8.2. Chuyển chủ theo dõi không phân bổ lại viện phí

Cần tách ba thông tin:

1. Khoa hoặc đơn vị chịu trách nhiệm theo dõi công việc đang chờ.
2. Đơn vị được quy thuộc doanh thu/chi phí theo quy tắc tài chính đã phê duyệt.
3. Phần tiền người bệnh, bên chi trả hoặc cơ sở chịu theo thỏa thuận của tình huống.

Không lấy khoa hiện tại để tự ghi đè hai thông tin tài chính còn lại. Ví dụ, đổi chủ theo dõi W-01 từ A sang B không tự phát sinh lần thu thứ hai, không tự đổi người trả và không xóa khoản thu trước đó.

**Nhánh tài chính giả lập độc lập:** một dòng phí `DEMO-FEE-C1` có giá trị 300.000 đồng, đã thu 120.000 đồng từ người bệnh giả lập và 180.000 đồng từ bên chi trả giả lập. Tỷ lệ này chỉ là dữ kiện học tập, không phải quy định bảo hiểm. Sau một quyết định hủy hợp lệ đã được người có thẩm quyền xác nhận trong tình huống, hệ thống tài chính phải theo dõi riêng:

| Khoản | Trước điều chỉnh | Điều chỉnh giả lập | Sau khi hoàn tất hoàn trả |
|---|---:|---:|---:|
| Nghĩa vụ người bệnh giả lập | 120.000 | -120.000 | 0 |
| Nghĩa vụ bên chi trả giả lập | 180.000 | -180.000 | 0 |
| Tổng phí thuần của dòng | 300.000 | -300.000 | 0 |
| Tiền đã thu còn giữ | 300.000 | Hoàn 120.000 + 180.000 | 0 |

Nếu chứng từ điều chỉnh đã lập nhưng chưa hoàn tiền, phí thuần có thể đã bằng 0 trong khi tiền đang giữ vẫn là 300.000 đồng và nghĩa vụ hoàn trả còn 300.000 đồng. Không hiển thị “đã hoàn” chỉ vì đầu việc bàn giao đã ACK.

Đầu việc hoàn tiền vẫn có chủ theo dõi tài chính, chứng từ nguồn, chứng từ điều chỉnh và bằng chứng thanh toán riêng. Có thể liên kết nó vào báo cáo đối soát, nhưng không đẩy nghĩa vụ hoàn trả sang khoa B bằng việc đổi mã khoa. Nhánh này chỉ mô phỏng sổ theo dõi, không thực hiện thanh toán thật hoặc hướng dẫn quyết định hủy chuyên môn.

## 9. Các ngoại lệ liên quan định danh và lịch hẹn

### 9.1. Nghi ngờ hai hồ sơ là một người

Hai hồ sơ giả lập `DEMO-P-A` và `DEMO-P-B` có dấu hiệu trùng không đủ để tự chuyển tham chiếu của gói sang một hồ sơ chung. Khi phát hiện tranh chấp liên kết, đánh dấu phạm vi cần đối soát, giữ lịch sử cũ và chuyển việc xác minh định danh hành chính cho người có thẩm quyền.

Chỉ sau quyết định gộp được phê duyệt mới ghi quan hệ mã cũ–mã chuẩn và đối soát lại tham chiếu. Không xóa mã cũ, không nhập hai đợt nội trú thành một, không xóa dòng gói vì tên hiển thị giống nhau. Nếu quan hệ định danh làm thay đổi dữ liệu đã phát hành, tạo phiên bản gói bổ sung; không sửa âm thầm bằng chứng ACK cũ.

### 9.2. Phát hiện lịch hẹn trùng

Hai lịch hẹn giả lập có thể trùng thời gian hoặc nguồn lực, nhưng không vì vậy mà kết luận hai chỉ định hoặc hai kết quả là cùng một đối tượng. Lịch hẹn, đợt và đầu việc cần được đối soát bằng khóa liên kết tương ứng.

Một cảnh báo lịch trùng được quản lý như ngoại lệ hành chính riêng. Không tự hủy lịch, tạo lại chỉ định, xóa khoản thu hoặc đóng dòng bàn giao. Nếu đã có quyết định điều chỉnh lịch hợp lệ, chỉ cập nhật tham chiếu liên quan với phiên bản và dấu vết; không suy diễn rằng đối tượng nguồn đã hoàn tất.

### 9.3. Gói bị hủy hoặc đơn vị nhận thay đổi

Hủy yêu cầu bàn giao trước khi có ACK không đồng nghĩa hủy đối tượng nguồn. Nếu đã có dòng được nhận, không xóa gói hoặc trả tất cả chủ về A. Cần quy trình điều chỉnh hành chính có người phê duyệt, bằng chứng cho từng dòng bị ảnh hưởng và xác nhận phù hợp của đơn vị theo dõi tiếp theo. Không dùng thao tác “hoàn tác” giao diện để ghi đè sự kiện đã xảy ra.

## 10. Bộ kiểm chứng nghiệp vụ cho thiết kế

Đây là các ca kiểm chứng dữ liệu mô phỏng, không phải thao tác trên hồ sơ hoặc hệ thống y tế đang vận hành.

| Ca | Đầu vào/thao tác mô phỏng | Kết quả chấp nhận |
|---|---|---|
| Chỉ có ACK kỹ thuật | Kênh truyền báo thành công | Không đổi chủ theo dõi, không đánh dấu đã nhận nghiệp vụ |
| Nhận đúng một dòng | ACK đúng vai trò, mã gói, phiên bản gói và dòng | Chỉ dòng đó đổi chủ; bằng chứng và đổi chủ cùng được ghi |
| Thiếu quyền | Vai trò ngoài khoa đích gửi ACK | Từ chối, giữ nguyên chủ, ghi sự kiện theo chính sách |
| ACK phiên bản cũ | Gửi ACK W-02/v1 sau khi v2 hiện hành được phát hành | Không dùng ACK cũ cho v2; tạo dấu vết sai phiên bản |
| Nhận từng phần | Một trong ba dòng có ACK | Gói nhận từng phần; hai dòng còn lại vẫn có chủ rõ ràng |
| Gửi lại | Cùng khóa chống lặp và cùng nội dung ACK | Cùng kết quả, không sinh thêm đổi chủ hoặc đầu việc gốc |
| Khóa chống lặp bị dùng sai | Cùng khóa nhưng nội dung hoặc phiên bản khác | Báo xung đột, không âm thầm chấp nhận như thao tác cũ |
| Nguồn không phản hồi | Không có danh mục từ nguồn R | Không kết luận không có việc chờ, giữ ngoại lệ nguồn chưa xác nhận |
| Kết quả thay thế | Metadata v2 thay v1 | Giữ lineage, có việc theo dõi phiên bản mới, không đọc payload |
| Hoàn tiền chưa xong | Đã điều chỉnh phí nhưng chưa có bằng chứng hoàn trả | Hiển thị nghĩa vụ hoàn còn mở, không dùng ACK để đóng khoản tiền |
| Nghi hồ sơ trùng | Hai mã giả lập có dấu hiệu giống nhau | Không tự gộp; chờ phê duyệt định danh và đối soát tham chiếu |
| Mất kết nối lúc nhận | Người nhận không biết ACK đã được lưu chưa | Đọc lại theo mã yêu cầu hoặc gửi lại an toàn; không tạo đầu việc mới |

Ngoài trạng thái cuối, cần kiểm tra lịch sử sự kiện. Hai màn hình cùng hiển thị “đã nhận” vẫn có thể sai nếu một màn hình giữ phiên bản cũ, hoặc không chứng minh được ai nhận trách nhiệm theo dõi.

Các chỉ số vận hành có ích gồm số dòng chưa có ACK hợp lệ, số sai lệch phiên bản chưa đối soát, số yêu cầu gửi lại được chống lặp và số nguồn chưa xác nhận kiểm kê. Đây là số đo độ đầy đủ của quản lý công việc hành chính; không dùng để tự động đánh giá mức độ cần xử lý chuyên môn.

## Lỗi thường gặp và cách sửa

**Đổi khoa là đổi mọi chủ công việc.** Cách làm này che việc đơn vị nhận chưa xác nhận và dễ đổi nhầm đơn vị thực hiện. Cần tách sự kiện thay đổi đơn vị theo dõi dự kiến với giao dịch ACK từng dòng.

**Giao nguyên hồ sơ để chắc là không thiếu.** Đây là mở rộng dữ liệu vượt nhu cầu. Gói hành chính chỉ cần metadata và tham chiếu niêm kín; quyền đọc nội dung phải theo cơ chế riêng, không nằm trong ví dụ này.

**Một ô “đã nhận” cho cả gói.** Không xác định được dòng hoặc phiên bản còn chờ. Cần bảng chi tiết ACK và quy tắc tổng hợp trạng thái rõ ràng.

**Thay kết quả mới vào đúng vị trí cũ.** Lịch sử bị mất và ACK cũ có vẻ như áp dụng cho bản mới. Giữ quan hệ phiên bản, bằng chứng trước đó và đầu việc đối soát mới.

**Nhận việc đồng nghĩa đã thực hiện.** Với hàng `PHARMACY_ADMIN`, điều này đặc biệt làm lẫn theo dõi hành chính với hoạt động chuyên môn. Giữ riêng trạng thái nhận theo dõi, trạng thái nguồn và quyền thực hiện.

**Làm sạch danh sách bằng xóa hoặc tự đóng.** Dòng biến mất nhưng không có lý do, chủ theo dõi hoặc chứng cứ. Dùng sự kiện kết thúc/điều chỉnh hợp lệ và giữ quan hệ lịch sử thay vì xóa dấu vết.

**Gộp phí theo khoa đích.** Có thể tạo thu trùng, sai phần bên trả hoặc mất nghĩa vụ hoàn. Dùng đối tượng phí và chứng từ độc lập; gói bàn giao chỉ tham chiếu, không tự sửa sổ tài chính.

## Bài thực hành

Mỗi bài dưới đây là một ca giả lập độc lập, không cộng dồn số tiền hoặc số dòng với sản phẩm mẫu. Chỉ xử lý metadata hành chính; không tạo hoặc mở nội dung chuyên môn.

### Bài 1. Phân loại bằng chứng nhận

**Đầu vào:** gói `DEMO-EX1/v1` có hai dòng X/v1 và Y/v1, cùng do vai trò A theo dõi. Kênh truyền báo thành công. B có quyền nhận cả hai, đã mở danh sách, nhưng chỉ gửi ACK hợp lệ cho X/v1. Cả hai đơn vị thực hiện gốc giữ nguyên.

**Đầu ra:** lập bảng chủ theo dõi và bằng chứng cho từng dòng, trạng thái tổng hợp của gói, kèm một câu nêu điều không thể kết luận về đối tượng nguồn.

### Bài 2. ACK kế thừa, ACK cũ và gửi lại

**Đầu vào:** `DEMO-EX2/v2` có X/v1 đã được B nhận qua bằng chứng E-X và Y/v1 chưa được nhận, chủ A. Nguồn công bố Y/v2; gói v3 chứa X/v1 không đổi và Y/v2, không thay đích hoặc phạm vi nhận. Lần lượt có: ACK mới cho Y/v1 thuộc gói v2; ACK đúng Y/v2 thuộc gói v3 với khóa K2; gửi lại K2 cùng nội dung; dùng K2 nhưng đổi nội dung thành Y/v1.

**Đầu ra:** lập bảng bốn kết quả xử lý với chủ của Y sau từng lần, trạng thái cuối gói v3 và bằng chứng nào được dùng cho X. Nêu số lần đổi chủ của Y do bốn thông điệp này gây ra.

### Bài 3. Nguồn chưa xác nhận và người nhận thiếu quyền

**Đầu vào:** ca `DEMO-EX3` đã nhận metadata từ nguồn S và P nhưng nguồn R không phản hồi; chưa thể xác nhận đủ danh mục. Các dòng đã biết đều có chủ A. Vai trò B được đọc danh sách được phân công nhưng quyền gửi ACK đã bị thu hồi trước khi gửi yêu cầu; B vẫn còn đường dẫn cũ. Đầu mối hành chính C có quyền theo dõi sai lệch nguồn, không có quyền mở payload.

**Đầu ra:** đặc tả bốn quy tắc về độ đầy đủ danh mục, quyết định với yêu cầu ACK của B, chủ của các dòng đã biết và nội dung tối thiểu của việc ngoại lệ giao cho C. Thêm hai tiêu chí Given–When–Then kiểm tra thiếu nguồn và quyền đã thu hồi.

### Bài 4. Đối soát hoàn trả một phần

**Đầu vào:** ca tài chính `DEMO-EX4` có phí 500.000 đồng, đã thu đủ: người bệnh giả lập 200.000 đồng, bên chi trả giả lập 300.000 đồng; cơ sở không chịu phần phí nào trong giả định này. Một quyết định hủy hợp lệ và chứng từ giảm đủ 500.000 đồng đã có. Sau đó chỉ mới có bằng chứng hoàn 200.000 đồng cho người bệnh. Gói hành chính liên quan đã `ACKED`; chủ hoàn tiền tài chính là F, tách khỏi chủ gói.

**Đầu ra:** tính phí thuần, tiền còn giữ, nghĩa vụ hoàn còn lại cho từng bên; ghi trạng thái đối soát và chủ tiếp tục theo dõi. Giải thích vì sao trạng thái gói không đóng được nghĩa vụ tiền còn mở.

### Bài 5. Định danh tranh chấp và cảnh báo lịch trùng

**Đầu vào:** gói `DEMO-EX5/v1` liên kết hồ sơ P-A, đợt E-A, có dòng X/v1 đang do A theo dõi. Có cảnh báo P-A và P-B nghi trùng nhưng chưa có phê duyệt gộp; hai đợt E-A, E-B vẫn riêng. Hai lịch AP-1, AP-2 bị cảnh báo trùng nguồn lực, chưa có quyết định điều chỉnh. B có quyền thông thường với gói nhưng tham chiếu định danh của X đang tranh chấp. Về sau có phê duyệt hành chính chọn mã chuẩn P-C và chỉ ánh xạ định danh; không có quyết định nhập đợt hoặc hủy lịch.

**Đầu ra:** viết một bảng quyết định cho ba thời điểm: trước phê duyệt; sau phê duyệt nhưng chưa đối soát tham chiếu; sau khi tham chiếu đã được đối soát và phiên bản mới đã phát hành. Nêu dữ liệu lịch sử phải giữ, các hành vi không được tự động làm và điều kiện để B được ACK theo phạm vi bài.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** X/v1 có chủ B và bằng chứng ACK nghiệp vụ cho X; Y/v1 vẫn có chủ A, chỉ có bằng chứng truyền thành công và mở danh sách, chưa có ACK nghiệp vụ. Gói là `PARTIALLY_ACKED` vì mới một trong hai dòng được nhận. Không thể kết luận đối tượng nguồn đã hoàn tất: bằng chứng nhận theo dõi và trạng thái nguồn là hai trục độc lập.

**Bài 2.**

| Thông điệp | Kết quả | Chủ của Y sau xử lý |
|---|---|---|
| ACK Y/v1 ở v2 | Từ chối `STALE_VERSION`, giữ dấu vết | A |
| K2 nhận Y/v2 ở v3 | Chấp nhận, ghi bằng chứng và đổi chủ cùng giao dịch | B |
| K2 cùng nội dung | Trả kết quả thành công cũ, không ghi lần nhận thứ hai | B |
| K2 khác nội dung | Báo xung đột khóa chống lặp, không nhận thành thao tác mới | B |

Gói v3 kết thúc `ACKED`: X/v1 kế thừa E-X có liên kết về v2, Y/v2 dùng ACK hợp lệ mới. Y chỉ đổi chủ một lần. Tăng phiên bản gói không làm X quay về A và gửi lại không tạo sự kiện đổi chủ mới.

**Bài 3.** Bốn quy tắc cần có: (1) nguồn R là `SOURCE_UNCONFIRMED`, không trình bày danh mục như kiểm kê đầy đủ; (2) từ chối ACK của B do kiểm tra quyền tại thời điểm gửi, đường dẫn cũ không khôi phục quyền; (3) A giữ chủ các dòng đã biết, không có thao tác trả về rỗng; (4) việc ngoại lệ của C lưu mã ca, nguồn R, mốc đọc của S/P, phần chưa xác nhận, mã lý do, chủ C và lịch sử đối soát, không chứa payload. C chỉ theo dõi ngoại lệ kiểm kê, không tự trở thành chủ các dòng gốc.

- Given R không phản hồi, When lập báo cáo kiểm kê, Then hiển thị thiếu xác nhận nguồn R cùng việc ngoại lệ có chủ C, không kết luận R không có việc chờ.
- Given quyền ACK của B đã bị thu hồi, When B gửi ACK bằng đường dẫn cũ, Then từ chối, giữ A và ghi dấu vết quyết định truy cập theo phạm vi cho phép.

Các quy tắc này tách khả năng nhìn thấy danh sách, quyền nhận và độ đầy đủ nguồn, nên không cần mở nội dung niêm kín để giải quyết.

**Bài 4.**

| Khoản sau chứng từ giảm và lần hoàn đã nêu | Người bệnh giả lập | Bên chi trả giả lập | Tổng |
|---|---:|---:|---:|
| Phí thuần còn phải chịu | 0 | 0 | 0 |
| Tiền đã thu ban đầu | 200.000 | 300.000 | 500.000 |
| Đã hoàn có bằng chứng | 200.000 | 0 | 200.000 |
| Tiền còn giữ chờ hoàn | 0 | 300.000 | 300.000 |
| Nghĩa vụ hoàn còn lại | 0 | 300.000 | 300.000 |

Phần cơ sở chịu vẫn bằng 0 theo giả định, không tự chuyển 300.000 đồng sang cơ sở hay khoa nhận. Đối soát là còn mở, F tiếp tục theo dõi 300.000 đồng phải hoàn cho bên chi trả. Phí thuần đã về 0 nhờ chứng từ giảm nhưng tiền chưa rời sổ giữ nếu chưa có bằng chứng hoàn; `ACKED` chỉ xác nhận tiếp nhận theo dõi hành chính.

**Bài 5.**

| Thời điểm | Quyết định hành chính với gói/dòng |
|---|---|
| Chưa phê duyệt | Giữ P-A và E-A trong lịch sử, đánh dấu tranh chấp liên kết; không chấp nhận ACK cho X đang tranh chấp; A tiếp tục theo dõi |
| Đã có phê duyệt nhưng chưa đối soát | Ghi quan hệ P-A/P-B→P-C cùng mã phê duyệt; giữ ngoại lệ còn mở đến khi kiểm chứng tham chiếu, không sửa lén gói v1 |
| Đã đối soát và phát hành bản mới | Gói mới tham chiếu mã chuẩn theo kết quả phê duyệt, liên kết gói v1 và mã cũ; cho phép B gửi ACK đúng phiên bản nếu quyền, đích, liên kết đợt và trạng thái hiện hành đều hợp lệ |

Không nhập E-A với E-B, không tự hủy AP-1/AP-2, không xóa dòng, tạo lại đối tượng nguồn hoặc xóa khoản thu. Cảnh báo lịch vẫn là việc ngoại lệ riêng chưa được quyết định. Lưu mã cũ–mã chuẩn, hai đợt riêng, lịch sử lịch hẹn, bằng chứng phê duyệt, phiên bản gói và sự kiện ACK/từ chối. Nhận sau đối soát cần giao dịch ACK thật để đổi chủ A→B, không chỉ một ánh xạ định danh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một dòng theo dõi có thể đã nhận nhưng đối tượng nguồn vẫn chưa hoàn tất?
2. Khi gói mới giữ nguyên một dòng đã nhận, cần chứng minh gì trước khi kế thừa bằng chứng ACK?
3. Mã sự kiện mới có làm ACK cho phiên bản cũ trở thành hợp lệ không? Vì sao?
4. Chủ theo dõi, đơn vị thực hiện gốc và bên chịu phí khác nhau ở điểm nào?
5. Vì sao nhật ký truy cập không thay thế bằng chứng nhận trách nhiệm theo dõi?
6. Chỉ số “không còn dòng chưa ACK” không cho phép rút ra hai kết luận nào về nghiệp vụ nguồn và tài chính?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. ACK hoàn tất việc nhận quản lý trạng thái của một tham chiếu, còn đối tượng nguồn có vòng đời do nguồn có thẩm quyền quản lý. Bởi vậy phải hiển thị hai trạng thái riêng, không dùng nhận theo dõi để đánh dấu thực hiện xong.
2. Phải đối chiếu mã dòng, phiên bản dòng và phạm vi nhận không đổi, đồng thời liên kết được ACK hợp lệ gốc và lịch sử đổi chủ. Chỉ giữ cùng nhãn hiển thị hoặc cùng số dòng trong gói không đủ chứng minh kế thừa.
3. Không. Mã sự kiện giúp phân biệt lần gửi, còn phiên bản xác định đối tượng được nhận; hai kiểm tra độc lập. Một yêu cầu mới vẫn có thể trỏ đến dữ liệu đã bị thay thế.
4. Chủ theo dõi quản lý chờ và đối soát; đơn vị thực hiện phụ trách công việc gốc theo phạm vi riêng; bên chịu phí có nghĩa vụ tiền theo thỏa thuận. Đổi chủ theo dõi không tự thay hai vai trò còn lại.
5. Truy cập chỉ cho thấy một hoạt động xem hoặc thao tác với dữ liệu theo quyền tại thời điểm đó. Bằng chứng ACK cần ghi rõ ai nhận quản lý dòng nào, phiên bản nào và phạm vi nào; có quyền xem không đồng nghĩa đã nhận theo dõi.
6. Không được kết luận mọi đối tượng nguồn đã hoàn tất hoặc mọi nghĩa vụ tài chính đã quyết toán/hoàn trả xong. Chỉ số ACK đo độ đầy đủ tiếp nhận hành chính; hai kết luận kia cần trạng thái nguồn và chứng từ riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Tách rõ mã hồ sơ, lịch hẹn, đợt, dòng theo dõi, đối tượng nguồn và chứng từ; không dùng tên hiển thị làm khóa gộp.
- [ ] Mỗi nguồn có mốc kiểm kê; nguồn không phản hồi được nêu là chưa xác nhận cùng một chủ ngoại lệ.
- [ ] Danh mục gói lưu đủ mã/phiên bản dòng, tham chiếu mù, đơn vị thực hiện và chủ theo dõi; không có payload chuyên môn.
- [ ] ACK kỹ thuật và ACK nghiệp vụ có bằng chứng riêng; quyền được kiểm tra lại khi xem, nhận và xuất dữ liệu.
- [ ] Giao dịch nhận ghi đồng thời bằng chứng và chủ mới; kiểm tra không có dòng bỏ trống hoặc hai chủ chính cùng hiệu lực.
- [ ] Gói nhận từng phần hiển thị đúng từng dòng; chỉ tổng hợp `ACKED` khi mọi dòng hiện hành có bằng chứng hợp lệ.
- [ ] Bản thay thế giữ lineage; ACK cũ bị từ chối; dòng không đổi chỉ kế thừa khi đủ điều kiện và truy được bằng chứng gốc.
- [ ] Gửi lại cùng khóa/cùng nội dung không tạo lần đổi chủ mới; cùng khóa/khác nội dung trả xung đột rõ ràng.
- [ ] Ca nghi trùng hồ sơ yêu cầu phê duyệt và đối soát trước khi đổi tham chiếu; cảnh báo lịch trùng không tự đóng dòng hay hủy lịch.
- [ ] Phí thuần, tiền đã thu/hoàn và nghĩa vụ hoàn cho từng bên được đối soát độc lập; ACK không tự chuyển phần chịu phí.
- [ ] Log, thông báo và báo cáo chỉ chứa metadata được phép; người đọc lịch sử vẫn phải có quyền phù hợp.
- [ ] Toàn bộ ca dùng dữ liệu giả lập; không có tên thuốc, liều, payload, tiêu chí hoặc cách thực hiện chăm sóc/chuyển khoa thật.

## 11. Ghi nhớ

Một bàn giao hành chính có thể giải trình phải nối được chuỗi:

**Đối tượng đúng → phiên bản đúng → người nhận có quyền → ACK rõ phạm vi → chủ theo dõi liên tục → dấu vết không bị ghi đè.**

“Đã gửi”, “đã nhận theo dõi”, “đối tượng nguồn đã hoàn tất” và “tài chính đã đối soát xong” là bốn kết luận khác nhau. Không dùng một trạng thái để thay cả bốn.

## Tài liệu tham khảo

Để đối chiếu mô hình thông tin, có thể đọc các tài liệu chính thức sau. Các trạng thái `PREPARED`, `PARTIALLY_ACKED` và các mã trong bài là quy ước minh họa tự xây dựng, không phải bộ mã FHIR bắt buộc. Bộ quy tắc ACK, kế thừa và đối soát trong bài là thiết kế minh họa, không được suy thành yêu cầu bắt buộc từ các nguồn này:

- [HL7 FHIR R4 – Task](https://www.hl7.org/fhir/R4/task.html): mô tả đối tượng công việc và theo dõi trạng thái thực hiện; hữu ích để phân biệt công việc theo dõi với đối tượng nguồn mà công việc tham chiếu.
- [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): mô tả nguồn gốc và hoạt động tạo, sửa hoặc ký một phiên bản tài nguyên; dùng đối chiếu tư duy lưu quan hệ phiên bản, không thay thế chính sách nghiệp vụ tại cơ sở.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): mô tả sự kiện phục vụ nhật ký kiểm toán; hữu ích khi tách bằng chứng ai đã truy cập hoặc thao tác khỏi nội dung được bàn giao.

Những tài liệu này không quy định thay cho cơ sở về tổ chức khoa, quyền tiếp nhận, nghĩa vụ chuyên môn, bảo hiểm hoặc quy trình chuyển khoa. Mô hình học tập chỉ cung cấp cách đặc tả và kiểm chứng dòng metadata hành chính bằng dữ liệu giả lập.
