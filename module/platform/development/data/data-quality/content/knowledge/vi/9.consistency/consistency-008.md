# Phân biệt mâu thuẫn dữ liệu với độ trễ đồng bộ được chấp nhận

## Mục tiêu học tập

Trong chương **Tính nhất quán** của module **DATA_QUALITY**, hai hệ thống có thể trả về **giá trị khác nhau tại cùng một thời điểm quan sát**, nhưng không phải mọi sai khác đều là lỗi dữ liệu. Nếu hệ thống nguồn vừa cập nhật tồn kho và bản sao phân tích chưa nhận được sự kiện mới trong **khoảng trễ được hợp đồng cho phép**, sai khác có thể là biểu hiện bình thường của đồng bộ bất đồng bộ (*eventual consistency*). Ngược lại, nếu bản sao khẳng định đã áp dụng **cùng phiên bản** mà lại chứa giá trị khác nguồn, đó là dấu hiệu mâu thuẫn thực sự cần điều tra.

Vì vậy, kiểm tra consistency không thể chỉ dựa vào điều kiện `source.value = target.value`. Cần xem **đối tượng, phiên bản, thời điểm hiệu lực, nguồn thẩm quyền, thứ tự cập nhật, SLA đồng bộ và bằng chứng đã áp dụng sự kiện**.

Bài học hướng đến các năng lực của **DATA_QUALITY**: đánh giá chất lượng theo **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; sử dụng data profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý dữ liệu lỗi, giám sát pipeline và thực hành **PostgreSQL/Java 17**.

Sau bài này, người học có thể:

1. Phân biệt **mâu thuẫn cùng phiên bản**, **bản sao chậm phiên bản trong SLA**, **bản sao quá hạn**, **thiếu dữ liệu** và **trường hợp chưa đủ bằng chứng**.
2. Mô tả nhất quán tức thời và nhất quán cuối cùng, hiểu vì sao có thể cho phép sai khác tạm thời trong một số quyết định nhưng không phải mọi quyết định.
3. Chọn đúng **khóa nghiệp vụ, grain, phiên bản đơn điệu, mốc thời gian, nguồn tham chiếu, tập đủ điều kiện và SLA**.
4. Viết SQL phân loại sai khác theo phiên bản, phát hiện bản sao mang giá trị sai dù đang chậm và tính chỉ số PASS/FAIL/UNKNOWN.
5. Viết Java xử lý cùng quy tắc phân loại, tránh quyết định theo chuỗi thời gian đến hoặc sửa dữ liệu bằng suy đoán.
6. Thiết kế cảnh báo độ trễ, đối soát, quarantine, replay và cách công bố kết quả có trạng thái tạm tính/chính thức.

> **Nguyên tắc trung tâm:** **Khác giá trị ở hai thời điểm logic khác nhau chưa đủ để kết luận mâu thuẫn. Nhưng khớp định dạng, cùng khóa và còn trong SLA cũng không tự chứng minh dữ liệu bản sao là đúng.** Hãy đối chiếu cả **phiên bản** và **giá trị tương ứng với chính phiên bản đó**.

## 1. Một khác biệt có thể mang nhiều ý nghĩa

Giả sử hệ thống quản lý kho là **nguồn thẩm quyền** cho số lượng khả dụng của SKU P101. Hệ thống này vừa cập nhật từ 15 xuống 12 đơn vị. Data warehouse vẫn hiển thị 15 đơn vị.

| Điều biết được | Đánh giá ban đầu |
|---|---|
| Source đã phát **version 3 = 12** lúc 09:57, replica đang ở **version 2 = 15**, quan sát lúc 10:00 và SLA đồng bộ là 5 phút | Bản sao **chậm 1 phiên bản**, tuổi bản cập nhật mới nhất mới 3 phút. Có thể coi là **độ trễ được chấp nhận** nếu version 2 đúng lịch sử và nghiệp vụ cho phép. |
| Source đã phát version 3 = 12 lúc 09:50; replica vẫn version 2 = 15 vào 10:00 | **Quá hạn đồng bộ** 10 phút so với SLA 5 phút. Không tự kết luận số 15 bị tạo sai; cần điều tra vì bản sao đã quá cũ. |
| Source version 3 = 12, replica cũng ghi **version 3** nhưng giá trị 15 | **Mâu thuẫn giá trị tại cùng phiên bản**; phải xác minh nguồn, mapping, race condition hoặc lỗi ghi. |
| Replica version 2 = 999 trong khi lịch sử nguồn ghi version 2 = 15; source mới phát version 3 cách đây 3 phút | **Mâu thuẫn giá trị của phiên bản cũ**, không được miễn trừ chỉ vì đang trong cửa sổ SLA. |
| Replica version 4, source bản chụp chỉ biết đến version 3 | **Chưa đủ bằng chứng**: có thể source snapshot bị trễ, sai version hoặc replica đọc nhầm nguồn. Không được tự kết luận replica chính xác hay sai. |

Tất cả những trường hợp trên có thể có **source.latest_value khác replica.value**. Tuy vậy, cách xử lý đúng trải từ “chưa cần báo lỗi, tiếp tục theo dõi” đến “chặn quyết định” hoặc “điều tra dữ liệu sai cùng phiên bản”.

### 1.1. Phân biệt các thuật ngữ

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Consistency (nhất quán)** | Các biểu diễn dữ liệu tuân thủ quan hệ đã xác định giữa chúng | Replica version 2 có quantity đúng bằng giá trị source từng ghi ở version 2 |
| **Freshness (độ mới)** | Dữ liệu đang quan sát mới đến đâu so với nguồn hoặc thời điểm hiện tại | Replica chưa có version 3 |
| **Propagation lag** | Khoảng thời gian từ lúc nguồn chấp nhận một cập nhật đến lúc replica áp dụng cập nhật đó | Nguồn phát 09:57, replica áp dụng 10:01 ⇒ 4 phút |
| **Replication SLA** | Mức trễ tối đa được thỏa thuận cho một loại dữ liệu và mục đích sử dụng | Phải áp dụng cập nhật trong 5 phút |
| **Eventual consistency** | Bản sao có thể tạm khác nguồn, nhưng trong giả định hệ thống thích hợp và không có cập nhật mới mãi, trạng thái sẽ hội tụ | Tồn kho ở dashboard bắt kịp nguồn sau khi hàng đợi xử lý xong |
| **Conflict (mâu thuẫn)** | Hai biểu diễn cho **cùng đối tượng và cùng trạng thái logic** không phù hợp quy tắc hoặc có hai bản ghi cạnh tranh | Cùng SKU/version, source ghi 40 còn replica ghi 44 |
| **Unknown (chưa kết luận)** | Không đủ lịch sử, phiên bản, nguồn chuẩn hoặc mốc thời gian để phân loại | Không tìm được lịch sử version mà replica tuyên bố đang áp dụng |

**Consistency** và **timeliness** có liên hệ nhưng không đồng nghĩa. Một bản sao chậm nhưng chứa đúng giá trị lịch sử có thể **nhất quán theo phiên bản** nhưng **không đáp ứng freshness SLA**. Ngược lại, một bản sao cập nhật nhanh có thể chứa **giá trị sai cùng phiên bản**.

### 1.2. Nhất quán tức thời và nhất quán cuối cùng

- Trong mô hình **nhất quán tức thời/strong consistency** phù hợp, việc đọc theo hợp đồng có thể phải thấy kết quả cập nhật mới đã cam kết. Nếu ứng dụng cần quyết định trừ tồn kho ngay khi bán hàng, một replica có độ trễ 4 phút có thể **không an toàn**, dù SLA phân tích là 5 phút.
- Trong mô hình **nhất quán cuối cùng**, các replica có thể khác nhau tạm thời trong khoảng chờ sự kiện và áp dụng. Cần giới hạn mức trễ được phép, kiểm tra lỗ hổng sự kiện và chứng minh khả năng hội tụ.
- **SLA vận hành không biến mọi dữ liệu cũ thành đúng.** Nó chỉ cho biết khoảng chậm chấp nhận được với **mục đích sử dụng cụ thể**. Việc đặt SLA cho dashboard không đồng nghĩa cho phép quyết định thanh toán hoặc phân bổ hàng tồn sử dụng bản sao cũ.

Khi thiết kế kiểm soát, luôn bắt đầu từ **consumer và quyết định cần bảo vệ**; sau đó mới chọn mô hình đọc và ngưỡng cảnh báo.

## 2. Cần những bằng chứng nào để phân loại khác biệt?

### 2.1. Danh tính đối tượng, phiên bản và thời gian

Đối với từng bản ghi cần đối soát, nên biết:

| Thuộc tính | Ý nghĩa | Bẫy thường gặp |
|---|---|---|
| **entity_id / business key** | Một SKU, đơn hàng, khách hàng hoặc sự kiện cụ thể | JOIN nhầm mã SKU giữa hai kho hoặc môi trường |
| **grain** | Một hàng cho mỗi SKU trong kho, mỗi order snapshot hoặc mỗi event | Một-nhiều JOIN làm nhân dòng và tạo “mâu thuẫn” giả |
| **source_version** | Số phiên bản tăng đơn điệu theo từng đối tượng | Version được reset khi migrate hoặc chỉ tăng theo file, không theo đối tượng |
| **source_value** | Giá trị nguồn ở đúng version tương ứng | So replica v2 với source v3 rồi gọi mâu thuẫn dữ liệu |
| **source_committed_at** | Khi nguồn đã cam kết cập nhật, theo đồng hồ đáng tin | Lấy ingestion time làm thời điểm commit làm lệch độ trễ |
| **replica_version** | Version mà replica khẳng định đã áp dụng | Nguồn không truyền version, replica tự tăng số lần nhận |
| **replica_applied_at** | Khi replica áp dụng thay đổi; có ý nghĩa khi timestamp đáng tin | Dùng thời điểm chạy báo cáo làm thời điểm cập nhật |
| **checked_at** | Thời điểm phép kiểm tra quan sát cả hai phía | Hai phép đọc được chụp ở thời điểm khác nhau mà không ghi lại |
| **rule_version / SLA** | Cấu hình có hiệu lực cho product và consumer | Thay ngưỡng từ 5 thành 15 phút nhưng so sánh chuỗi metric như cũ |

**Version là tín hiệu logic mạnh hơn thứ tự thông điệp đến.** Một sự kiện version 5 có thể được network chuyển tới trước version 4. Nếu replica chỉ áp dụng “sự kiện mới nhất theo ingested_at”, nó có thể quay về trạng thái cũ. Phải biết chính sách thứ tự, dedup và replay.

### 2.2. Đối chiếu hai thời điểm không giống đối chiếu hai phiên bản

Ví dụ bản sao mới áp dụng version 2, nguồn đã ở version 3. So sánh trực tiếp **12 ≠ 15** chỉ nói “khác ở thời điểm quan sát”. Để kết luận replica có giữ nguyên sự thật lịch sử hay không, cần truy xuất **giá trị nguồn ở version 2**:

~~~text
Nguồn lịch sử:
  SKU P101, v2: quantity = 15
  SKU P101, v3: quantity = 12

Replica tại 10:00:
  SKU P101, v2: quantity = 15

Kết luận:
  Giá trị replica đúng ở v2.
  Replica chậm v3; xét SLA và thời gian commit v3 để phân loại.
~~~

Nếu replica ghi version 2 = **999**, nguồn lịch sử version 2 = **15**, thì replica đã sai **ngay tại phiên bản nó khai báo**. Lỗi có thể do mapping, ghi nhầm khóa, sửa dữ liệu không đồng bộ hoặc nguồn lịch sử đã bị thay thế sai; cần xác minh thay vì “đợi thêm 5 phút”.

### 2.3. Không đủ lịch sử phải trả UNKNOWN

Các trường hợp cần phân loại **chưa thể đánh giá**:

- Source change log chỉ còn version 3, không có version 2 mà replica đang giữ.
- Không có mapping version giữa hai hệ thống; một bên lưu event sequence, bên kia lưu batch number.
- Replica có version mới hơn bản nguồn được trích tại thời điểm đối soát.
- Đồng hồ hoặc offset timestamp sai đến mức không thể xác định cập nhật đã quá SLA chưa.
- Thiếu thông tin nguồn thẩm quyền, nguồn có nhiều writer đồng thời mà không có quy tắc giải quyết xung đột.
- Nguồn tham chiếu đang ở snapshot tạm thời, chưa bảo đảm bao phủ toàn bộ khóa kỳ vọng.

**UNKNOWN khác FAIL**: chưa đủ chứng cứ không chứng minh dữ liệu sai. Tuy nhiên trong giao dịch rủi ro cao, chính sách có thể **chặn cả UNKNOWN và FAIL** vì chưa đủ tin cậy để ra quyết định.

## 3. Cách quyết định trễ đồng bộ có được chấp nhận hay không

Giả định hệ thống nguồn có cập nhật cuối cho một đối tượng lúc `last_source_commit_at`, quan sát lúc `checked_at` và SLA là `max_lag`.

Nếu **replica đã có bản ghi nhưng chưa áp dụng bản cập nhật cuối** và thời gian nguồn đáng tin, khoảng chờ hiện tại là:

~~~text
pending_age = checked_at - last_source_commit_at

pending_age >= 0 và pending_age <= max_lag
  => bản cập nhật mới nhất còn trong cửa sổ chờ cho phép

pending_age > max_lag
  => vi phạm SLA đồng bộ cho cập nhật đang chờ
~~~

**Riêng khi replica chưa từng có bản ghi**, phải tính thời gian chờ khởi tạo từ **lần xuất hiện đầu tiên của đối tượng ở nguồn** hoặc mốc bootstrap được xác nhận, không phải lần cập nhật cuối. Một SKU có mặt ở nguồn từ 30 phút trước nhưng vừa đổi giá trị cách đây 1 phút vẫn có thể bị **MISSING_OVERDUE** nếu SLA khởi tạo là 5 phút. Quy tắc này giả định lịch sử nguồn chứa được sự kiện đầu tiên; nếu không đủ lịch sử, trả **UNKNOWN_INITIAL_HISTORY** thay vì tự coi trong hạn.

**Điều quan trọng:** `pending_age` **không phải thời gian lan truyền thực tế đã hoàn thành**. Nó chỉ là *tuổi của cập nhật mới nhất chưa được phản ánh* tại thời điểm kiểm tra. Để tính propagation lag của một cập nhật đã được áp dụng, cần thời điểm commit của **chính cập nhật đó** và thời điểm replica **áp dụng cùng version**:

~~~text
completed_propagation_lag =
    replica_applied_at(version_n) - source_committed_at(version_n)
~~~

Khi bản sao đã bắt kịp, chỉ dùng `applied_at` của version hiện tại có thể đánh giá lag hoàn thành. Không suy “không lỗi” chỉ vì replica hiện tại đúng giá trị: nó có thể đã trễ hơn SLA trước khi hội tụ.

### 3.1. Thứ tự ưu tiên các kết quả phân loại

Một quy tắc thực tế có thể dùng các nhóm dưới đây (mã và ngưỡng là minh họa):

| Nhãn | Điều kiện cốt lõi | Diễn giải/hành động |
|---|---|---|
| **CONSISTENT** | Replica cùng version mới nhất, giá trị khớp | Chứng minh nhất quán tại thời điểm kiểm tra trên tập đã quan sát |
| **ACCEPTABLE_LAG** | Replica v cũ có giá trị **khớp source ở v đó**, latest update còn trong SLA | Sai khác tạm thời theo chính sách; theo dõi để bắt kịp |
| **WAITING_INITIAL_WITHIN_SLA** | Chưa có bản ghi replica; **thời điểm tạo đầu tiên ở nguồn** còn trong SLA khởi tạo và hợp đồng cho phép trễ | Chờ đồng bộ, **không coi là dữ liệu đã hiện diện** |
| **OVERDUE_LAG** | Replica giữ đúng bản cũ nhưng latest update quá SLA | Vi phạm freshness/replication SLA; ưu tiên điều tra pipeline |
| **MISSING_OVERDUE** | Không có bản ghi replica và cửa sổ chờ đã hết | Lỗi bao phủ bản ghi/scope hoặc pipeline; cần đối soát |
| **CONFLICT_VALUE_AT_VERSION** | Replica khai báo version tồn tại ở nguồn nhưng giá trị không khớp ở version đó | Mâu thuẫn dữ liệu được quan sát; điều tra nguồn/transform/ghi |
| **UNKNOWN_VERSION_AHEAD** | Replica version lớn hơn nguồn snapshot được dùng đối soát | Nguồn snapshot có thể cũ hoặc version bị lệch; không tự sửa |
| **UNKNOWN_VERSION_NOT_FOUND** | Không tìm được dữ liệu lịch sử cho version replica | Chưa đủ chứng cứ để xét giá trị của replica |
| **UNKNOWN_INITIAL_HISTORY** | Chưa có replica nhưng thiếu mốc xuất hiện lần đầu hoặc baseline khởi tạo đáng tin | Không suy từ lần cập nhật mới nhất để kết luận chờ trong SLA |
| **UNKNOWN_TIME_ANOMALY** | Mốc commit/applied trong tương lai so với checked_at hoặc đồng hồ không đáng tin | Kiểm tra clock skew, timezone, thời điểm chụp |
| **UNKNOWN_AUTHORITY** | Nguồn thẩm quyền không xác định hoặc nhiều nguồn ghi tranh chấp | Tạm giữ kết luận tới khi có quy tắc ownership |

**Thứ tự kiểm tra rất quan trọng.** Trước tiên phải xét **version và dữ liệu lịch sử tại version đó**. Không được dán nhãn ACCEPTABLE_LAG chỉ vì nguồn vừa cập nhật nếu replica chứa giá trị sai ngay tại version cũ.

### 3.2. Ngưỡng SLA phụ thuộc mục đích

Một dashboard tồn kho dùng để nghiên cứu xu hướng có thể chấp nhận độ trễ vài phút. Một API xác nhận bán hàng khi số lượng còn 1 có thể cần đọc nguồn thẩm quyền hoặc cơ chế nhất quán mạnh hơn. Vì vậy:

- **SLA 5 phút** trong ví dụ là điều kiện bài tập, **không phải chuẩn chung**.
- Phân loại **ACCEPTABLE_LAG** nói rằng độ trễ còn nằm trong hạn được duyệt; không nói “có thể dùng an toàn cho mọi thao tác”.
- Nếu nhiều consumer có yêu cầu khác nhau, cần metric/điều kiện công bố riêng theo consumer hoặc nhóm quyết định.
- Khi thay SLA hoặc điều kiện scope, lưu **metric_version/rule_version** để không so sánh các tỷ lệ khác định nghĩa như một xu hướng duy nhất.

## 4. Tình huống dữ liệu: hệ thống tồn kho và bản sao phân tích

Giả định có **10 SKU** trong một kho, mỗi SKU có một chuỗi phiên bản nguồn tăng đơn điệu. Nguồn `inventory_source_versions` là **sổ cập nhật thẩm quyền**; replica `inventory_replica` là bản sao chưa chắc đã bắt kịp.

**Bối cảnh ví dụ:**

- **Thời điểm đánh giá:** 2026-11-05 **10:00:00 UTC** (tức 17:00 tại Việt Nam).
- **SLA đồng bộ:** tối đa **5 phút** kể từ lúc cập nhật nguồn được cam kết.
- **Đơn vị:** số lượng tồn kho, là số nguyên; mỗi SKU được đối chiếu riêng.
- **Scope:** 10 SKU nguồn đang hoạt động và bắt buộc phải có ở replica.
- **Điều kiện hợp lệ:** chuỗi version nguồn đáng tin, không đảo chiều, timestamps đã chuẩn hóa về UTC.
- **Quan hệ giá trị:** replica khai báo version v thì phải có quantity đúng bằng **source quantity ở version v**.
- **Trường hợp thiếu:** replica không có dòng vẫn nằm trong mẫu số các SKU bắt buộc; không tự coi là PASS.

### 4.1. Snapshot quan sát

| SKU | Latest source (version, qty) | Source commit mới nhất UTC | Replica (version, qty) | Phân loại kỳ vọng |
|---|---|---|---|---|
| P101 | v3, 12 | 09:57 | v2, 15 | **ACCEPTABLE_LAG**: 3 phút, v2 đúng lịch sử |
| P102 | v2, 20 | 09:50 | v1, 25 | **OVERDUE_LAG**: 10 phút |
| P103 | v4, 40 | 09:54 | v4, 44 | **CONFLICT_VALUE_AT_VERSION** |
| P104 | v1, 7 | 09:40 | v1, 7 | **CONSISTENT** |
| P105 | v1, 8 | 09:59 | Chưa có dòng | **WAITING_INITIAL_WITHIN_SLA**: mới tạo 1 phút |
| P106 | v1, 11 | 09:45 | Chưa có dòng | **MISSING_OVERDUE**: 15 phút |
| P107 | v3, 5 | 09:58 | v2, 999 | **CONFLICT_VALUE_AT_VERSION**: source v2 = 6 |
| P108 | v2, 9 | 09:55 | v1, 13 | **ACCEPTABLE_LAG**: đúng ranh giới 5 phút |
| P109 | v2, 14 | 09:49 | v3, 14 | **UNKNOWN_VERSION_AHEAD** |
| P110 | v2, 30 | 09:55 | v2, 30 | **CONSISTENT** |

Một lần đối chiếu **giá trị mới nhất nguồn với replica** sẽ báo sai khác ở P101, P102, P103, P107 và P108; riêng P109 **bằng giá trị nhưng khác version**, không thể xem đã bắt kịp. Chỉ **P103 và P107** đã có bằng chứng **mâu thuẫn giá trị tại một version đã biết**. P102 là bản sao **trễ quá hạn**, còn P109 **chưa đủ bằng chứng**.

### 4.2. Tính tay các số liệu

Tập 10 SKU được phân hoạch như sau:

| Nhóm | SKU | Số lượng |
|---|---|---:|
| CONSISTENT | P104, P110 | **2** |
| ACCEPTABLE_LAG | P101, P108 | **2** |
| WAITING_INITIAL_WITHIN_SLA | P105 | **1** |
| OVERDUE_LAG | P102 | **1** |
| MISSING_OVERDUE | P106 | **1** |
| CONFLICT_VALUE_AT_VERSION | P103, P107 | **2** |
| UNKNOWN_VERSION_AHEAD | P109 | **1** |
| **Tổng** | | **10** |

Có **2 SKU xác nhận đã đồng bộ đúng phiên bản mới nhất**; **3 SKU đang chờ trong hạn được phép** (hai bản sao cũ đúng giá trị lịch sử và một dòng khởi tạo chưa tới); **4 SKU cần xử lý** (hai mâu thuẫn giá trị, hai vi phạm chậm/thiếu quá hạn); **1 SKU chưa phân loại chắc chắn**.

Nếu xây dashboard “tỷ lệ nguồn và bản sao đang giống nhau”, phải định nghĩa rõ: **2/10 = 20%** là mức bắt kịp được chứng minh, **không phải** tỷ lệ dữ liệu chính xác của toàn bộ replica và cũng **không phải** tuyên bố 80% là mâu thuẫn dữ liệu. Một metric khác có thể báo **3/10 = 30%** đang chờ trong SLA; không được cộng nhóm “chờ” vào “CONSISTENT” rồi gọi tất cả là đã đồng bộ.

## 5. Thực hành PostgreSQL: phân loại khác biệt theo version và SLA

Bài thực hành dùng **PostgreSQL** và bảng tạm. Bộ dữ liệu là giả lập, có thể chạy trên môi trường thử nghiệm không cần bảng production.

### 5.1. Tạo lịch sử nguồn và bản sao hiện tại

~~~sql
CREATE TEMP TABLE inventory_source_versions (
    sku          text NOT NULL,
    version_no   integer NOT NULL CHECK (version_no >= 1),
    quantity     integer NOT NULL,
    committed_at timestamptz NOT NULL,
    PRIMARY KEY (sku, version_no)
);

CREATE TEMP TABLE inventory_replica (
    sku          text PRIMARY KEY,
    version_no   integer NOT NULL,
    quantity     integer NOT NULL,
    applied_at   timestamptz NOT NULL
);

INSERT INTO inventory_source_versions
    (sku, version_no, quantity, committed_at)
VALUES
    ('P101', 1, 18, TIMESTAMPTZ '2026-11-05 09:30:00+00'),
    ('P101', 2, 15, TIMESTAMPTZ '2026-11-05 09:52:00+00'),
    ('P101', 3, 12, TIMESTAMPTZ '2026-11-05 09:57:00+00'),

    ('P102', 1, 25, TIMESTAMPTZ '2026-11-05 09:38:00+00'),
    ('P102', 2, 20, TIMESTAMPTZ '2026-11-05 09:50:00+00'),

    ('P103', 1, 60, TIMESTAMPTZ '2026-11-05 09:20:00+00'),
    ('P103', 2, 50, TIMESTAMPTZ '2026-11-05 09:30:00+00'),
    ('P103', 3, 45, TIMESTAMPTZ '2026-11-05 09:45:00+00'),
    ('P103', 4, 40, TIMESTAMPTZ '2026-11-05 09:54:00+00'),

    ('P104', 1,  7, TIMESTAMPTZ '2026-11-05 09:40:00+00'),

    ('P105', 1,  8, TIMESTAMPTZ '2026-11-05 09:59:00+00'),

    ('P106', 1, 11, TIMESTAMPTZ '2026-11-05 09:45:00+00'),

    ('P107', 1, 10, TIMESTAMPTZ '2026-11-05 09:20:00+00'),
    ('P107', 2,  6, TIMESTAMPTZ '2026-11-05 09:50:00+00'),
    ('P107', 3,  5, TIMESTAMPTZ '2026-11-05 09:58:00+00'),

    ('P108', 1, 13, TIMESTAMPTZ '2026-11-05 09:45:00+00'),
    ('P108', 2,  9, TIMESTAMPTZ '2026-11-05 09:55:00+00'),

    ('P109', 1, 15, TIMESTAMPTZ '2026-11-05 09:42:00+00'),
    ('P109', 2, 14, TIMESTAMPTZ '2026-11-05 09:49:00+00'),

    ('P110', 1, 33, TIMESTAMPTZ '2026-11-05 09:40:00+00'),
    ('P110', 2, 30, TIMESTAMPTZ '2026-11-05 09:55:00+00');

INSERT INTO inventory_replica
    (sku, version_no, quantity, applied_at)
VALUES
    ('P101', 2,  15, TIMESTAMPTZ '2026-11-05 09:52:30+00'),
    ('P102', 1,  25, TIMESTAMPTZ '2026-11-05 09:40:00+00'),
    ('P103', 4,  44, TIMESTAMPTZ '2026-11-05 09:54:30+00'),
    ('P104', 1,   7, TIMESTAMPTZ '2026-11-05 09:40:30+00'),
    ('P107', 2, 999, TIMESTAMPTZ '2026-11-05 09:50:30+00'),
    ('P108', 1,  13, TIMESTAMPTZ '2026-11-05 09:46:00+00'),
    ('P109', 3,  14, TIMESTAMPTZ '2026-11-05 09:49:30+00'),
    ('P110', 2,  30, TIMESTAMPTZ '2026-11-05 09:55:30+00');
~~~

**P105 và P106 cố ý không có dòng ở `inventory_replica`.** Nếu chỉ lấy dữ liệu từ replica bằng INNER JOIN, chúng sẽ biến mất khỏi phép đo. Do đó, truy vấn phải bắt đầu từ **danh sách SKU nguồn kỳ vọng**.

Mẫu giả định mỗi SKU có đúng một dòng cho mỗi version; các cột kiểm tra ràng buộc giúp minh họa, nhưng trong hệ thống thật **landing/raw vẫn cần giữ bản ghi lỗi, trùng/xung đột** để đánh giá uniqueness và completeness trước khi tạo tập canonical. Không thể chỉ profiling bảng đã được database lọc sạch mọi lỗi.

### 5.2. Chọn bản mới nhất theo version, không theo thời gian nhận

~~~sql
SELECT DISTINCT ON (sku)
    sku, version_no, quantity, committed_at
FROM inventory_source_versions
ORDER BY sku, version_no DESC;
~~~

Câu truy vấn chọn version mới nhất theo **số thứ tự logic đã xác minh**. Nếu version không tăng đơn điệu, có migration reset số, hoặc nhiều writer dùng version không so sánh được, phải có quy tắc giải quyết riêng. `MAX(ingested_at)` **không thay thế được** version đáng tin.

### 5.3. Phân loại trạng thái từng SKU

Dùng một thời điểm đánh giá cố định, thay vì lấy `now()` nhiều lần trong phép truy vấn dài. Giả định `committed_at` và `applied_at` đáng tin, thống nhất UTC, và bản replica biểu diễn đúng version được khai báo.

~~~sql
CREATE TEMP VIEW consistency_assessment AS
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-05 10:00:00+00' AS checked_at,
        interval '5 minutes' AS max_lag
),
latest_source AS (
    SELECT DISTINCT ON (sku)
        sku, version_no, quantity, committed_at
    FROM inventory_source_versions
    ORDER BY sku, version_no DESC
),
first_source AS (
    SELECT DISTINCT ON (sku)
        sku, version_no, committed_at
    FROM inventory_source_versions
    ORDER BY sku, version_no ASC
),
joined AS (
    SELECT
        s.sku,
        s.version_no AS latest_version,
        s.quantity AS latest_quantity,
        s.committed_at AS latest_committed_at,
        init.version_no AS first_version,
        init.committed_at AS first_committed_at,
        r.version_no AS replica_version,
        r.quantity AS replica_quantity,
        r.applied_at AS replica_applied_at,
        hist.quantity AS historical_quantity_at_replica_version,
        hist.committed_at AS historical_committed_at_replica_version,
        hist.version_no AS historical_version_found,
        p.checked_at,
        p.max_lag
    FROM latest_source AS s
    JOIN first_source AS init ON init.sku = s.sku
    CROSS JOIN params AS p
    LEFT JOIN inventory_replica AS r
      ON r.sku = s.sku
    LEFT JOIN inventory_source_versions AS hist
      ON hist.sku = r.sku
     AND hist.version_no = r.version_no
)
SELECT
    *,
    checked_at - latest_committed_at AS latest_update_age,
    CASE
        WHEN latest_committed_at > checked_at
          OR first_committed_at > checked_at
          OR replica_applied_at > checked_at
            THEN 'UNKNOWN_TIME_ANOMALY'
        WHEN replica_version IS NULL AND first_version <> 1
            THEN 'UNKNOWN_INITIAL_HISTORY'
        WHEN replica_version IS NULL
          AND checked_at - first_committed_at <= max_lag
            THEN 'WAITING_INITIAL_WITHIN_SLA'
        WHEN replica_version IS NULL
            THEN 'MISSING_OVERDUE'
        WHEN replica_version > latest_version
            THEN 'UNKNOWN_VERSION_AHEAD'
        WHEN historical_version_found IS NULL
            THEN 'UNKNOWN_VERSION_NOT_FOUND'
        WHEN replica_applied_at < historical_committed_at_replica_version
            THEN 'UNKNOWN_TIME_ANOMALY'
        WHEN replica_quantity IS DISTINCT FROM
             historical_quantity_at_replica_version
            THEN 'CONFLICT_VALUE_AT_VERSION'
        WHEN replica_version = latest_version
            THEN 'CONSISTENT'
        WHEN replica_version < latest_version
          AND checked_at - latest_committed_at <= max_lag
            THEN 'ACCEPTABLE_LAG'
        ELSE 'OVERDUE_LAG'
    END AS assessment
FROM joined;
~~~

**Thứ tự các nhánh có chủ đích:**

1. Thời gian bất thường bị phân loại UNKNOWN trước khi tính SLA.
2. Bản ghi replica vắng mặt được đánh giá bằng **mốc khởi tạo đầu tiên**; nếu lịch sử không có version 1 (hoặc baseline đã xác thực), trả UNKNOWN_INITIAL_HISTORY, không dùng latest update để che việc mất bản ghi lâu ngày.
3. Replica có version lớn hơn nguồn snapshot phải kiểm tra ngữ cảnh nguồn.
4. Phải tìm được **giá trị lịch sử tương ứng version của replica**.
5. Nếu giá trị ở phiên bản đó không khớp, ghi **CONFLICT** ngay cả khi nguồn mới cập nhật chưa quá SLA.
6. Nếu version và giá trị khớp latest, kết luận **CONSISTENT**; nếu chỉ giữ đúng lịch sử cũ, dùng SLA để phân loại **ACCEPTABLE_LAG/OVERDUE_LAG**.

Câu truy vấn này không đánh giá **propagation lag của những cập nhật đã áp dụng trước đó** và cũng không kiểm tra xung đột version ở log nguồn ngoài ràng buộc của bảng mẫu. Production cần bổ sung những phép kiểm đó theo hợp đồng.

Xem kết quả phân loại:

~~~sql
SELECT
    sku,
    latest_version, latest_quantity,
    replica_version, replica_quantity,
    historical_quantity_at_replica_version,
    latest_update_age,
    assessment
FROM consistency_assessment
ORDER BY sku;
~~~

Kỳ vọng: P101, P108 = ACCEPTABLE_LAG; P102 = OVERDUE_LAG; P103, P107 = CONFLICT_VALUE_AT_VERSION; P104, P110 = CONSISTENT; P105 = WAITING_INITIAL_WITHIN_SLA; P106 = MISSING_OVERDUE; P109 = UNKNOWN_VERSION_AHEAD.

### 5.4. Tổng hợp chỉ số không làm mờ ý nghĩa

~~~sql
WITH counts AS (
    SELECT
        count(*) AS eligible_skus,
        count(*) FILTER (
            WHERE assessment = 'CONSISTENT'
        ) AS confirmed_current,
        count(*) FILTER (
            WHERE assessment = 'ACCEPTABLE_LAG'
        ) AS accepted_lag,
        count(*) FILTER (
            WHERE assessment = 'WAITING_INITIAL_WITHIN_SLA'
        ) AS initial_waiting,
        count(*) FILTER (
            WHERE assessment = 'OVERDUE_LAG'
        ) AS overdue_lag,
        count(*) FILTER (
            WHERE assessment = 'MISSING_OVERDUE'
        ) AS missing_overdue,
        count(*) FILTER (
            WHERE assessment = 'CONFLICT_VALUE_AT_VERSION'
        ) AS value_conflicts,
        count(*) FILTER (
            WHERE assessment LIKE 'UNKNOWN_%'
        ) AS unknown_cases
    FROM consistency_assessment
)
SELECT *,
    round(
        100.0 * confirmed_current
        / nullif(eligible_skus, 0), 2
    ) AS confirmed_current_pct,
    round(
        100.0 * (accepted_lag + initial_waiting)
        / nullif(eligible_skus, 0), 2
    ) AS pending_within_sla_pct,
    round(
        100.0 * (overdue_lag + missing_overdue)
        / nullif(eligible_skus, 0), 2
    ) AS overdue_pct,
    round(
        100.0 * value_conflicts
        / nullif(eligible_skus, 0), 2
    ) AS conflict_pct
FROM counts;
~~~

Kết quả mong đợi:

| Số SKU | Đã bắt kịp | Chậm trong hạn | Chờ khởi tạo trong hạn | Trễ quá hạn | Thiếu quá hạn | Mâu thuẫn | Unknown |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **10** | **2** | **2** | **1** | **1** | **1** | **2** | **1** |

Tỷ lệ **confirmed_current = 20%**, **pending_within_sla = 30%**, **overdue = 20%**, **conflict = 20%**, **unknown = 10%**. Tổng là 100% vì mỗi SKU trong ví dụ được xếp **đúng một nhóm**.

Kiểm tra bất biến:

~~~text
Eligible = Confirmed current
         + Accepted lag + Initial waiting
         + Overdue lag + Missing overdue
         + Value conflicts + Unknown

10 = 2 + 2 + 1 + 1 + 1 + 2 + 1
~~~

Nếu một phân nhóm không được đếm, hoặc một SKU xuất hiện ở nhiều nhóm, tổng có thể sai. Đó là lỗi **hệ thống đo lường** cần sửa trước khi ra quyết định.

**Không dùng tỉ lệ 20% CONSISTENT làm “accuracy” của replica.** Nó chỉ có nghĩa 2/10 SKU đã chứng minh **đúng latest version và giá trị** tại thời điểm đánh giá. Accuracy tuyệt đối của số tồn kho còn cần đối chiếu thực tế nghiệp vụ nếu nguồn thẩm quyền có thể sai.

### 5.5. Truy vấn cảnh báo theo nguyên nhân

~~~sql
SELECT
    sku,
    assessment,
    latest_version,
    replica_version,
    latest_committed_at,
    replica_applied_at,
    latest_update_age
FROM consistency_assessment
WHERE assessment IN (
        'OVERDUE_LAG',
        'MISSING_OVERDUE',
        'CONFLICT_VALUE_AT_VERSION'
    )
ORDER BY assessment, sku;
~~~

Kết quả cảnh báo gồm **P102, P103, P106, P107**. Nên phân luồng:

- **P102:** kiểm tra connector, hàng đợi, offset, sự kiện version 2, trạng thái consumer và DLQ.
- **P106:** tìm nguyên nhân chưa có **bất kỳ bản ghi replica** cho SKU; kiểm tra bước initial load, filter và nguồn manifest.
- **P103:** cùng version 4 nhưng sai giá trị; so sánh raw event, mapping, cập nhật trực tiếp ngoài luồng hoặc lỗi cache.
- **P107:** replica ở version 2 nhưng giá trị không khớp **version 2 của nguồn**; sự sai này không được hợp thức hóa bởi cập nhật version 3 còn trong SLA.

Các nhãn ACCEPTABLE_LAG và WAITING_INITIAL_WITHIN_SLA vẫn cần theo dõi. Nếu lần đánh giá sau vẫn chưa hội tụ, chúng có thể chuyển thành OVERDUE hoặc MISSING_OVERDUE; không được coi “chờ trong SLA” là trạng thái kết thúc.

### 5.6. Kiểm tra sai lệch phân khúc và tập kỳ vọng

Truy vấn ở trên bắt đầu từ `latest_source` nên đếm **10 SKU nguồn có trong log**. Nếu có một SKU cần đo nhưng **không xuất hiện trong chính log nguồn**, nó sẽ biến mất khỏi mẫu số.

Khi sản phẩm dữ liệu yêu cầu phủ đủ SKU/kho/ngày, cần thêm **registry hoặc manifest độc lập** như:

~~~sql
-- Giả sử có bảng registry SKU bắt buộc từ master catalog:
-- SELECT c.sku, s.version_no
-- FROM required_inventory_skus AS c
-- LEFT JOIN latest_source AS s USING (sku);
~~~

Không tạo giả bảng trong ví dụ. Trong production, registry phải được xác định bởi chủ dữ liệu, có thời điểm hiệu lực, tình trạng kích hoạt và quy tắc scope. Trường hợp không có nguồn authoritative hoặc phiên bản không thể đối chiếu phải trả **UNKNOWN**, không tự nhận 100% consistency.

## 6. Thực hành Java 17: phân loại giống logic SQL

Một dịch vụ Java có thể nhận **source latest**, danh sách phiên bản lịch sử và trạng thái replica từ connector. Cần bảo đảm cùng snapshot, cùng SLA và cùng quy tắc phân loại với SQL.

Code dưới đây dùng `Instant` và `Duration`, không tự suy múi giờ từ chuỗi local. Chỉ so sánh các bản ghi **đã được xác thực khóa và version**. Giá trị quantity là số nguyên cho ví dụ; với tiền tệ hoặc giá cần kiểu `BigDecimal` và quy tắc làm tròn đã phê duyệt.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.Map;
import java.util.Objects;

public final class InventoryConsistencyInspector {
    public record SourceVersion(
        String sku, int version, long quantity, Instant committedAt
    ) {}

    public record ReplicaState(
        String sku, int version, long quantity, Instant appliedAt
    ) {}

    public enum Verdict {
        CONSISTENT,
        ACCEPTABLE_LAG,
        WAITING_INITIAL_WITHIN_SLA,
        OVERDUE_LAG,
        MISSING_OVERDUE,
        CONFLICT_VALUE_AT_VERSION,
        UNKNOWN_VERSION_AHEAD,
        UNKNOWN_VERSION_NOT_FOUND,
        UNKNOWN_INITIAL_HISTORY,
        UNKNOWN_TIME_ANOMALY
    }

    public static Verdict assess(
            SourceVersion latest,
            Map<Integer, SourceVersion> sourceHistory,
            ReplicaState replica,
            Instant checkedAt,
            Duration maxLag) {

        Objects.requireNonNull(latest, "latest");
        Objects.requireNonNull(sourceHistory, "sourceHistory");
        Objects.requireNonNull(checkedAt, "checkedAt");
        Objects.requireNonNull(maxLag, "maxLag");

        if (maxLag.isNegative()) {
            throw new IllegalArgumentException("SLA không được âm");
        }
        if (latest.sku() == null || latest.committedAt() == null) {
            throw new IllegalArgumentException("Thiếu nguồn/commit time");
        }

        if (latest.committedAt().isAfter(checkedAt)
                || (replica != null
                    && (replica.appliedAt() == null
                        || replica.appliedAt().isAfter(checkedAt)))) {
            return Verdict.UNKNOWN_TIME_ANOMALY;
        }

        Duration pendingAge =
            Duration.between(latest.committedAt(), checkedAt);

        if (replica == null) {
            SourceVersion first = sourceHistory.values().stream()
                .filter(v -> v != null && latest.sku().equals(v.sku()))
                .min(Comparator.comparingInt(SourceVersion::version))
                .orElse(null);
            // Bài học giả định version 1 là sự kiện tạo đầu tiên.
            // Production có thể dùng mốc bootstrap đã được xác thực.
            if (first == null || first.version() != 1
                    || first.committedAt() == null) {
                return Verdict.UNKNOWN_INITIAL_HISTORY;
            }
            if (first.committedAt().isAfter(checkedAt)) {
                return Verdict.UNKNOWN_TIME_ANOMALY;
            }
            Duration initialAge =
                Duration.between(first.committedAt(), checkedAt);
            return initialAge.compareTo(maxLag) <= 0
                ? Verdict.WAITING_INITIAL_WITHIN_SLA
                : Verdict.MISSING_OVERDUE;
        }

        if (!latest.sku().equals(replica.sku())) {
            throw new IllegalArgumentException(
                "Đã JOIN sai SKU nguồn/replica");
        }

        if (replica.version() > latest.version()) {
            return Verdict.UNKNOWN_VERSION_AHEAD;
        }

        SourceVersion corresponding = sourceHistory.get(replica.version());
        if (corresponding == null) {
            return Verdict.UNKNOWN_VERSION_NOT_FOUND;
        }
        if (!latest.sku().equals(corresponding.sku())
                || corresponding.version() != replica.version()) {
            throw new IllegalArgumentException(
                "Lịch sử nguồn không đúng SKU/version");
        }
        if (corresponding.committedAt() == null
                || replica.appliedAt().isBefore(corresponding.committedAt())) {
            return Verdict.UNKNOWN_TIME_ANOMALY;
        }

        if (replica.quantity() != corresponding.quantity()) {
            return Verdict.CONFLICT_VALUE_AT_VERSION;
        }

        if (replica.version() == latest.version()) {
            return Verdict.CONSISTENT;
        }

        return pendingAge.compareTo(maxLag) <= 0
            ? Verdict.ACCEPTABLE_LAG
            : Verdict.OVERDUE_LAG;
    }

    public static void main(String[] args) {
        Instant checked = Instant.parse("2026-11-05T10:00:00Z");
        Duration sla = Duration.ofMinutes(5);

        // P101: chậm 3 phút nhưng quantity ở v2 đúng với lịch sử.
        SourceVersion latest101 = new SourceVersion(
            "P101", 3, 12, Instant.parse("2026-11-05T09:57:00Z"));
        SourceVersion old101 = new SourceVersion(
            "P101", 2, 15, Instant.parse("2026-11-05T09:52:00Z"));
        ReplicaState rep101 = new ReplicaState(
            "P101", 2, 15, Instant.parse("2026-11-05T09:52:30Z"));

        Verdict p101 = assess(
            latest101, Map.of(2, old101, 3, latest101),
            rep101, checked, sla);
        if (p101 != Verdict.ACCEPTABLE_LAG) {
            throw new AssertionError("P101 phải là ACCEPTABLE_LAG");
        }

        // P103: cùng v4 nhưng giá trị khác nhau; không phải độ trễ.
        SourceVersion latest103 = new SourceVersion(
            "P103", 4, 40, Instant.parse("2026-11-05T09:54:00Z"));
        ReplicaState rep103 = new ReplicaState(
            "P103", 4, 44, Instant.parse("2026-11-05T09:54:30Z"));

        Verdict p103 = assess(
            latest103, Map.of(4, latest103),
            rep103, checked, sla);
        if (p103 != Verdict.CONFLICT_VALUE_AT_VERSION) {
            throw new AssertionError("P103 phải là CONFLICT");
        }

        // P102: giá trị v1 đúng lịch sử nhưng nguồn đã phát v2 từ 10 phút.
        SourceVersion latest102 = new SourceVersion(
            "P102", 2, 20, Instant.parse("2026-11-05T09:50:00Z"));
        SourceVersion old102 = new SourceVersion(
            "P102", 1, 25, Instant.parse("2026-11-05T09:38:00Z"));
        ReplicaState rep102 = new ReplicaState(
            "P102", 1, 25, Instant.parse("2026-11-05T09:40:00Z"));

        Verdict p102 = assess(
            latest102, Map.of(1, old102, 2, latest102),
            rep102, checked, sla);
        if (p102 != Verdict.OVERDUE_LAG) {
            throw new AssertionError("P102 phải là OVERDUE_LAG");
        }

        // P105 mới xuất hiện lần đầu trong nguồn 1 phút trước, chưa có replica.
        SourceVersion first105 = new SourceVersion(
            "P105", 1, 8, Instant.parse("2026-11-05T09:59:00Z"));
        Verdict p105 = assess(
            first105, Map.of(1, first105), null, checked, sla);
        if (p105 != Verdict.WAITING_INITIAL_WITHIN_SLA) {
            throw new AssertionError("P105 phải là WAITING_INITIAL_WITHIN_SLA");
        }

        // P106 có mặt ở nguồn 15 phút trước mà chưa có replica: quá SLA.
        SourceVersion first106 = new SourceVersion(
            "P106", 1, 11, Instant.parse("2026-11-05T09:45:00Z"));
        Verdict p106 = assess(
            first106, Map.of(1, first106), null, checked, sla);
        if (p106 != Verdict.MISSING_OVERDUE) {
            throw new AssertionError("P106 phải là MISSING_OVERDUE");
        }

        System.out.println("P101=" + p101);
        System.out.println("P103=" + p103);
        System.out.println("P102=" + p102);
        System.out.println("P105=" + p105);
        System.out.println("P106=" + p106);
    }
}
~~~

Kỳ vọng khi chạy:

~~~text
P101=ACCEPTABLE_LAG
P103=CONFLICT_VALUE_AT_VERSION
P102=OVERDUE_LAG
P105=WAITING_INITIAL_WITHIN_SLA
P106=MISSING_OVERDUE
~~~

**Giới hạn cần lưu ý:**

- Phương thức này giả định `sourceHistory` là lịch sử thẩm quyền cho đúng SKU và version; cần xác minh tính toàn vẹn và **version không bị reset**.
- Không kiểm tra mọi xung đột version ở raw log, duplicate event hoặc khoảng trống của stream. Những vấn đề đó cần được phát hiện ở bước profiling/ingestion.
- Một SKU có thể có nhiều kho hoặc nhiều tenant. Nếu SKU không duy nhất toàn cục, **khóa phải là (warehouse_id, sku)** hoặc khóa ghép tương ứng, không chỉ chuỗi SKU.
- SLA được đo từ commit mới nhất tới lúc kiểm tra đối với bản chưa bắt kịp, không phải thời gian lan truyền của từng sự kiện quá khứ.
- Đồng hồ, `source_committed_at`, `replica_applied_at` và snapshot phải đáng tin. Nếu không, phân loại UNKNOWN theo chính sách, không cố lấy hiệu thời gian rồi báo PASS.
- Với quyết định có hậu quả lớn, **ACCEPTABLE_LAG không tương đương dữ liệu mới nhất**. Service phải dùng nguồn phù hợp hoặc chính sách read-your-writes/stronger consistency khi cần.

## 7. Khi có nhiều nguồn cập nhật hoặc mô hình đồng bộ phức tạp

Ví dụ ở trên giả định **một nguồn thẩm quyền** và **version tăng đơn điệu** cho từng SKU. Nhiều hệ thống thực có nhiều writer và quan hệ thời gian phức tạp hơn.

### 7.1. Các tình huống không thể dùng một số version đơn giản

- Hai hệ thống cùng ghi giá/cấu hình khách hàng, không có owner duy nhất.
- Dữ liệu qua nhiều tuyến CDC và transform, mỗi tuyến có offset hoặc batch id khác nhau.
- Một hệ thống tổng hợp theo ngày nhưng hệ thống kia lưu sự kiện theo phút.
- Một bảng bị phân vùng theo tenant, các tenant có version độc lập.
- Sự kiện cập nhật đến sai thứ tự, retry sau khi đích đã ghi bản mới hoặc được phát lại khi backfill.
- Nguồn thay đổi giá trị theo **valid time** (thời điểm nghiệp vụ có hiệu lực) khác **transaction time** (lúc hệ thống ghi nhận).

Trong các trường hợp đó, cần:

1. Xác lập **nguồn thẩm quyền cho từng thuộc tính** hoặc quy tắc resolve conflict.
2. Định nghĩa **khóa đối tượng** và quan hệ ánh xạ giữa các phiên bản.
3. Dùng **event ID/aggregate version** hoặc vector clock/causal metadata khi thật sự cần nhận diện cập nhật đồng thời; không mặc định timestamp lớn hơn đồng nghĩa đúng.
4. Tách **trạng thái được hiệu lực nghiệp vụ** khỏi **trạng thái đã được hệ thống nhận**.
5. Lưu bằng chứng **phiên bản, nguồn, thời điểm, lineage và thứ tự áp dụng** để người vận hành tái dựng sự kiện.

**Last-write-wins theo timestamp** có thể là một chính sách được phê duyệt, nhưng nếu đồng hồ lệch hoặc nguồn không có thứ tự nhân quả, nó có thể làm mất cập nhật hợp lệ. Không áp dụng LWW như cách giải quyết xung đột mặc định cho dữ liệu rủi ro cao.

### 7.2. Sự kiện đến sai thứ tự và replay

Một replica đã áp dụng version 6 mà lại nhận event version 5. Cách xử lý phụ thuộc loại update:

- **Full-state update:** có thể bỏ qua version cũ nếu phiên bản mới đã được xác nhận và quy tắc nguồn bảo đảm thứ tự.
- **Delta event:** không thể luôn bỏ qua version 5; nếu v6 là delta phụ thuộc v5, thiếu v5 làm state sai. Cần cơ chế sequence gap, buffer, replay và checkpoint.
- **Idempotency:** cùng event_id có payload giống nhau không nên áp dụng side effect nhiều lần; cùng event_id nhưng payload khác nhau cần báo xung đột.
- **Snapshot bootstrap:** một snapshot đã được ký nhận ở version 100 có thể thay cho việc replay 1–99 nếu hợp đồng xác nhận snapshot đầy đủ và nhất quán.

Không dùng **INSERT ... ON CONFLICT UPDATE** không điều kiện để ghi đè event version cao bằng version thấp. Nếu có thao tác upsert, điều kiện kiểm tra version, quy tắc event và transaction phải được thiết kế rõ.

## 8. Đo lường consistency và độ trễ một cách đúng nghĩa

Một dashboard DQ nên lưu **nhiều chỉ số riêng**, tránh gọi mọi sai khác là “không nhất quán”.

| Metric | Tử số / mẫu số gợi ý | Diễn giải |
|---|---|---|
| **Confirmed-current rate** | SKU có replica khớp latest source cả version và value / tất cả SKU đủ điều kiện | Đã bắt kịp và khớp trong snapshot đối soát |
| **Acceptable-lag rate** | SKU giữ đúng giá trị tại version cũ, latest còn trong SLA / SKU đủ điều kiện | Chậm nhưng chưa quá hạn |
| **Initial-wait rate** | SKU chưa có replica, nguồn mới trong SLA và hợp đồng cho phép / SKU đủ điều kiện | Chưa có dữ liệu, không coi đã hợp lệ để dùng |
| **Overdue replication rate** | SKU chậm/thiếu quá SLA / SKU đủ điều kiện | Lỗi vận hành đồng bộ |
| **Same-version conflict rate** | SKU có value sai tại version nguồn đã biết / SKU đủ điều kiện | Mâu thuẫn cần điều tra |
| **Unknown rate** | SKU chưa đủ history/version/timestamp/authority / SKU đủ điều kiện | Mức độ thiếu bằng chứng |
| **Applied propagation latency** | Phân vị thời gian applied_at − committed_at cho các event cùng version đã áp dụng | Độ trễ thực tế của cập nhật hoàn thành |
| **Missing event/sequence gap rate** | Entity/luồng có version hoặc event bị mất / tập cần kiểm chứng | Khả năng tái dựng và hội tụ |
| **Quarantine/backfill count** | Số bản ghi lỗi, số khôi phục, số replay thành công | Hiệu quả xử lý sự cố |

Khi muốn đo **consistency của bản sao đang tồn tại**, mẫu số có thể là **SKU đã có replica và đủ lịch sử nguồn**; nhưng cần **báo đồng thời coverage** trên mọi SKU kỳ vọng. Nếu chỉ chọn những dòng đã có đủ hai phía, lỗi P105/P106 tự biến mất và tỷ lệ có thể bị nâng giả.

Tất cả báo cáo phải có **scope, nguồn, grain, rule_version, cửa sổ, checked_at, watermark, số P/F/UNKNOWN và đơn vị**. Khi D=0, tỷ lệ là **N/A**, không phải 100%.

### 8.1. Đừng nhầm độ trễ đo được với thời điểm chốt

Giả sử event mới được commit lúc 09:58, đến 10:00 replica chưa có. Tuổi sự kiện đang chờ là **2 phút**; nếu SLA 5 phút, chưa phải lỗi quá hạn. Đến 10:06 vẫn chưa có, tuổi sự kiện là **8 phút** và phải cảnh báo.

Nếu event được áp dụng lúc 10:04, propagation lag hoàn thành là **6 phút**, tức **vi phạm SLA** dù lần kiểm tra lúc 10:05 thấy version và value đã bắt kịp. Cần lưu **lịch sử áp dụng event**, không chỉ snapshot hiện tại, để phát hiện các vi phạm đã tự khắc phục trước lần lấy mẫu.

### 8.2. Cửa sổ sự kiện và dữ liệu đến muộn

- Đánh giá theo **event time** để biết cập nhật nào thuộc khoảng nghiệp vụ.
- Dùng **ingestion/applied time** để biết replication xử lý muộn.
- Dùng **checked_at** là thời điểm kiểm tra để tính thời gian chờ hiện tại.
- Dùng **watermark/grace period** để phân biệt các bản ghi đang trong thời hạn đến muộn với bản ghi đã quá hạn.
- Với kết quả tạm thời, lưu **PROVISIONAL**. Sau khi backfill hoặc xác nhận kết thúc cửa sổ, có thể xuất **FINAL** hoặc revision; không ghi đè âm thầm lịch sử.

Nếu không có heartbeat/manifest của nguồn, một replica đứng yên **có thể trông như không có cập nhật mới**. Cần chỉ số **source activity, connector health, last successful batch và expected entity coverage** để không kết luận “tất cả đã nhất quán” từ việc không nhìn thấy event.

## 9. Phát hiện bất thường và phản ứng trong pipeline

~~~mermaid
flowchart TD
    A["Nguồn thẩm quyền<br/>event/version/commit time"] --> B["Raw + manifest nguồn"]
    B --> C["CDC / queue / transform"]
    C --> D["Replica / data product"]
    B --> E["Đối soát latest và lịch sử từng version"]
    D --> E
    E --> F{"Phân loại theo version, value và SLA"}
    F -->|CONSISTENT| G["Cho phép consumer phù hợp"]
    F -->|ACCEPTABLE_LAG| H["Theo dõi đến khi bắt kịp"]
    F -->|OVERDUE / MISSING| I["Cảnh báo + kiểm tra pipeline"]
    F -->|CONFLICT| J["Quarantine + điều tra giá trị"]
    F -->|UNKNOWN| K["Bổ sung bằng chứng/authority"]
    I --> L["Replay/backfill có idempotency"]
    J --> L
    K --> L
    L --> E
~~~

### 9.1. Phân loại mã lỗi theo khả năng xử lý

| Mã | Gợi ý nguyên nhân | Hành động |
|---|---|---|
| ACCEPTABLE_LAG | Hàng đợi đang trong SLA | Không ghi nhãn conflict; tiếp tục theo dõi, kiểm tra hội tụ |
| OVERDUE_LAG | Consumer dừng, backlog, lỗi offset, DLQ | Kiểm tra connector, checkpoint, replay và freshness |
| MISSING_OVERDUE | Bootstrap thiếu SKU, filter sai, mất event | Đối soát manifest, backfill những khóa thiếu |
| CONFLICT_VALUE_AT_VERSION | Mapping sai, upsert lỗi, sửa tay, key join nhầm | Quarantine và so raw/source version/target, không ép sửa |
| UNKNOWN_VERSION_AHEAD | Source snapshot trễ, replica tham chiếu môi trường khác | Đồng bộ mốc chụp, xác minh lineage/version |
| UNKNOWN_VERSION_NOT_FOUND | Lịch sử bị cắt, thiếu nguồn tham chiếu | Lấy snapshot authoritative ở version phù hợp |
| UNKNOWN_TIME_ANOMALY | Clock skew, timezone sai, event time bị nhầm | Kiểm tra đồng hồ và semantic của timestamp |
| DUPLICATE_OR_CONFLICTING_EVENT | Retry, duplicate key, nhiều writer | Dedup theo event_id, không mất bằng chứng xung đột |
| UNKNOWN_AUTHORITY | Hai hệ thống cùng tự nhận là nguồn chuẩn | Xác lập ownership và quy tắc resolve trước khi kết luận |

Quarantine cần giữ **raw event hoặc tham chiếu**, entity key, version, committed_at, applied_at, checked_at, mã lỗi, rule_version, source_service và trạng thái xử lý. Với dữ liệu nhạy cảm, tránh đưa giá trị trực tiếp vào log không được kiểm soát.

### 9.2. Chính sách hành động theo mức rủi ro

| Consumer | Có nên sử dụng replica đang ACCEPTABLE_LAG? | Lý do |
|---|---|---|
| Dashboard tổng hợp xu hướng nhiều ngày | Có thể, nếu công bố freshness và phạm vi | Trễ vài phút có thể chưa ảnh hưởng quyết định |
| Cảnh báo tồn kho gần hết | Tùy SLA, biên an toàn và ngưỡng cảnh báo | Chênh một vài đơn vị có thể ảnh hưởng vận hành |
| Quyết định bán SKU chỉ còn 1 đơn vị | Thường cần đọc nguồn thẩm quyền hoặc cơ chế giữ chỗ có nhất quán mạnh hơn | Tránh bán vượt kho |
| Đối soát thanh toán, hoàn tiền, bảo mật | Cần tiêu chí nghiêm ngặt riêng; có thể phải chặn khi UNKNOWN | Chậm và sai khác có thể gây hậu quả lớn |
| Bảng dữ liệu phân tích chưa chốt kỳ | Có thể công bố PROVISIONAL với watermark rõ | Người đọc biết kết quả chưa hoàn tất |

Không lấy một ngưỡng kỹ thuật duy nhất cho mọi người dùng dữ liệu. Việc một nhóm chấp nhận độ trễ 5 phút không phải bằng chứng rằng dữ liệu đủ chính xác hoặc đủ mới cho một hành động khác.

## 10. Bài tập thực hành

### Bài 1 — Phân biệt mâu thuẫn và chậm đồng bộ

Tại 10:00 UTC, nguồn version 8 = 120 cam kết lúc 09:58, replica vẫn version 7 = 130. Lịch sử nguồn xác nhận version 7 = 130. SLA là 5 phút. Phân loại và giải thích điều gì **chưa** được khẳng định.

### Bài 2 — Bản sao sai ngay tại phiên bản cũ

Nguồn version 5 = 40 cam kết 09:59, replica version 4 = **999**. Nguồn lịch sử version 4 = **42**. SLA 10 phút. Đây là ACCEPTABLE_LAG hay CONFLICT? Vì sao thời gian mới cập nhật không thể miễn lỗi?

### Bài 3 — Đọc bộ số liệu 10 SKU

Với ví dụ mục 4, tính số lượng và tỷ lệ:

1. Đã chứng minh bắt kịp latest version.
2. Chờ trong SLA (gồm đang giữ bản cũ đúng và khởi tạo chưa có dòng).
3. Quá SLA đồng bộ (kể cả thiếu bản ghi).
4. Mâu thuẫn tại version có nguồn đối chiếu.
5. UNKNOWN.

### Bài 4 — Độ trễ thực tế khác tuổi bản cập nhật đang chờ

Source commit v12 lúc 10:00. Replica áp dụng v12 lúc 10:07. SLA 5 phút. Phép kiểm lúc 10:04 chưa thấy v12, phép kiểm lúc 10:08 đã thấy v12 đúng giá trị. Nêu kết quả của từng lần kiểm và kết luận cho propagation lag đã hoàn thành.

### Bài 5 — Bản chụp nguồn bị trễ

Replica ghi version 12 nhưng nguồn snapshot chỉ có version 11. Một người đề nghị gắn nhãn “replica bị sai vì version vượt nguồn”. Bạn phản biện thế nào và cần những bằng chứng gì?

### Bài 6 — Mô hình đồng bộ với nhiều bản sao

Một khách hàng được cập nhật địa chỉ tại nguồn A, sau đó nguồn B chỉnh cùng địa chỉ trong lúc mất kết nối. Hai bên đều có `updated_at` nhưng đồng hồ không đồng bộ. Có được dùng “timestamp lớn hơn thắng” không? Hãy đề xuất bước xác lập authority, version, metadata nhân quả và xử lý xung đột.

### Bài 7 — Thiết kế metric cho một pipeline thật

Hãy thiết kế ít nhất ba metric riêng: **consistency cùng version**, **replication SLA** và **unknown history coverage**. Mỗi metric phải có grain, scope, tử số/mẫu số, ngưỡng, nguồn, owner, hành động và cách lưu lịch sử.

### Đáp án gợi ý

1. **ACCEPTABLE_LAG**: bản cũ đúng version 7; latest commit mới 2 phút, chưa vượt SLA. Không chứng minh replica đã bắt kịp hoặc đủ mới cho mọi quyết định.
2. **CONFLICT_VALUE_AT_VERSION**: replica tự nhận version 4 nhưng giá trị 999 khác chuẩn version 4 = 42. Cửa sổ SLA chỉ cho phép bản sao *cũ đúng*, không cho phép giá trị sai ở cùng version.
3. CONSISTENT **2/10 = 20%**; chờ trong SLA **3/10 = 30%**; quá hạn **2/10 = 20%**; conflict **2/10 = 20%**; unknown **1/10 = 10%**. Nhóm chờ trong SLA không được gọi là “đã cập nhật”.
4. Lúc 10:04, bản chưa đến vẫn trong SLA (**4 phút**). Lúc 10:08, bản đã bắt kịp và giá trị đúng (**CONSISTENT**), nhưng propagation lag lịch sử là **7 phút > 5 phút**, nên cập nhật đó **đã vi phạm SLA**. Snapshot hiện tại không thay thế lịch sử latency.
5. Đây là **UNKNOWN_VERSION_AHEAD** đến khi xác minh snapshot nguồn có đầy đủ không, version cùng namespace không, có đổi nguồn/tenant/migration không, lịch sử log và thời gian chụp hai phía.
6. Không dùng LWW như mặc định khi đồng hồ lệch. Cần xác lập nguồn thẩm quyền/quy tắc merge, version hoặc causal metadata, log thay đổi và quy trình giải quyết xung đột có audit.
7. Ví dụ: `SAME_VERSION_VALUE_CONSISTENCY` = số entity khớp giá trị tại version được xác minh / entity có cả replica và nguồn lịch sử phù hợp; `REPLICATION_SLA_BREACH` = số entity quá SLA / entity phải được đồng bộ trong kỳ; `UNKNOWN_HISTORY_RATE` = số entity thiếu căn cứ version/authority / entity phải đối soát. Báo đồng thời coverage trên tổng entity kỳ vọng để tránh mẫu số co lại.

## 11. Checklist áp dụng vào dự án

- [ ] Đã xác định **consumer, quyết định và mức độ trễ có thể chấp nhận**, không áp cùng SLA cho mọi trường hợp.
- [ ] Có **nguồn thẩm quyền**, đúng entity key/grain và registry của tập đối tượng kỳ vọng.
- [ ] Có **version/sequence đáng tin** và biết cách phát hiện reset, gap, duplicate, out-of-order.
- [ ] Phân biệt **event time, commit time, applied time, checked_at** và timezone.
- [ ] Đã kiểm tra **value tại chính version của replica** trước khi gán nhãn chậm hoặc mâu thuẫn.
- [ ] Có các nhãn riêng **CONSISTENT, ACCEPTABLE_LAG, WAITING, OVERDUE, MISSING, CONFLICT, UNKNOWN**.
- [ ] Không xem **within-SLA** là bằng chứng replica đã bắt kịp hoặc phù hợp với quyết định cần dữ liệu mới nhất.
- [ ] Có **SLA và toán tử ranh giới** rõ ràng (ví dụ **≤ 5 phút** là trong hạn).
- [ ] Theo dõi **propagation lag hoàn thành** cùng **tuổi cập nhật đang chờ**, không gộp hai phép đo.
- [ ] Có **P/F/UNKNOWN, mẫu số, số dòng thiếu, source coverage và snapshot lineage**.
- [ ] Kiểm tra **quarantine, replay, idempotency, watermark, late arrivals** và không làm mất lịch sử.
- [ ] Có **rule version, lịch sử metric, owner, ngưỡng và hành động** khi vi phạm hoặc không đủ bằng chứng.
- [ ] Đã lưu ý **consistency không thay thế accuracy, validity, completeness hay timeliness**.

**Kết luận:** Phân biệt mâu thuẫn dữ liệu và độ trễ đồng bộ được chấp nhận đòi hỏi **so đúng đối tượng, đúng phiên bản, đúng thời điểm và đúng nguồn thẩm quyền**. Một replica giữ giá trị lịch sử chính xác nhưng chưa bắt kịp có thể được chờ trong SLA, còn replica sai giá trị ngay tại phiên bản nó khai báo là mâu thuẫn cần xử lý, dù cập nhật mới chỉ vừa phát sinh. Khi kết hợp lịch sử nguồn, đối soát SQL/Java, chỉ số riêng cho trễ/mâu thuẫn/UNKNOWN và giám sát pipeline, nhóm DATA_QUALITY có thể tránh cảnh báo giả mà vẫn không bỏ sót những sai lệch đe dọa quyết định nghiệp vụ.
