# Đo chất lượng theo dataset, miền nghiệp vụ và mức ảnh hưởng

## 1. Đo để quyết định, không chỉ tạo một điểm tổng

Một dataset có tỷ lệ lỗi nhỏ vẫn có thể chặn một sản phẩm quan trọng. Một miền có hàng triệu sự kiện hợp lệ có thể che lỗi trong vài chục đơn hàng cần được xử lý chính xác. Nhiều test fail cũng có thể cùng nói về một nhóm record, nên cộng số lỗi không phản ánh số đối tượng thực sự bị ảnh hưởng.

Bài tổ chức việc đo theo ba cấp:

| Cấp | Câu hỏi chính | Quyết định được hỗ trợ |
|---|---|---|
| Dataset | Có điều kiện nào không đạt, trong snapshot và population nào? | Sửa dữ liệu, cách ly, kiểm tra lại |
| Miền nghiệp vụ | Các sản phẩm và nghĩa vụ của miền có được đáp ứng? | Ưu tiên đầu tư, phối hợp owner, theo dõi SLO |
| Mức ảnh hưởng | Consumer, đối tượng và hành động nào có thể hoặc đã bị tác động? | Chặn công bố, xử lý sự cố, phục hồi đúng phạm vi |

Đối với nền tảng Data Engineering, các phép đo cần liên kết nguồn thu thập, model dbt, job Spark, kho dữ liệu/lakehouse và bản công bố thực tế. Một dashboard chất lượng không nên dừng ở danh sách test xanh/đỏ.

Sau bài, người học có thể:

- Định nghĩa đơn vị đo, phạm vi và mẫu số trước khi tổng hợp.
- Phân biệt số rule fail, số lần vi phạm và số record khác nhau.
- Tính micro/macro average chỉ khi có ý nghĩa.
- Tổng hợp miền mà không để dataset lớn che sản phẩm quan trọng.
- Đo coverage của bằng chứng và giữ UNKNOWN tách khỏi PASS.
- Ước lượng ảnh hưởng theo lineage, trường dữ liệu, partition và bản công bố.
- Lưu số liệu có thể giải thích, tái lập và dùng để hành động.

Dữ liệu, trọng số và mức ưu tiên trong bài do bài học tự đặt. Chúng không phải bảng xếp hạng hay chuẩn chất lượng mặc định.

## 2. Chất lượng là mức phù hợp với mục đích sử dụng

Một bảng được dùng cho nhiều consumer có thể có nhiều hợp đồng chất lượng. Thiếu customer ID ảnh hưởng trực tiếp tới tra cứu khách hàng, nhưng không nhất thiết ảnh hưởng cùng cách tới phép tổng theo currency.

Không nên suy rằng một dataset “95% tốt” là phù hợp cho mọi sản phẩm. Cần biết95% đo trên rule nào, population nào và phần còn lại gây hậu quả gì.

Khung chất lượng dữ liệu của Chính phủ Anh nhấn mạnh mức phù hợp với mục đích và việc ưu tiên theo nhu cầu người dùng. Các chiều chất lượng hỗ trợ đánh giá; chúng không thay quyết định sử dụng cụ thể. [Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework).

Một câu kết luận có thể kiểm chứng:

> Trong snapshot orders-r1 của ngày01/10 UTC,5/100 đơn hàng vi phạm ít nhất một trong ba rule đã chạy. Một rule accuracy bắt buộc chưa được đánh giá. Bản settlement phụ thuộc các trường lỗi đang bị chặn.

Câu này có ích hơn “orders quality=95%”, vì nó giữ phạm vi và giới hạn bằng chứng.

## 3. Ba registry cần có trước dashboard

| Registry | Nội dung tối thiểu | Thiếu nó sẽ dễ sai gì? |
|---|---|---|
| Dataset/ownership | Định danh, grain, domain owner, snapshot/partition | Ghép metric khác grain hoặc gửi sai owner |
| Quality obligations | Rule bắt buộc, scope, version, lịch đánh giá | Chỉ thấy rule đã chạy, bỏ sót rule chưa chạy |
| Consumer/lineage | Sản phẩm, input fields, partition/version và owner | Ước lượng impact chỉ bằng số bảng downstream |

Không bắt mọi tổ chức tạo ba dịch vụ mới. Có thể dùng catalog, manifest, dbt metadata và registry hiện có nếu các quan hệ cần thiết rõ ràng.

Định danh dataset cần ổn định hơn tên hiển thị:

```text
environment / platform / namespace / dataset
+ schema hoặc contract version
+ partition / snapshot
```

`orders` trong development và production không phải cùng đối tượng đo. Hai snapshot cùng ngày có thể chứa dữ liệu khác nhau.

Một dataset có owner chính để tránh đếm hai lần trong tổng theo ownership. Nó vẫn có thể phục vụ nhiều miền/consumer; quan hệ sử dụng đó cần một bảng riêng, không nhân bản metric gốc vào mọi domain rồi cộng tổng.

## 4. Một observation chất lượng cần những gì?

```text
dataset_id
snapshot_id / partition
domain_owner
grain
rule_id và rule_version
dimension
population_definition
as_of / event_window
numerator / denominator
failure_count
measurement_status
severity / release_policy
reference_version
query hoặc code_artifact
evidence_reference
observed_at
```

Không phải rule nào cũng có tỷ lệ. Một rule deadline có thể là boolean theo nghĩa vụ, một rule schema là so cấu trúc, một rule amount là chênh lệch theo đơn vị.

Với tỷ lệ, cần nêu mẫu số là:

- Record vật lý.
- Entity/key sau dedup.
- Các cell đủ điều kiện của một thuộc tính.
- Expected keys theo registry.
- Partition phải tồn tại.
- Nghĩa vụ sản phẩm phải công bố đúng hạn.
- Số phép kiểm tra đã được lên kế hoạch.

Các mẫu số này không thay thế nhau. Một tỷ lệ trên cell không phải tỷ lệ customer bị ảnh hưởng; một tỷ lệ trên test không phải tỷ lệ record sạch.

`observed_at` cho biết lúc phép đo chạy. `as_of` và snapshot cho biết trạng thái dữ liệu mà kết luận áp dụng. Chạy lại query vào ngày khác trên source mutable có thể cho kết quả khác nếu không chốt version.

## 5. Outcome, severity và impact là ba thuộc tính khác nhau

| Thuộc tính | Ví dụ | Câu hỏi |
|---|---|---|
| Outcome | PASS, FAIL, UNKNOWN, NOT_APPLICABLE | Có bằng chứng gì về điều kiện dữ liệu? |
| Severity/policy | Block, quarantine, warn, observe | Hệ thống phải phản ứng thế nào theo hợp đồng? |
| Impact | Có5 order có thể đi vào settlement; chưa công bố | Consumer nào bị tác động đến đâu? |

Một rule FAIL ở chế độ warn vẫn phát hiện vấn đề. Một rule UNKNOWN không chứng minh dữ liệu sai, nhưng có thể chặn công bố nếu đó là bằng chứng bắt buộc.

Ngược lại, một lỗi chỉ có một record vẫn có thể cần ưu tiên cao nếu liên quan quyết định quan trọng. Số lượng ít không tự làm severity thấp.

Không lấy state task/job thay outcome dữ liệu. Job query có thể chạy thành công và trả10 dòng vi phạm; task success chưa có nghĩa quality PASS. Query thất bại thì không được ghi failure_count0.

Nếu dùng boolean từ công cụ cũ, cần biết false là “rule tìm thấy lỗi” hay “không được thực thi/không đánh giá được”. Thiếu phân loại phải được giữ là chưa pass/unknown thay vì tự biến thành một lỗi dữ liệu cụ thể.

## 6. Đo ở cấp dataset theo chiều chất lượng

Một bảng báo cáo dataset nên là vector:

| Chiều | Tín hiệu | Phạm vi cần xác định |
|---|---|---|
| Completeness | Field populated, expected key coverage | Population nào được yêu cầu? |
| Uniqueness | Duplicate excess, conflict keys | Grain và quy tắc version/dedup |
| Validity | Parse/domain/range failures | Domain/đơn vị theo contract nào? |
| Consistency | Quan hệ/cross-field/cardinality | Reference/version/effective time |
| Timeliness | Delay/deadline/freshness | Đồng hồ và nơi usable |
| Accuracy | Match reference có thẩm quyền | Thuộc tính được xác minh và coverage |

Mỗi chiều có thể cần nhiều rule, nhưng số rule không phản ánh trực tiếp tầm quan trọng. Tách một rule thành10 test nhỏ không nên tự làm điểm domain thay đổi nếu ý nghĩa hợp đồng vẫn như cũ.

Nên trình bày cả:

```text
metric giá trị
numerator/denominator
status so threshold
coverage của required rules
mức ảnh hưởng và owner
```

Một trường được xác minh trên mẫu không được gắn nhãn accuracy100% cho toàn dataset. Một partition hoàn toàn thiếu có thể không xuất hiện trong query GROUP BY; bắt đầu từ registry nghĩa vụ để nhìn thấy nó.

## 7. Ba cách đếm lỗi thường bị nhầm

Giả sử một dataset có100 order và ba rule:

- Thiếu customer ID: O001–O004.
- Currency ngoài domain: O003–O005.
- Dấu amount mâu thuẫn status: O005.

Khi đó:

```text
số rule tìm thấy lỗi = 3
số lần vi phạm rule-record = 4 + 3 + 1 = 8
số order khác nhau có ít nhất một lỗi = 5
```

Đơn vị của ba con số khác nhau.

Tập record ảnh hưởng là phép hợp:

```text
affected_ids = failed_ids_rule_1
            UNION failed_ids_rule_2
            UNION failed_ids_rule_3
```

Không cộng8 rồi báo8 order lỗi. O003/O004 vi phạm hai rule, O005 vi phạm hai rule.

Cũng không lấy5/100 làm “mọi mặt quality95%”. Nó chỉ là tỷ lệ không có **lỗi đã quan sát ở tập rule này**. Nếu một rule accuracy chưa chạy, có thể còn vấn đề chưa biết trên các order khác.

Khi không có row-level evidence, chẳng hạn freshness fail ở cấp partition, không tự gán mọi row là sai. Ghi impact ở grain partition/product và nêu chưa biết record nào thực sự bị tác động.

## 8. Tổng hợp micro và macro có điều kiện

Với các dataset có cùng phép đo và mẫu số tương thích:

```text
micro_rate = tổng số đối tượng đạt / tổng số đối tượng được đo
macro_rate = trung bình các tỷ lệ dataset
```

Micro cho trọng lượng theo population. Macro cho mỗi dataset một trọng lượng bằng nhau. Không có cách nào tự là đáp án đúng cho mọi nhu cầu.

Chỉ pool khi:

- Cùng grain và định nghĩa condition.
- Population không chồng lấn hoặc đã dedup thực thể đúng.
- Cùng window/mức trưởng thành dữ liệu.
- Cùng cách xử lý UNKNOWN/exclusions.
- Có ý nghĩa đối với quyết định đang báo.

Không pool một triệu pageview với20 refund rồi gọi là “tỷ lệ giao dịch tốt”. Dataset lớn hơn sẽ che dataset nhỏ và grain cũng sai.

Nếu chỉ có tỷ lệ đã làm tròn mà không có numerator/denominator, không thể tính micro chính xác. Lưu counts gốc.

Đối với percentile độ trễ, không lấy trung bình p95 của các dataset rồi gọi là p95 toàn miền. Cần dữ liệu phân bố/bucket tương thích hoặc tính percentile đầu cuối theo population được yêu cầu.

## 9. Fixture: dataset nhỏ có thể mang rủi ro lớn

Tình huống tự đặt cho các snapshot ngày `2025-10-01`, được đánh giá cùng as-of. Không có mã/định danh cá nhân thực tế.

| Dataset | Miền owner | Grain | Population quan sát |
|---|---|---|---:|
| orders | commerce | Một order đã định danh | 100 |
| refunds | commerce | Một refund đã định danh | 20 |
| web_events | digital | Một web event | 10.000 |

Các population không được cộng như thể chúng là cùng một loại đối tượng.

Kết quả rule:

| Dataset | Rule | Thuộc tính ảnh hưởng | Outcome | Record evidence |
|---|---|---|---|---|
| orders | customer_present | customer_id | FAIL | O001,O002,O003,O004 |
| orders | currency_domain | currency | FAIL | O003,O004,O005 |
| orders | status_amount | amount | FAIL | O005 |
| orders | amount_accuracy | amount | UNKNOWN | Chưa có reference để đánh giá |
| refunds | refund_sign | amount | FAIL | R001,R002 |
| refunds | key_unique | refund_id | PASS | Không có lỗi trong scope |
| web_events | required_key | event_id | PASS | Không có lỗi trong scope |
| web_events | timestamp_valid | event_at | PASS | Không có lỗi trong scope |

Giả định key của ba dataset đã được định danh đủ để đếm. Các lỗi fixture gắn đúng snapshot, không phải union lỗi từ nhiều lần retry.

Một bảng quan hệ nghiệp vụ đã xác nhận:

```text
R001 -> order O005
R002 -> order O006
```

R001 và R002 là hai refund khác nhau. Mapping này chỉ dùng quy đổi đối tượng nghiệp vụ bị tác động; nó không làm hai refund trở thành cùng grain với một order.

Các consumer trực tiếp:

| Consumer | Input/field dùng | Mức quan trọng giả định | Trạng thái sử dụng |
|---|---|---|---|
| settlement | orders.amount/currency và refunds.amount | Critical | Candidate chưa công bố, bị chặn |
| customer_lookup | orders.customer_id | High | Bản serving hiện có thể chứa các ID lỗi |
| sales_summary | orders.amount/currency và refunds.amount | High | Candidate chưa công bố, bị giữ |
| traffic_dashboard | web_events.event_id/event_at | Standard | Đang phục vụ, rule đã đo đều đạt |

Hai consumer sau còn phục vụ:

```text
settlement -> finance_dashboard
sales_summary -> executive_dashboard
```

Mức quan trọng là policy của tình huống, không phải thang chuẩn cho mọi tổ chức. Không có dữ liệu số tiền thực tế bị thiệt hại hoặc số người đã đưa quyết định sai trong fixture.

## 10. Kết quả dataset và coverage của bằng chứng

| Dataset | Rule đã có PASS/FAIL | Rule bắt buộc theo registry | Measurement coverage | Distinct record có lỗi đã biết |
|---|---:|---:|---:|---:|
| orders | 3 | 4 | 75% | 5/100 |
| refunds | 2 | 2 | 100% | 2/20 |
| web_events | 2 | 2 | 100% | 0/10.000 |

Ở đây measurement coverage đếm rule obligations đã có outcome PASS hoặc FAIL. UNKNOWN không nằm trong tử số; PASS/FAIL đều là đã đo được. Nó không phải tỷ lệ rule đạt.

Orders có3 rule đã đo và cả3 đều FAIL; một rule accuracy UNKNOWN. Báo “95% record không có lỗi đã biết” phải đi kèm coverage75% và mức thiếu bằng chứng.

Nếu rule `amount_accuracy` chỉ chạy trên mẫu, cần thêm coverage của mẫu record. Một rule obligation được thực thi không tự có nghĩa100% population đã được kiểm chứng.

Status dataset không nên chỉ là một score. Với commerce, có điều kiện chặn và UNKNOWN bắt buộc, nên sản phẩm cần amount không được phát hành chỉ dựa trên tỷ lệ record có lỗi thấp.

## 11. Tổng hợp miền nghiệp vụ mà không che rủi ro

Một báo cáo commerce có thể ghi:

```text
dataset obligations: orders, refunds
required rule obligations: 6
measured PASS/FAIL: 5
UNKNOWN: 1
measurement coverage: 5/6 = 83,33%
dataset có lỗi đã quan sát: 2/2
sản phẩm quan trọng đang blocked: settlement
ảnh hưởng theo business order đã xác định: 6 orders
```

Sáu order trong dòng cuối là union:

```text
orders lỗi đã biết: O001,O002,O003,O004,O005
refund lỗi: R001->O005, R002->O006
union business orders: O001,O002,O003,O004,O005,O006
```

Không tính5+2=7 order. Có7 row references lỗi trên hai dataset, nhưng R001 cùng liên quan O005 đã có trong tập order lỗi.

Tỷ lệ6/? business orders bị tác động cần mẫu số riêng. Fixture chỉ cung cấp100 order observed và mapping hai refund, không cam kết đây là toàn population thực tế của miền. Có thể báo6 distinct orders identified; nếu dùng6/100 phải ghi rõ mẫu số observed orders của fixture và phạm vi liên kết.

Ở miền digital, hai required rules đều PASS trên web_events trong scope. Điều này không chứng minh accuracy của mọi thuộc tính web, vì registry chỉ yêu cầu hai rule đang xét.

Một tổng quan nhiều miền nên hiển thị song song:

| Miền | Coverage rule bắt buộc | Blocked critical products | Unknown bắt buộc | Known affected business entities |
|---|---|---|---|---|
| commerce | 5/6 | Có: settlement | amount_accuracy | 6 order đã định danh |
| digital | 2/2 | Không trong registry | 0 | 0 lỗi theo hai rule đã đo |

Không suy miền commerce “kém hơn” theo nghĩa quản trị chỉ vì có nhiều rule phát hiện lỗi. Miền đo sâu có thể nhìn thấy nhiều vấn đề hơn miền chưa có coverage tốt. Cần so trên hợp đồng tương thích.

## 12. Hai ví dụ tổng hợp số học

### Một phép pool không hợp lệ dù tính đúng số học

Nếu cộng observed clean theo ba dataset của fixture:

```text
(95 + 18 + 10.000) / (100 + 20 + 10.000)
= 10.113 / 10.120
≈ 99,93%
```

Con số đẹp không phải tỷ lệ chất lượng toàn tổ chức có ý nghĩa:

- Đơn vị order, refund và web event khác nhau.
- Tập rule khác nhau.
- Orders có accuracy UNKNOWN.
- Dataset lớn10.000 event che các sản phẩm commerce bị chặn.
- Các đối tượng có quan hệ chồng lấn qua refund→order.

Có thể trình bày phép tính này như phản ví dụ, không dùng nó để quyết định release hay xếp hạng miền.

### Một phép micro/macro hợp lệ về định nghĩa

Tình huống phụ độc lập: cùng một rule `customer_id_present`, cùng grain order, hai tập order A/B không chồng, cùng window và đều đo đủ.

| Tập | Orders | Missing customer | Populated |
|---|---:|---:|---:|
| A | 900 | 9 | 891 |
| B | 100 | 10 | 90 |

```text
A completeness = 891/900 = 99%
B completeness = 90/100 = 90%

micro = (891+90)/(900+100) = 98,1%
macro = (99%+90%)/2 = 94,5%
```

Micro mô tả tỷ lệ populated trên toàn1.000 order đã đo. Macro cho A/B trọng lượng bằng nhau, có thể hữu ích khi mỗi tập đại diện một đơn vị phục vụ cần theo dõi riêng.

Cả hai không giải thích mức ảnh hưởng của19 missing customer. Nếu10 lỗi củaB thuộc một sản phẩm critical, cần bảng impact riêng.

Hai tình huống không cộng dồn vào nhau. A/B là dữ liệu minh họa cách pool tương thích, không là hai dataset bổ sung của fixture chính.

## 13. Đo ảnh hưởng theo ba lớp bằng chứng

| Lớp ảnh hưởng | Bằng chứng | Cách báo |
|---|---|---|
| Tiềm năng theo dependency | Dataset/field lỗi có đường đi đến consumer | “Có thể ảnh hưởng”, cần xác nhận path/version |
| Xác nhận được dữ liệu đi vào output | Run lineage, partition, snapshot và field mapping | “Output version X dùng input lỗi này” |
| Quan sát hậu quả thực tế | Consumer access/action hoặc đối soát nghiệp vụ | “Đã có N hành động/kết quả sai được xác minh” |

Lineage graph cấp bảng thường chỉ hỗ trợ lớp đầu. Nếu consumer dùng mỗi order_id để đếm, lỗi customer_id không tự tác động phép tính đó. Nếu consumer join theo customer_id, lỗi đó có thể rất quan trọng.

Trong fixture:

- Settlement dùng amount/currency, nên known orders affected là O003/O004/O005.
- Hai refund R001/R002 cũng liên quan amount.
- Có5 row references trực tiếp, nhưng business-order union là O003/O004/O005/O006, gồm4 order.
- Amount accuracy UNKNOWN là một phần impact chưa biết, không biến thành0 affected.
- Customer lookup dùng customer_id, nên known affected orders là O001–O004.
- Traffic dashboard không có lỗi đã quan sát theo hai rule đang xét.

Settlement bị chặn trước publication. Có thể báo “4 order được xác định trong phạm vi input có thể tác động settlement; bản candidate bị chặn”. Không được báo đã có4 khoản chi sai hoặc thiệt hại bằng tổng amount, vì fixture không có bằng chứng đó.

Customer lookup có khả năng đang phục vụ snapshot lỗi. Cần xác nhận version/current serving và access để phân biệt exposure thực tế với dependency tiềm năng.

## 14. Không cộng impact qua các đường lineage

Một consumer có thể phụ thuộc cùng nguồn qua nhiều đường:

```mermaid
flowchart LR
    O["orders"] --> S["settlement"]
    O --> L["customer_lookup"]
    O --> A["sales_summary"]
    R["refunds"] --> S
    R --> A
    S --> F["finance_dashboard"]
    A --> E["executive_dashboard"]
```

Trong graph này, incident trên orders/refunds có thể chạm settlement và sales_summary, sau đó tới hai dashboard. Đếm số cạnh sẽ không bằng số consumer khác nhau.

Tập consumer ảnh hưởng cần dùng union theo consumer ID, có field/scope mapping nếu có. Với fixture, known affected consumers là5: settlement, customer_lookup, sales_summary, finance_dashboard, executive_dashboard. Không có traffic_dashboard.

Tập business entity cũng dùng union với mapping đã xác nhận. Không cộng mỗi dataset, mỗi rule, mỗi path thành một lần tác động mới lên cùng order.

Không nhân một lỗi upstream theo số bảng trung gian rồi gọi đó là số sự cố độc lập. Có thể có một root cause và nhiều biểu hiện downstream. Giữ cả incident/root-cause ID và affected output IDs để vừa nhóm sự cố vừa theo dõi phạm vi phục hồi.

Nếu lineage không đầy đủ, kết quả là “ít nhất những consumer đã biết” hoặc “scope chưa xác nhận”, không phải danh sách đầy đủ. Báo coverage lineage cùng mức tin cậy.

## 15. Mã tham chiếu: đếm lỗi, coverage và impact không trùng

Người học có thể lưu toàn khối thành `quality_by_domain_and_impact.py`, tự chạy bằng Python3.11. Mã dùng thư viện chuẩn, không kết nối catalog, dbt hoặc Spark.

Các key sets được tạo trong bộ nhớ để phép union và mapping nhìn rõ. Hệ production cần lưu/query bằng chứng phù hợp quy mô và quyền truy cập.

```python
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Dataset:
    name: str
    domain: str
    grain: str
    snapshot: str
    ids: frozenset[str]


@dataclass(frozen=True)
class Rule:
    name: str
    dataset: str
    column: str
    status: str
    failed_ids: frozenset[str] | None


DATASETS = {
    "orders": Dataset(
        "orders", "commerce", "order", "orders-r1",
        frozenset(f"O{i:03d}" for i in range(1, 101)),
    ),
    "refunds": Dataset(
        "refunds", "commerce", "refund", "refunds-r1",
        frozenset(f"R{i:03d}" for i in range(1, 21)),
    ),
    "web_events": Dataset(
        "web_events", "digital", "web_event", "web-r1",
        frozenset(f"W{i:05d}" for i in range(1, 10001)),
    ),
}
RULES = (
    Rule("customer_present", "orders", "customer_id", "FAIL",
         frozenset({"O001", "O002", "O003", "O004"})),
    Rule("currency_domain", "orders", "currency", "FAIL",
         frozenset({"O003", "O004", "O005"})),
    Rule("status_amount", "orders", "amount", "FAIL",
         frozenset({"O005"})),
    Rule("amount_accuracy", "orders", "amount", "UNKNOWN", None),
    Rule("refund_sign", "refunds", "amount", "FAIL",
         frozenset({"R001", "R002"})),
    Rule("key_unique", "refunds", "refund_id", "PASS", frozenset()),
    Rule("required_key", "web_events", "event_id", "PASS", frozenset()),
    Rule("timestamp_valid", "web_events", "event_at", "PASS", frozenset()),
)
REFUND_TO_ORDER = {"R001": "O005", "R002": "O006"}

# Fields actually used by each direct consumer in this fixture.
CONSUMPTION = {
    "settlement": {
        "orders": frozenset({"amount", "currency"}),
        "refunds": frozenset({"amount"}),
    },
    "customer_lookup": {
        "orders": frozenset({"customer_id"}),
    },
    "sales_summary": {
        "orders": frozenset({"amount", "currency"}),
        "refunds": frozenset({"amount"}),
    },
    "traffic_dashboard": {
        "web_events": frozenset({"event_id", "event_at"}),
    },
}
DOWNSTREAM = {
    "settlement": frozenset({"finance_dashboard"}),
    "sales_summary": frozenset({"executive_dashboard"}),
}


def validate_fixture() -> None:
    names: set[tuple[str, str]] = set()
    for rule in RULES:
        key = (rule.dataset, rule.name)
        if key in names:
            raise ValueError("Duplicate rule obligation")
        names.add(key)
        if rule.status not in {"PASS", "FAIL", "UNKNOWN"}:
            raise ValueError("Unsupported fixture status")
        if rule.status == "UNKNOWN":
            if rule.failed_ids is not None:
                raise ValueError("Unknown failures must not be reported as zero")
        else:
            if rule.failed_ids is None:
                raise ValueError("Measured rule needs record evidence")
            if not rule.failed_ids <= DATASETS[rule.dataset].ids:
                raise ValueError("Failure key outside dataset population")
            if (rule.status == "PASS") != (len(rule.failed_ids) == 0):
                raise ValueError("Outcome and record evidence disagree")


def dataset_summary(dataset_name: str) -> dict:
    dataset = DATASETS[dataset_name]
    rules = [rule for rule in RULES if rule.dataset == dataset_name]
    measured = [rule for rule in rules if rule.status != "UNKNOWN"]
    failures = [rule for rule in rules if rule.status == "FAIL"]
    affected: set[str] = set()
    for rule in failures:
        affected.update(rule.failed_ids)
    return {
        "population": len(dataset.ids),
        "required_rules": len(rules),
        "measured_rules": len(measured),
        "rule_coverage": Fraction(len(measured), len(rules)),
        "failing_rules": len(failures),
        "violation_occurrences": sum(len(rule.failed_ids) for rule in failures),
        "known_affected_ids": frozenset(affected),
        "no_detected_failure_fraction": Fraction(
            len(dataset.ids) - len(affected), len(dataset.ids)
        ),
        "unknown_rules": tuple(
            rule.name for rule in rules if rule.status == "UNKNOWN"
        ),
    }


def to_business_orders(refs: set[tuple[str, str]]) -> frozenset[str]:
    result = set()
    for dataset, key in refs:
        if dataset == "orders":
            result.add(key)
        elif dataset == "refunds":
            if key not in REFUND_TO_ORDER:
                raise ValueError("Missing business-entity mapping")
            result.add(REFUND_TO_ORDER[key])
        else:
            raise ValueError("No order mapping for this grain")
    return frozenset(result)


def domain_summary(domain: str) -> dict:
    owned = {name for name, ds in DATASETS.items() if ds.domain == domain}
    rules = [rule for rule in RULES if rule.dataset in owned]
    refs = {
        (rule.dataset, key)
        for rule in rules if rule.status == "FAIL"
        for key in rule.failed_ids
    }
    return {
        "datasets": tuple(sorted(owned)),
        "measured_rules": sum(rule.status != "UNKNOWN" for rule in rules),
        "required_rules": len(rules),
        "unknown_rules": tuple(
            f"{rule.dataset}.{rule.name}"
            for rule in rules if rule.status == "UNKNOWN"
        ),
        "known_affected_row_refs": frozenset(refs),
    }


def consumer_impact(consumer: str) -> dict:
    uses = CONSUMPTION[consumer]
    refs: set[tuple[str, str]] = set()
    unknowns = []
    for rule in RULES:
        columns = uses.get(rule.dataset, frozenset())
        if rule.column not in columns:
            continue
        if rule.status == "FAIL":
            refs.update((rule.dataset, key) for key in rule.failed_ids)
        elif rule.status == "UNKNOWN":
            unknowns.append(f"{rule.dataset}.{rule.name}")
    return {
        "known_affected_row_refs": frozenset(refs),
        "relevant_unknown_rules": tuple(unknowns),
    }


def reachable_consumers(seeds: set[str]) -> frozenset[str]:
    seen = set(seeds)
    pending = list(seeds)
    while pending:
        parent = pending.pop()
        for child in DOWNSTREAM.get(parent, frozenset()):
            if child not in seen:
                seen.add(child)
                pending.append(child)
    return frozenset(seen)


@dataclass(frozen=True)
class ComparableMeasurement:
    grain: str
    predicate_version: str
    window: str
    eligible_ids: frozenset[str]
    passing_ids: frozenset[str]


def comparable_rollup(
    measurements: tuple[ComparableMeasurement, ...]
) -> tuple[Fraction, Fraction]:
    if not measurements:
        raise ValueError("Need explicit measurements")
    first = measurements[0]
    signature = (first.grain, first.predicate_version, first.window)
    seen: set[str] = set()
    total_pass = 0
    total_eligible = 0
    rates = []
    for item in measurements:
        if (item.grain, item.predicate_version, item.window) != signature:
            raise ValueError("Incompatible grain, predicate or window")
        if not item.eligible_ids:
            raise ValueError("Empty denominator requires a separate policy")
        if not item.passing_ids <= item.eligible_ids:
            raise ValueError("Passing set outside eligible population")
        if seen & item.eligible_ids:
            raise ValueError("Overlapping populations require entity dedup first")
        seen.update(item.eligible_ids)
        total_pass += len(item.passing_ids)
        total_eligible += len(item.eligible_ids)
        rates.append(Fraction(len(item.passing_ids), len(item.eligible_ids)))
    micro = Fraction(total_pass, total_eligible)
    macro = sum(rates, Fraction(0, 1)) / len(rates)
    return micro, macro


def main() -> None:
    validate_fixture()
    orders = dataset_summary("orders")
    assert orders["failing_rules"] == 3
    assert orders["violation_occurrences"] == 8
    assert len(orders["known_affected_ids"]) == 5
    assert orders["rule_coverage"] == Fraction(3, 4)
    assert orders["no_detected_failure_fraction"] == Fraction(95, 100)

    commerce = domain_summary("commerce")
    assert commerce["measured_rules"] == 5
    assert commerce["required_rules"] == 6
    assert len(commerce["known_affected_row_refs"]) == 7
    commerce_orders = to_business_orders(
        set(commerce["known_affected_row_refs"])
    )
    assert commerce_orders == frozenset(
        {"O001", "O002", "O003", "O004", "O005", "O006"}
    )

    settlement = consumer_impact("settlement")
    lookup = consumer_impact("customer_lookup")
    assert len(settlement["known_affected_row_refs"]) == 5
    assert len(to_business_orders(
        set(settlement["known_affected_row_refs"])
    )) == 4
    assert settlement["relevant_unknown_rules"] == ("orders.amount_accuracy",)
    assert len(lookup["known_affected_row_refs"]) == 4
    assert lookup["relevant_unknown_rules"] == ()
    assert consumer_impact("traffic_dashboard")["known_affected_row_refs"] == frozenset()

    direct = {
        consumer for consumer in CONSUMPTION
        if consumer_impact(consumer)["known_affected_row_refs"]
    }
    affected_consumers = reachable_consumers(direct)
    assert affected_consumers == frozenset({
        "settlement", "customer_lookup", "sales_summary",
        "finance_dashboard", "executive_dashboard",
    })

    measurement_a = ComparableMeasurement(
        "order", "customer_present-v1", "same-window",
        frozenset(f"A{i:04d}" for i in range(900)),
        frozenset(f"A{i:04d}" for i in range(891)),
    )
    measurement_b = ComparableMeasurement(
        "order", "customer_present-v1", "same-window",
        frozenset(f"B{i:04d}" for i in range(100)),
        frozenset(f"B{i:04d}" for i in range(90)),
    )
    micro, macro = comparable_rollup((measurement_a, measurement_b))
    assert micro == Fraction(981, 1000)
    assert macro == Fraction(189, 200)

    incompatible = ComparableMeasurement(
        "web_event", "required_key-v1", "same-window",
        frozenset({"W1"}), frozenset({"W1"}),
    )
    try:
        comparable_rollup((measurement_a, incompatible))
    except ValueError:
        pass
    else:
        raise AssertionError("Incompatible populations must be rejected")

    print("orders: failing_rules=3 occurrences=8 affected_orders=5 coverage=3/4")
    print("commerce: affected_row_refs=7 distinct_business_orders=6 coverage=5/6")
    print("settlement: affected_row_refs=5 distinct_business_orders=4 relevant_unknown=1")
    print(f"known_affected_consumers={len(affected_consumers)}")
    print(f"comparable_micro={100 * float(micro):.1f}% macro={100 * float(macro):.1f}%")
    print("incompatible_pool=REJECTED")


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng:

```text
orders: failing_rules=3 occurrences=8 affected_orders=5 coverage=3/4
commerce: affected_row_refs=7 distinct_business_orders=6 coverage=5/6
settlement: affected_row_refs=5 distinct_business_orders=4 relevant_unknown=1
known_affected_consumers=5
comparable_micro=98.1% macro=94.5%
incompatible_pool=REJECTED
```

Các `assert` là oracle học tập, không phải bằng chứng mã đã được chạy trong môi trường người học.

Trong code, scope của Rule được liên kết qua Dataset registry. Một kho metric thực cần snapshot/as-of ngay trong định danh observation, tránh vô tình union lỗi của orders-r1 và orders-r2.

Hàm `consumer_impact` chỉ mô tả field dependency của fixture. Nó chưa xét biểu thức điều kiện, filter, partition mapping, version serving hoặc access thực tế. Vì vậy kết quả là known potential impact theo graph đã cho, không phải thiệt hại đã xảy ra.

## 16. Kho bằng chứng: đo một lần, tổng hợp nhiều cách

Một mô hình metadata tối thiểu có thể gồm:

```text
dataset_registry(
    dataset_id, primary_domain, grain, owner, environment
)

rule_obligation(
    obligation_id, dataset_id, snapshot_id, rule_id, rule_version,
    scope_id, policy_version, required, denominator_definition
)

quality_evaluation(
    evaluation_id, obligation_id, evaluated_at,
    status, numerator, denominator, failure_count,
    query_artifact, reference_version, evidence_uri
)

failure_entity(
    evaluation_id, entity_key, column_name, reason_code
)

consumer_dependency(
    consumer_id, input_dataset_id, input_column,
    partition_mapping_version, lineage_evidence
)

publication_binding(
    consumer_id, output_version, input_snapshot_id,
    published_at, current_state
)
```

Đây là schema khái niệm, không phải DDL đầy đủ. Các registry cần khóa/ràng buộc, quyền, history và version policy theo môi trường.

Một evaluation là một lần đo. Một obligation là điều đáng ra phải được đo. Hai khái niệm tách nhau giúp tính coverage ngay cả khi không có evaluation nào.

Nếu một task retry đo lại cùng obligation, không cộng mỗi attempt vào mẫu số required rules. Chọn một evaluation theo policy as-of để làm trạng thái hiện tại; vẫn giữ những lần cũ cho audit.

Không nhất thiết evaluation mới nhất luôn là bằng chứng phù hợp. Nó phải cùng snapshot/scope/rule version, có hiệu lực tại as-of, không bị thu hồi và áp cho publication đang xét. Một lần test xanh trên snapshot mới không tự xóa incident của snapshot cũ đang được consumer dùng.

Dòng `failure_entity` có thể có nhiều reason cho một entity. Để đếm record khác nhau, DISTINCT theo đúng entity identity; để đếm occurrences, giữ rule/reason; không dùng cùng một COUNT cho cả hai câu hỏi.

## 17. SQL tổng hợp từ nghĩa vụ để không bỏ mất UNKNOWN

Các fragment dùng PostgreSQL, giả định bảng đã tồn tại theo mô hình mục trước. Chúng minh họa logic, không tạo database hoặc service chạy hoàn chỉnh.

Trong fragment:

- Một obligation chỉ có một dataset/snapshot/scope/rule-version.
- Chỉ các obligation thuộc report được chọn.
- Evaluation có ID duy nhất và timestamp có timezone.
- Kết quả không có hoặc state ERROR/SKIP được ánh xạ UNKNOWN cho quyết định coverage.
- NOT_APPLICABLE cần một policy riêng đã phê duyệt; không tự loại nó khỏi mẫu số để tăng coverage.

### Chọn một kết quả cho mỗi obligation ở as-of

```sql
WITH required AS (
    SELECT o.*
    FROM quality_monitor.rule_obligation o
    WHERE o.report_scope = 'quality-report-2025-10-01-v1'
      AND o.required = true
),
chosen AS (
    SELECT r.obligation_id,
           r.dataset_id,
           r.snapshot_id,
           r.rule_id,
           r.rule_version,
           e.evaluation_id,
           CASE
               WHEN e.status IN ('PASS', 'FAIL') THEN e.status
               ELSE 'UNKNOWN'
           END AS effective_status,
           e.numerator,
           e.denominator,
           e.failure_count
    FROM required r
    LEFT JOIN LATERAL (
        SELECT q.*
        FROM quality_monitor.quality_evaluation q
        WHERE q.obligation_id = r.obligation_id
          AND q.evaluated_at <= TIMESTAMPTZ '2025-10-02T08:00:00Z'
          AND q.revoked_at IS NULL
        ORDER BY q.evaluated_at DESC, q.evaluation_id DESC
        LIMIT 1
    ) e ON true
)
SELECT dataset_id,
       snapshot_id,
       count(*) AS required_rules,
       count(*) FILTER (
           WHERE effective_status IN ('PASS', 'FAIL')
       ) AS measured_rules,
       count(*) FILTER (
           WHERE effective_status = 'PASS'
       ) AS passing_rules,
       count(*) FILTER (
           WHERE effective_status = 'FAIL'
       ) AS failing_rules,
       count(*) FILTER (
           WHERE effective_status = 'UNKNOWN'
       ) AS unknown_rules
FROM chosen
GROUP BY dataset_id, snapshot_id;
```

LEFT JOIN bắt đầu từ obligation giữ những rule chưa từng chạy. Nếu bắt đầu từ evaluation thành công, coverage có thể trông100% trong khi một nửa rule chưa được thực thi.

`revoked_at IS NULL` chỉ là giản lược current view. Muốn tái lập lịch sử tại as-of phải dùng ngữ nghĩa thu hồi theo thời gian: một evaluation bị thu hồi sau as-of có thể vẫn là bằng chứng mà hệ thống đã dựa vào lúc đó. Cần phân biệt báo cáo “đã biết ở thời điểm nào” với báo cáo “hiện nay biết gì về dữ liệu cũ”.

### Distinct entities, không cộng failure count của mọi rule

Sau khi lưu tập `chosen` theo cùng scope vào view/materialization phù hợp:

```sql
SELECT c.dataset_id,
       c.snapshot_id,
       count(DISTINCT f.entity_key) AS known_affected_entities
FROM quality_monitor.chosen_evaluation c
JOIN quality_monitor.failure_entity f
  ON f.evaluation_id = c.evaluation_id
WHERE c.effective_status = 'FAIL'
GROUP BY c.dataset_id, c.snapshot_id;
```

Một entity có ba reason vẫn chỉ đếm một lần trong metric này. Query chưa xuất dataset có0 lỗi; báo cáo đầy đủ phải LEFT JOIN trở lại registry dataset/population để hiện0 một cách có căn cứ.

Không coi thiếu `failure_entity` là zero impact nếu rule FAIL ở cấp aggregate và không có record localization. Cần field `localization_state` hoặc grain của evidence để báo “không xác định được record cụ thể”.

### Tổng hợp miền theo owner

```sql
SELECT d.primary_domain,
       count(*) AS required_rule_obligations,
       count(*) FILTER (
           WHERE c.effective_status IN ('PASS', 'FAIL')
       ) AS measured_rule_obligations,
       count(*) FILTER (
           WHERE c.effective_status = 'UNKNOWN'
       ) AS unknown_rule_obligations
FROM quality_monitor.chosen_evaluation c
JOIN quality_monitor.dataset_registry d
  ON d.dataset_id = c.dataset_id
GROUP BY d.primary_domain;
```

Query đếm obligations theo owner, không tính một “tỷ lệ record sạch của miền”. Nếu gán dataset vào nhiều domain qua một bảng many-to-many, cần xác định ownership hay consumption trước khi tổng: cùng observation có thể xuất nhiều hàng.

Ở báo cáo consumer, dùng quan hệ sử dụng để biết ai bị tác động. Ở báo cáo trách nhiệm, dùng owner để biết ai xử lý. Không ép hai góc nhìn này vào một cột domain duy nhất.

## 18. Tích hợp catalog và lineage

Một catalog cần liên kết observation với dataset đúng scope. OpenLineage có facet quality metrics cho các metric như row count và thời điểm capture, giúp trao đổi bằng chứng dataset. Nó không tự định nghĩa ngưỡng nghiệp vụ hoặc tính impact theo consumer. [OpenLineage Data Quality Metrics Facet](https://openlineage.io/docs/spec/facets/dataset-facets/data_quality_metrics/).

OpenLineage cũng mô tả assertion outcomes và severity. Ở schema hỗ trợ status chi tiết, pass/fail/error/skip giúp phân biệt lỗi dữ liệu với kiểm tra không đánh giá được. Producer/consumer phải kiểm tra phiên bản schema thay vì chỉ đọc boolean như một kết luận đầy đủ. [OpenLineage Data Quality Assertions Facet](https://openlineage.io/docs/spec/facets/dataset-facets/data_quality_assertions/).

Không chép payload từ một ví dụ tài liệu rồi bỏ `_schemaURL`/producer/version. Metadata hợp lệ về JSON chưa chứng minh semantics đã khớp ứng dụng của tổ chức.

Một mapping cần ghi:

| Dữ liệu nội bộ | Cần giữ khi xuất metadata |
|---|---|
| Dataset namespace/name | Định danh ổn định, không lẫn môi trường |
| Snapshot/partition | Scope dữ liệu được đo |
| Metric | Đơn vị, denominator và capture time |
| Assertion | Rule ID/version, outcome và severity |
| Error/skip | Giữ UNKNOWN khác dữ liệu FAIL |
| Consumer | Dependency và publication version |
| Evidence | Tham chiếu query/run/artifact có thể truy |

Không có sẵn field phù hợp thì dùng extension có schema/quy ước được quản lý, không nhét một số vào field khác nghĩa.

Trong dbt, exposures mô tả các cách sử dụng downstream như dashboard hoặc ứng dụng và dependency/owner của chúng. Đây là đầu vào hữu ích cho registry consumer, nhưng không tự chứng minh mọi người dùng đã đọc bản output bị lỗi. [Tài liệu dbt về exposures](https://docs.getdbt.com/docs/build/exposures).

Các nguồn lineage có thể khác độ tin cậy:

- Khai báo thủ công: hiểu mục đích, cần quản lý drift.
- Static analysis: có thể suy dependency, chưa luôn hiểu điều kiện runtime.
- Runtime lineage: biết run/input/output thực tế, cần coverage connector.
- Query/access log: hỗ trợ biết bản nào được dùng, chưa luôn biết quyết định nghiệp vụ sau đó.

Kết hợp bằng chứng và ghi confidence/scope. Không tô mọi node reachable cùng một màu “đã bị thiệt hại”.

## 19. Ưu tiên xử lý theo ảnh hưởng có thể hành động

Một thứ tự review minh họa:

1. Có điều kiện bắt buộc/critical product đang blocked hoặc bị công bố sai không?
2. Consumer đang dùng snapshot lỗi hay lỗi mới nằm trong candidate?
3. Sai lệch ảnh hưởng trường/quyết định nào, có phạm vi entity được xác nhận không?
4. Deadline/cửa sổ phản hồi còn bao lâu?
5. Bằng chứng impact chắc đến đâu và còn UNKNOWN gì?
6. Có khả năng cô lập/sửa nhanh hoặc nguy cơ lan thêm không?

Không cần tạo một công thức điểm phức tạp nếu quyết định đã rõ. Nếu dùng trọng số, chốt ý nghĩa đơn vị, người chịu trách nhiệm và độ nhạy; điểm chỉ hỗ trợ sắp việc, không bù cho điều kiện bắt buộc.

Trong fixture:

| Công việc | Vì sao đáng xử lý | Điều chưa được phép kết luận |
|---|---|---|
| Settlement input và accuracy UNKNOWN | Critical candidate bị chặn; có known amount/currency issues | Đã phát sinh chi trả sai hoặc thiệt hại tiền |
| Customer lookup | Có4 order lỗi customer theo field dependency, có thể đang phục vụ | Có4 khách hàng khác nhau hoặc4 lượt truy cập sai |
| Sales summary và dashboards | Có dependency cùng amount/currency lỗi | Số node downstream là số quyết định sai |
| Web events | Hai rule đã đạt trong scope | Mọi chiều web quality hoàn hảo |

Bốn order không bằng bốn khách hàng: nhiều order có thể thuộc cùng customer. Nếu muốn báo số khách hàng ảnh hưởng, cần mapping order→customer đáng tin và xử lý những ID bị thiếu/sai. Không suy customer count từ order count.

Cũng không coi tổng amount của record có lỗi là “tổn thất”. Có thể dùng một metric exposure được định nghĩa, theo currency/đơn vị và phạm vi; thiệt hại thực cần bằng chứng nghiệp vụ riêng.

Một incident chung có thể liên quan nhiều domain. Dùng root-cause owner cho hành động sửa, product owners cho quyết định sử dụng và platform owner cho lỗi hệ đo. Không để dashboard domain biến thành cơ chế đổ lỗi theo tỷ lệ.

## 20. Domain score nếu thật sự cần

Một score tổng có thể phục vụ xu hướng hoặc trao đổi cấp quản lý, nhưng phải đi kèm vector bằng chứng và các cổng không được bù điểm.

Một thiết kế minh họa:

```text
release_state = BLOCKED nếu có required blocking FAIL/UNKNOWN

score = tổng trọng số × metric chuẩn hóa
        chỉ trong tập metric đã định nghĩa và tương thích

evidence_coverage = số obligations đã đo / số obligations phải đo
```

Không tự loại UNKNOWN rồi chia lại trọng số và báo score cao như thể đủ dữ kiện. Có thể:

- Không tính score khi thiếu bằng chứng bắt buộc.
- Báo khoảng/lower-bound theo giả định tường minh.
- Hiển thị score của phần đã đo cùng coverage, không dùng để release.

Cần tách **trọng số metric** với **trọng số population**. Cho mỗi dataset trọng số2 không tương đương nhân đôi mọi record trong micro rate; hai phép tổng hợp phục vụ hai mục đích khác nhau.

Nếu thêm nhiều test dễ đạt vào một dataset làm score tăng, đó có thể là lỗ hổng định nghĩa. Chấm theo mục tiêu/chiều hoặc nghĩa vụ ổn định hơn số test tùy ý.

Một domain có dữ liệu lớn không nên có quyền “pha loãng” một sản phẩm nhỏ critical. Có thể hiển thị mức nghiêm trọng cao nhất, số critical obligations chưa đạt và known impact song song với score xu hướng.

Không làm tròn quá sớm. 99,95% trên population lớn có thể là nhiều đối tượng; giữ cả numerator/denominator và số lỗi tuyệt đối.

## 21. Đo coverage ở nhiều lớp

| Coverage | Tử số/mẫu số cần nêu |
|---|---|
| Rule coverage | Required obligations đã có kết quả / required obligations |
| Population coverage | Đối tượng đã đánh giá / đối tượng đủ điều kiện |
| Accuracy reference coverage | Đối tượng đã xác minh / population cần accuracy |
| Dataset coverage | Dataset trong scope đã có hợp đồng/đo / dataset phải có |
| Lineage coverage | Input/output paths được xác nhận / paths cần được theo dõi |
| Consumer coverage | Consumer đã có owner/contract/version binding / consumer trong registry |

Một coverage100% không kéo các coverage khác thành100%. Fixture web có rule coverage2/2 nhưng chỉ hai assertion; không có accuracy reference coverage được khai báo.

Nếu denominator không biết, ghi UNKNOWN và kế hoạch xây registry. Không đặt denominator bằng số đối tượng đã tìm thấy rồi tự đạt100%.

Tính coverage phải versioned theo scope. Thêm dataset vào registry có thể làm coverage giảm dù các pipeline cũ không tệ đi; đó là tăng độ nhìn thấy. Báo thay đổi mẫu số thay vì che bằng cách so hai phần trăm không cùng scope.

Đối với NOT_APPLICABLE, cần lý do được duyệt và cách xử lý trong mẫu số. Một rule bị skip vì upstream lỗi không phải NOT_APPLICABLE.

Có thể dùng một report maturity matrix để biết miền nào đang thiếu khả năng đo, nhưng không đổi nó thành kết luận miền đó có dữ liệu sai nhiều hơn.

## 22. Tái lập xu hướng qua thời gian

Một series ổn định cần giữ:

```text
metric_id và version
scope_definition
grain
snapshot/as_of/window
rule/reference version
numerator/denominator
status và localization_state
known affected entity references
coverage
publication/consumer binding
```

Nếu một rule đổi từ “customer không null” sang “customer có và match master”, tỷ lệ sẽ khác ý nghĩa. Tăng version hoặc có mapping lịch sử; không nối mượt hai series rồi gọi là chất lượng giảm vì đội làm tệ đi.

Backfill sửa quá khứ cần hai góc nhìn:

- **As reported:** hệ thống biết và công bố điều gì tại thời điểm đó?
- **Restated:** với dữ liệu/reference đã sửa, hiện nay kết quả của kỳ đó là gì?

Không ghi đè lịch sử incident chỉ vì snapshot mới đã pass. Consumer từng dùng bản lỗi vẫn có thể cần được đối soát lại.

Baseline thống kê theo ngày/miền cần loại trừ thay đổi scope hoặc ghi rõ. Nếu hôm nay chỉ đo một nguồn còn hôm qua đo toàn bộ, rate có thể cải thiện giả.

Một lỗi lặp qua10 lần check không là10 lần phát sinh nghiệp vụ độc lập. Có thể đo duration, số evaluations và số incident riêng. Chọn incident grouping theo root cause/scope có review, không chỉ mỗi event monitor là một incident mới.

## 23. Thiết kế bảng điều hành theo người sử dụng

Một dashboard có thể có ba mức drill-down:

| Người xem | Câu hỏi | Nội dung cần thấy |
|---|---|---|
| Owner dataset | Rule nào sai và sửa record/snapshot nào? | Outcome, số lỗi, mẫu số, query và evidence |
| Owner domain | Nghĩa vụ/sản phẩm nào chưa đáp ứng? | Coverage, critical blockers, UNKNOWN và owner |
| Người xử lý sự cố | Consumer nào đang dùng dữ liệu lỗi? | Field/snapshot lineage, publication, exposure và phạm vi phục hồi |

Một màn hình tổng cho fixture nên có:

```text
commerce:
  required rules measured = 5/6
  mandatory unknown = orders.amount_accuracy
  known affected dataset rows = 7 references
  mapped business orders = 6 distinct
  settlement = blocked before publication
  customer_lookup = serving version needs exposure verification

digital:
  required rules measured = 2/2
  known failures under those two rules = 0
  additional dimensions = not established by this report
```

Không dùng một màu xanh toàn công ty từ con số99,93%. Màu/nhãn nên làm rõ BLOCKED, FAIL, UNKNOWN và phần chưa đánh giá.

Mỗi tỷ lệ cần có tooltip hoặc metadata dễ truy:

- Định nghĩa numerator/denominator.
- Đơn vị/grain và phạm vi thời gian.
- Rule/reference version.
- Last successful evaluation và snapshot.
- Known exclusions, NOT_APPLICABLE và UNKNOWN.
- Owner và hành động khi không đạt.

Biểu đồ trend có ích để nhìn thay đổi, nhưng không thay một bảng bằng chứng sự cố. Một row-level issue cần key/reason; một deadline issue cần nghĩa vụ và mốc; một impact issue cần output version và consumer.

Không hiển thị danh tính nhạy cảm trên dashboard quản lý nếu không cần. Có thể trình bày số lượng và tham chiếu đến nơi truy cập có quyền.

## 24. Runbook khi metric miền giảm hoặc impact tăng

### Xác nhận scope trước khi điều tra dữ liệu

Kiểm tra report có đổi registry, thêm dataset/rule, đổi threshold hoặc mẫu số không. Coverage giảm vì thêm nghĩa vụ mới khác với pipeline hiện có ngừng đo.

Nếu các con số thay đổi do metric version, ghi sự thay đổi định nghĩa thay vì tự kết luận có incident dữ liệu mới.

### Xác nhận hệ đo có kết quả

UNKNOWN có thể đến từ connector, permission, reference chưa tới, query timeout hoặc rule chưa được chọn. Chuyển đúng owner kỹ thuật và giữ trạng thái thiếu bằng chứng.

Không báo “0 affected” chỉ vì không có failed IDs từ một query chưa chạy được.

### Xác định lỗi dữ liệu ở đúng grain

Lấy evaluation đã chọn cho snapshot. So record sets và reason, phân biệt occurrences với union entities.

Nếu chỉ có aggregate fail, ghi mức định vị hiện có. Không tạo danh sách tất cả entity rồi gọi chúng đều sai khi chưa có bằng chứng.

### Xác nhận downstream thực tế

Đối chiếu field/partition/version mapping và bản consumer đang phục vụ. Một candidate bị chặn trước publication có impact tiềm năng nhưng không nhất thiết có exposure thực tế.

Nếu output lỗi đã được dùng, xác định phạm vi hành động/đối soát tiếp theo theo nghiệp vụ. Đừng suy số người ảnh hưởng từ số order hoặc số dashboard.

### Ưu tiên và phục hồi

Giao root cause cho owner, giao quyết định sử dụng cho product owner. Chốt phạm vi replay, input/reference/code version và output nào được thay.

Sau sửa, kiểm tra:

1. Rule phù hợp đã được đánh giá lại.
2. Dataset/snapshot mới đáp ứng hợp đồng.
3. Publication đã chuyển đúng bản.
4. Consumer dùng/cached đúng version theo yêu cầu.
5. Những quyết định từ bản cũ đã được đối soát nếu cần.
6. Lịch sử incident và as-reported report còn nguyên.

Một evaluation PASS mới không tự là bằng chứng mọi consumer đã phục hồi.

## 25. Bài tập thực hành

Dùng fixture chính, trừ khi đề nói rõ tình huống A/B.

1. Orders có3 rule FAIL với4,3,1 failed IDs. Vì sao không báo8 order lỗi?
2. Dataset orders có95/100 order không có lỗi đã biết. Vì sao chưa được ghi “quality95% và mọi chiều đã đo”?
3. Tính measurement coverage của orders, commerce và digital theo required obligations.
4. Commerce có5 order IDs và2 refund IDs lỗi. Mapping R001→O005, R002→O006 cho bao nhiêu business orders khác nhau?
5. Settlement dùng amount/currency, không dùng customer_id. Known affected order IDs và refund IDs trực tiếp là gì?
6. Settlement có5 affected row references nhưng vì sao quy về4 order?
7. Từ graph đã cho, có bao nhiêu consumer khác nhau reachable từ các consumer trực tiếp có lỗi đã biết? Có tính traffic_dashboard không?
8. Phép pool tạo99,93% từ orders/refunds/web_events sai ý nghĩa ở những điểm nào?
9. Trong tình huống A/B tương thích, tính micro và macro completeness. Mỗi con số phục vụ câu hỏi gì?
10. Có thể lấy trung bình p95 của orders và refunds để báo p95 delay toàn miền không?
11. Rule accuracy UNKNOWN có nghĩa target đã được chứng minh sai hay chưa? Nó có thể chặn release không?
12. Một dataset được dùng bởi hai domain có nên chép cùng metric vào cả hai rồi cộng total ownership không?
13. Một record cùng lỗi xuất hiện trong10 lần check. Nên báo10 entities bị tác động hay đo gì riêng?
14. Một lineage graph cấp bảng có chứng minh người dùng đã đọc giá trị sai không?
15. Viết một observation và một impact assessment cho sản phẩm của bạn, ghi rõ grain, scope, coverage, known/unknown và bằng chứng publication.

Bài mở rộng: thêm một consumer chỉ đếm số order bằng order_id. Xác định rule customer_id nào có liên quan trực tiếp, điều gì vẫn cần đo về completeness và vì sao không nên gắn mọi lỗi orders cho consumer này một cách máy móc.

## 26. Tự đối chiếu

1. Có giao nhau giữa failed sets. Union là O001–O005, gồm5 order;8 là số lần vi phạm rule-record.
2. Accuracy bắt buộc còn UNKNOWN;95% chỉ nói không có lỗi đã quan sát trong ba rule đã chạy. Cần báo coverage3/4 và các điều kiện chặn.
3. Orders3/4=75%; commerce5/6≈83,33%; digital2/2=100% trong scope hai rule. Coverage không phải pass rate.
4. Sáu order: O001,O002,O003,O004,O005,O006. O005 liên quan cả orders issue và R001 nên chỉ đếm một lần.
5. Orders O003,O004,O005 từ currency/amount; refunds R001,R002 từ amount. Customer-only O001/O002 không thuộc known direct impact của settlement theo field mapping fixture.
6. R001 mapO005 đã có trong tập; R002 thêmO006. Union là O003–O006, gồm4 order.
7. Năm: settlement, customer_lookup, sales_summary, finance_dashboard, executive_dashboard. Không tính traffic_dashboard vì không có known failure liên quan trong scope.
8. Grain, rule set, độ quan trọng và coverage khác nhau; có đối tượng liên quan chồng qua mapping; web volume lớn che commerce; UNKNOWN không được xử lý như sạch.
9. Micro981/1.000=98,1%; macro(99%+90%)/2=94,5%. Micro theo population, macro cho mỗi tập trọng lượng ngang nhau.
10. Không. Cần phân bố/bucket tương thích hoặc tính từ population chung; trung bình các quantile không là quantile của tổng.
11. Chưa chứng minh target sai về accuracy, nhưng thiếu bằng chứng. Nếu accuracy là điều kiện bắt buộc thì UNKNOWN có thể chặn.
12. Không cho tổng theo owner nếu làm đếm lặp. Tách primary ownership và quan hệ consumption; báo đa miền theo mục đích riêng.
13. Distinct entity vẫn là một trong scope tương ứng. Đo evaluations, duration, incident và affected outputs riêng.
14. Không. Nó chỉ gợi dependency tiềm năng. Cần runtime snapshot/publication/access/action evidence để nâng mức kết luận.
15. Hồ sơ đạt khi người khác biết số liệu đo điều gì, điều chưa biết và consumer nào cần hành động, không chỉ có một score.

Đối với bài mở rộng, lỗi customer_id không tự đổi phép đếm dùng order_id. Nhưng nếu pipeline loại record thiếu customer trước khi đếm, completeness/count của consumer có thể bị ảnh hưởng gián tiếp; cần đọc logic thực tế, không chỉ tên field cuối.

## 27. Mẫu báo cáo và giới hạn kết luận

```yaml
report:
  id: quality-report-2025-10-01-v1
  status: expected_fixture_results
  scope:
    snapshots:
      orders: orders-r1
      refunds: refunds-r1
      web_events: web-r1
    primary_domain_policy: one_owner_per_dataset
    entity_mapping: refund-order-map-v1
    consumer_dependency: fixture-field-lineage-v1

datasets:
  orders:
    population: 100
    grain: order
    failing_rules: 3
    violation_occurrences: 8
    known_affected_entities: 5
    measured_required_rules: 3
    required_rules: 4
    unknown_rules: [amount_accuracy]
  refunds:
    population: 20
    grain: refund
    known_affected_entities: 2
    measured_required_rules: 2
    required_rules: 2
  web_events:
    population: 10000
    grain: web_event
    known_affected_entities: 0
    measured_required_rules: 2
    required_rules: 2

domains:
  commerce:
    measured_required_rules: 5
    required_rules: 6
    known_affected_row_references: 7
    known_mapped_business_orders: 6
    cross_dataset_clean_rate: NOT_REPORTED_INCOMPATIBLE_GRAINS
  digital:
    measured_required_rules: 2
    required_rules: 2
    conclusion: no_issues_found_under_the_two_measured_rules

impact:
  settlement:
    known_direct_row_references: 5
    known_mapped_business_orders: 4
    relevant_unknown_rules: [orders.amount_accuracy]
    publication_state: blocked_candidate
    actual_wrong_payouts: UNKNOWN
  customer_lookup:
    known_affected_orders: 4
    serving_exposure: requires_version_and_access_verification
    distinct_customers_affected: UNKNOWN
  known_reachable_consumers: 5
  lineage_completeness: limited_to_declared_fixture_graph
```

Đây là hồ sơ review của dữ liệu học tập, không phải schema OpenLineage hoặc output tự động của một catalog. Mã Python chưa phát báo cáo này và chưa được thực thi trong quá trình viết. Khi tự chạy/triển khai, ghi observed results cùng artifact, timestamp và bằng chứng thật.

Mô hình chưa có multi-tenant scope, many-to-many entity mapping phức tạp, join/filter runtime, các snapshot đang serving, access logs, tiền tệ hoặc hậu quả thực tế. Nó cũng chưa xác nhận đầy đủ mọi consumer ngoài registry.

Với production:

- Rule results phải gắn snapshot/as-of và version.
- Entity mapping phải được kiểm chứng, xử lý missing/ambiguous links.
- Required coverage phải bắt đầu từ registry.
- Impact phải có mức bằng chứng và uncertainty.
- Severity/release decision phải gắn consumer contract.
- Retry, incident grouping và nhiều lineage paths phải được chống đếm lặp.
- Dataset/domain summaries phải giữ drill-down về record, partition hoặc obligation.
- Báo cáo hiện tại không được ghi đè lịch sử mà người dùng đã dựa vào.

Kết luận tốt nêu rõ dữ liệu nào có vấn đề, bằng chứng đã bao phủ đến đâu và quyết định sử dụng nào bị ảnh hưởng. Một điểm tổng chỉ hữu ích khi người đọc vẫn thấy được ba câu trả lời đó.
