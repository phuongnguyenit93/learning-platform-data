# Xác định chiều chất lượng theo nhu cầu sử dụng thực tế

## 1. Bắt đầu từ quyết định mà dữ liệu phục vụ

Một bảng có thể đủ tốt cho biểu đồ xu hướng nhưng chưa đủ tốt để công bố một báo cáo đã chốt. Một bản ghi có mã khách hàng trống có thể vẫn đóng góp được vào tổng giao dịch, nhưng chưa dùng được cho một màn hình tra cứu theo khách hàng.

Vì vậy, trước khi hỏi “cần chạy bao nhiêu test?”, hãy hỏi:

```text
Ai dùng dữ liệu?
Họ đưa ra quyết định gì?
Dữ liệu sai, thiếu hoặc muộn làm quyết định đó sai thế nào?
Mức sai nào chấp nhận được và phải làm gì khi vượt mức?
```

Trong Data Engineering, câu trả lời dẫn đến quy tắc ở nguồn thu thập, lớp biến đổi SQL/dbt/Spark, kho dữ liệu/lakehouse và bước công bố sản phẩm dữ liệu.

Bài học giúp người học:

- Chọn chiều chất lượng phù hợp nhu cầu, thay vì áp một checklist giống nhau cho mọi bảng.
- Phân biệt completeness, uniqueness, validity, consistency, timeliness và accuracy.
- Viết phép đo có grain, phạm vi, thời điểm và mẫu số rõ ràng.
- Tách kiểm tra cấu trúc khỏi bằng chứng phản ánh đúng thực tế.
- Thiết kế hành động chặn, cảnh báo hoặc công bố có điều kiện.
- Trình bày kết quả với giới hạn của bằng chứng.

Sáu chiều được dùng ở đây là một bộ từ vựng phổ biến, không phải danh sách bắt buộc đầy đủ cho mọi sản phẩm. Khung chất lượng dữ liệu của Chính phủ Anh cũng đặt trọng tâm vào mức phù hợp với mục đích sử dụng và ghi nhận nhu cầu có thể khác nhau. [Government Data Quality Framework](https://www.gov.uk/government/publications/the-government-data-quality-framework/the-government-data-quality-framework).

Các tình huống, dữ liệu và ngưỡng trong bài do bài học tự đặt để minh họa. Chúng không phải tiêu chuẩn mặc định của một ngành hoặc tổ chức.

## 2. Ba nhu cầu dùng cùng một dữ liệu

Giả sử có bộ dữ liệu giao dịch đơn hàng. Ba consumer hỏi những câu khác nhau:

| Consumer | Quyết định | Rủi ro nổi trội |
|---|---|---|
| Theo dõi vận hành | Giao dịch mới có đến hệ thống trong vài phút không? | Dữ liệu chậm, thời gian sai, nguồn bị đứt |
| Đối soát một đợt đã chốt | Đã có đủ sự kiện, có bị cộng hai lần, amount có khớp chứng từ không? | Thiếu sự kiện, duplicate, giá trị sai |
| Tra cứu theo khách hàng | Một giao dịch thuộc đúng khách hàng nào? | Mã khách hàng thiếu/sai, liên kết sai người |

Không cần chọn duy nhất một chiều cho mỗi consumer. Cần xác định chiều nào **quyết định việc dùng dữ liệu**, chiều nào hỗ trợ giải thích và chiều nào không liên quan trong phạm vi cụ thể.

Ví dụ:

- Amount sai là vấn đề chặn của đối soát, dù bản ghi đến rất nhanh.
- Customer ID thiếu có thể không chặn tổng theo currency nếu hợp đồng cho phép, nhưng chặn tra cứu theo khách hàng.
- Dữ liệu đến sau 40 phút có thể đã đầy đủ cho một đợt chốt muộn hơn, nhưng không đáp ứng theo dõi trong 5 phút.
- Tất cả timestamp parse được vẫn chưa chứng minh thứ tự thời gian hợp lý.

Một bảng điểm chung “quality = 95%” thường làm mất những khác biệt này.

## 3. Từ nhu cầu đến quy tắc có thể vận hành

Một chuỗi thiết kế hữu ích:

```mermaid
flowchart LR
    N["Nhu cầu và quyết định"] --> R["Hậu quả khi dữ liệu lỗi"]
    R --> D["Chiều chất lượng ưu tiên"]
    D --> M["Phép đo có grain và mẫu số"]
    M --> T["Ngưỡng và deadline"]
    T --> A["Hành động và người xử lý"]
    A --> E["Bằng chứng công bố"]
```

Một quy tắc đầy đủ nên trả lời:

| Thành phần | Ví dụ |
|---|---|
| Sản phẩm/consumer | Bảng tra cứu giao dịch theo khách hàng |
| Grain | Một trạng thái giao dịch đã định danh |
| Phạm vi | Snapshot S, cửa sổ sự kiện W |
| Điều kiện | Customer ID phải tồn tại trong master tại thời điểm hiệu lực |
| Chiều | Đầy đủ trường và nhất quán liên kết |
| Phép đo | Số giao dịch liên kết được / số giao dịch cần liên kết |
| Ngưỡng | Không công bố bản ghi không xác nhận được liên kết |
| Thời điểm | Trước khi cập nhật lớp serving |
| Hành động | Quarantine, giữ phần hợp lệ hoặc chặn theo chính sách |
| Owner | Đội nguồn/master, đội pipeline và chủ sản phẩm |
| Bằng chứng | Rule version, snapshot, số lỗi, tham chiếu mẫu lỗi |

Tên test như `customer_id_not_null` chỉ mô tả một phần. Nó chưa nói master nào, hiệu lực lúc nào, bản ghi nào cần customer, ai xử lý và downstream có được dùng dữ liệu không.

Không cần biến mỗi thành phần thành một công cụ mới. Có thể dùng metadata, SQL, manifest và quy trình sẵn có, miễn hợp đồng rõ và có bằng chứng.

## 4. Chọn grain và phạm vi trước khi tính tỷ lệ

Trước một tỷ lệ chất lượng, cần ghi:

```text
đơn vị đo: hàng vật lý / sự kiện / đơn hàng / khách hàng / partition
phạm vi: dataset, version, khoảng thời gian, nhóm dữ liệu
thời điểm: as_of và cutoff
mẫu số: tập đối tượng nào được kỳ vọng hoặc đủ điều kiện
tử số: đối tượng nào thỏa quy tắc
không đánh giá được: loại nào, bao nhiêu
```

Ví dụ, một đơn hàng có 5 dòng sản phẩm. `order_id` lặp 5 lần không là lỗi uniqueness nếu grain là dòng sản phẩm. Khóa cần có thêm line ID hoặc định danh đúng theo hợp đồng.

Tương tự, nhiều event cập nhật cùng một order là bình thường trong event log. Nếu sản phẩm đầu ra là trạng thái hiện tại của order, nó cần quy tắc chọn version/trạng thái, không chỉ `DISTINCT order_id`.

Một phép đo không được đổi grain ngầm giữa tử số và mẫu số. “Số customer khác nhau / số dòng giao dịch” không phải completeness của customer ID nếu mỗi customer có nhiều giao dịch.

Bản ghi bị thiếu key phải được ghi nhận riêng. Nếu loại nó khỏi mẫu số rồi báo uniqueness 100% mà không báo missing key, người dùng có thể hiểu nhầm rằng mọi bản ghi đều dùng được.

## 5. Sáu chiều: từ khái niệm đến câu hỏi đo

| Chiều | Câu hỏi thực hành | Ví dụ phép đo |
|---|---|---|
| Completeness — đầy đủ | Có đủ đối tượng/trường bắt buộc không? | Expected IDs đã quan sát; tỷ lệ trường có giá trị |
| Uniqueness — duy nhất | Một thực thể có bị biểu diễn lặp trái hợp đồng không? | Duplicate excess trên khóa đã định |
| Validity — hợp lệ | Giá trị có đúng kiểu, domain, định dạng/range không? | Trạng thái thuộc tập cho phép |
| Consistency — nhất quán | Những giá trị liên quan có mâu thuẫn không? | Quan hệ thời gian; liên kết đúng master |
| Timeliness — kịp thời | Dữ liệu có đến/dùng được đúng lúc cần không? | Độ trễ từ sự kiện đến khả dụng |
| Accuracy — chính xác thực tế | Giá trị có phản ánh đúng sự việc không? | So với chứng cứ độc lập đã xác minh |

Cách phân loại có thể khác giữa các tổ chức. Một kiểm tra foreign key có thể được gọi là referential integrity hoặc consistency. Điều quan trọng là định nghĩa điều kiện và cách đo không thay đổi ngầm khi đổi tên chiều.

Các chiều có thể chồng lên nhau về nguyên nhân và hậu quả. Một sự kiện thiếu làm completeness giảm; nó cũng có thể làm tổng đối soát sai. Không cộng số lỗi của mọi chiều thành “số bản ghi xấu” vì một bản ghi có thể vi phạm nhiều quy tắc.

Không trung bình các tỷ lệ bằng nhau để quyết định sử dụng dữ liệu nếu có quy tắc chặn. Tỷ lệ parse 100% không bù cho việc một giao dịch bị gán nhầm khách hàng.

## 6. Completeness: đủ hàng khác với trường không null

Hai phép đo cần tách:

### Đầy đủ trường

```text
field_completeness =
    số đối tượng có giá trị trường theo hợp đồng
    / số đối tượng cần trường đó
```

Cần quyết định chuỗi rỗng, toàn khoảng trắng, placeholder `UNKNOWN`, số 0 và giá trị mặc định có được coi là đã có thông tin hay không.

Với amount, số 0 có thể hoàn toàn hợp lệ. Không dùng cùng quy tắc “truthy” của Python cho mọi cột, vì `bool(0)` là False nhưng 0 không đồng nghĩa thiếu.

### Đầy đủ tập đối tượng

```text
population_completeness =
    số expected key đã quan sát hợp lệ về định danh
    / số expected key
```

Phép đo này cần một nguồn kỳ vọng: manifest, registry giao dịch, số shard, offset đã chốt hoặc danh sách đối tượng có thẩm quyền.

Nếu không có tập kỳ vọng đáng tin, có thể đo dấu hiệu như volume hoặc số partition, nhưng phải ghi đó là proxy. “Không null 100%” trên những hàng đã có không phát hiện được một ngày bị mất hoàn toàn.

Một raw table có nhiều hàng hơn expected population vẫn có thể thiếu đối tượng vì duplicate lấp số lượng. Vì vậy không lấy `raw_count / expected_count` rồi giới hạn ở 100% để báo đầy đủ.

## 7. Uniqueness: khóa, duplicate excess và bản ghi xung đột

Với N hàng có key không rỗng và U key khác nhau:

```text
duplicate_excess = N - U
unique_key_ratio = U / N
```

Đây là một quy ước đo trong bài. Cần ghi rõ vì “tỷ lệ bản ghi duy nhất” có thể được định nghĩa khác, chẳng hạn chỉ đếm các key xuất hiện đúng một lần.

Hai hàng cùng key cũng cần phân loại:

| Loại | Ví dụ | Hành động có thể phù hợp |
|---|---|---|
| Giao lại cùng payload | Cùng event ID, timestamp và amount | Dedup theo hợp đồng |
| Xung đột | Cùng event ID, amount khác nhau | Dừng/quarantine/đối soát |
| Nhiều phiên bản hợp lệ | Cùng order, version khác | Áp quy tắc version/effective time |
| Khóa chọn sai grain | Order có nhiều line | Sửa mô hình key, không xóa dữ liệu tùy ý |

Không tự chọn “dòng cuối” nếu không có trường thứ tự đáng tin và chính sách conflict. Thứ tự đọc file hoặc thời điểm Spark chia partition không phải business ordering mặc định.

Sau dedup, uniqueness có thể đạt, nhưng cần giữ metric số hàng raw bị loại và kiểm tra thiếu key. Dữ liệu sạch ở một lớp không làm lỗi nguồn chưa từng xảy ra.

## 8. Validity và consistency: hợp khuôn chưa chắc đúng

Validity thường kiểm tra kiểu dữ liệu, định dạng, mã domain và khoảng giá trị. Một amount 200 có kiểu số, currency hợp lệ và trạng thái PAID vẫn có thể sai nếu chứng từ xác nhận 250.

Consistency kiểm tra quan hệ: một ID có tham chiếu đến đúng master, một thời điểm kết thúc không trước bắt đầu, các trường có cùng quy ước đơn vị hoặc trạng thái có phù hợp dấu amount.

Ví dụ quy tắc amount có điều kiện:

```text
PAID     -> amount >= 0
REFUNDED -> amount <= 0
```

Với hợp đồng này, amount âm của refund không là lỗi. Test `amount >= 0` áp cho toàn bảng sẽ gắn cờ sai những giao dịch hợp lệ.

Một mã khách hàng tồn tại trong master chỉ chứng minh referential match, chưa chứng minh đó là đúng khách hàng của giao dịch. Muốn xác nhận “đúng người” cần bằng chứng liên kết khác.

Master cũng có thời điểm hiệu lực. Một customer mới chưa tới bản sao dimension có thể tạo orphan tạm thời; cần biết lag/hợp đồng trước khi quyết định đây là sai dữ liệu nguồn hay vấn đề thứ tự pipeline.

## 9. Timeliness: freshness không thay phép đo độ trễ từng đối tượng

Ba đồng hồ hữu ích:

| Đồng hồ | Ý nghĩa |
|---|---|
| Event time | Lúc sự kiện nghiệp vụ xảy ra |
| Ingested/available time | Lúc dữ liệu đến lớp được đo |
| Observed/as-of time | Lúc phép kiểm tra được thực hiện |

Các phép đo khác nhau:

```text
per_event_delay = available_at - event_at
latest_load_age = as_of - max(available_at)
publication_delay = published_at - kỳ_hạn_nghiệp_vụ
```

Một hàng vừa đến có thể làm `latest_load_age` rất nhỏ, trong khi hàng nghìn sự kiện khác còn thiếu hoặc đến chậm. Freshness ở mức bảng là tín hiệu cần thiết trong nhiều trường hợp, nhưng không tự chứng minh completeness hoặc SLA từng sự kiện.

Nếu delay âm, cần kiểm tra clock, timezone hoặc ngữ nghĩa timestamp. Không tính nó là “nhanh hơn yêu cầu” rồi cộng vào tỷ lệ on-time.

Cần nêu độ trễ được đo tới raw, curated hay serving. Ingest nhanh nhưng biến đổi chậm vẫn có thể làm người dùng nhận dữ liệu muộn.

## 10. Accuracy: cần một đối chiếu có ý nghĩa thực tế

Accuracy cần bằng chứng ngoài chính các kiểm tra định dạng của dữ liệu đang xét: chứng từ đã xác nhận, hệ nguồn có thẩm quyền, đo đạc kiểm chứng hoặc đánh giá thủ công có quy trình.

Một reference table có cùng nguồn lỗi với target có thể khớp hoàn hảo mà cả hai cùng sai. Cần biết reference được tạo bằng cách nào và xác minh cho thuộc tính nào.

Nếu chỉ xác minh một mẫu:

```text
accuracy_on_verified_sample =
    số đối tượng khớp reference
    / số đối tượng đã được xác minh
```

Đồng thời báo:

```text
verification_coverage =
    số đối tượng đã đối chiếu
    / số đối tượng thuộc population đang báo cáo
```

Tỷ lệ 100% trên một mẫu nhỏ chưa chứng minh toàn population chính xác. Việc lấy mẫu toàn giao dịch dễ, chỉ một nguồn hoặc chỉ ngày gần đây có thể làm kết luận bị lệch.

Với số tiền hoặc đại lượng quan trọng, còn cần đo độ lớn sai lệch, chiều sai và mức tập trung, không chỉ tỷ lệ record khớp. Một sai lệch lớn có thể đáng xử lý hơn nhiều sai lệch rất nhỏ, tùy nhu cầu.

## 11. Tình huống thực hành và phạm vi đo

Bài tự đặt snapshot `orders-observed-v1`, được quan sát lúc `2025-07-01T00:21:00Z`. Tập sự kiện kỳ vọng do registry độc lập cung cấp là E1 đến E9 cho khoảng [00:00,00:15) UTC cùng ngày.

Mọi timestamp dưới đây là UTC. `available_at` biểu diễn lúc bản ghi dùng được tại lớp serving được đo, không chỉ lúc một tệp vừa vào raw.

```csv
event_id,customer_id,event_at,available_at,status,currency,amount
E1,C1,2025-07-01T00:00:00Z,2025-07-01T00:02:00Z,PAID,VND,100
E2,C1,2025-07-01T00:03:00Z,2025-07-01T00:04:00Z,PAID,VND,50
E2,C1,2025-07-01T00:03:00Z,2025-07-01T00:04:00Z,PAID,VND,50
E3,,2025-07-01T00:05:00Z,2025-07-01T00:20:00Z,PAID,VND,40
E4,C9,2025-07-01T00:06:00Z,2025-07-01T00:07:00Z,PAID,VND,200
E5,C2,2025-07-01T00:07:00Z,2025-07-01T00:08:00Z,REFUNDED,VND,-30
E6,C2,2025-07-01T00:08:00Z,2025-07-01T00:09:00Z,REFUNDED,VND,30
E7,C3,2025-07-01T00:09:00Z,2025-07-01T00:10:00Z,PAID,XXX,10
E8,C3,2025-07-01T00:10:00Z,2025-07-01T00:11:00Z,PAID,VND,1000000
```

Các dữ kiện bổ sung đều là một phần của đề:

| Dữ kiện | Quy ước |
|---|---|
| Grain sau chuẩn hóa | Một sự kiện nghiệp vụ theo `event_id` |
| Expected population | E1, E2, E3, E4, E5, E6, E7, E8, E9 |
| Customer master | C1, C2, C3; không có C9 |
| Currency được phép cho sản phẩm | VND, USD |
| Status được phép | PAID, REFUNDED |
| Quan hệ status/amount | PAID có amount ≥ 0; REFUNDED có amount ≤ 0 |
| SLA live | Available trong 5 phút sau event time |
| Reference đã xác minh | E1, E4, E5, E8 |
| Thuộc tính reference | Amount và currency, không xác minh customer |
| Amount đúng của E4 | 250 VND |
| Các reference khác | E1 = 100 VND; E5 = -30 VND; E8 = 1.000.000 VND |

XXX không thuộc domain currency đã công bố cho **sản phẩm này**. Không dùng ví dụ này để suy rằng mọi giá trị ngoài VND/USD đều sai trong mọi hệ thống.

E8 có amount lớn nhưng đã được xác minh đúng. Một ngưỡng tùy tiện “amount phải nhỏ hơn một triệu” sẽ báo sai E8. E4 có amount dương, kiểu số đúng nhưng sai so với reference.

Mỗi sự kiện trong snapshot chỉ thuộc một currency. Không cộng VND với USD hoặc currency chưa xác định để tạo một tổng có vẻ hợp lệ. Bài đo các chiều, không đưa ra một báo cáo tổng tài chính đã được chấp thuận.

## 12. Tách dữ kiện quan sát khỏi kết luận

| Quan sát | Kết luận được hỗ trợ | Kết luận chưa được hỗ trợ |
|---|---|---|
| Hai hàng E2 giống nhau | Có một hàng giao lại dư | Có hai giao dịch thực |
| Customer ID E3 trống | Thiếu thuộc tính bắt buộc cho lookup | E3 chắc chắn không có khách hàng |
| C9 không có trong master | Không liên kết được theo master snapshot | C9 chắc chắn không tồn tại ngoài thực tế |
| E4 = 200, reference = 250 | Amount E4 không khớp chứng cứ đã xác minh | Customer E4 đúng/sai, vì reference không kiểm tra thuộc tính đó |
| E5 refund -30 | Đạt quy tắc dấu theo status | Mọi refund đều đã đầy đủ |
| E6 refund +30 | Vi phạm consistency theo hợp đồng | Tự động được phép đổi thành -30 |
| E7 currency XXX | Không đạt domain của sản phẩm | Có thể tự đổi thành VND |
| E8 = 1.000.000 khớp reference | Giá trị lớn này được xác minh | Mọi giá trị lớn đều đúng |
| E9 chưa được quan sát | Thiếu một expected event ở snapshot/as-of này | E9 không bao giờ sẽ đến |
| Latest availability lúc 00:20 | Lớp serving có cập nhật gần đây | Mọi event đến trong 5 phút |

Một check nên giữ lý do và bằng chứng để tránh sửa dữ liệu bằng suy đoán. Cách sửa hợp lệ thường cần quay lại source hoặc chủ dữ liệu.

Một số lỗi có thể cùng nằm trên E4: relationship không đạt và amount accuracy không đạt. Đếm hai rule failure không có nghĩa hai event khác nhau bị lỗi.

## 13. Các phép đo chính xác cho fixture

Bài chọn **event nghiệp vụ sau dedup** làm mẫu số của phần lớn rule. Chỉ metric giao lại dùng hàng vật lý.

| Metric | Tử số / mẫu số | Kết quả | Phạm vi |
|---|---:|---:|---|
| Unique key ratio ở raw | 8 distinct IDs / 9 hàng | 88,89% | Đo giao lại, không phải population completeness |
| Duplicate excess | 9 - 8 | 1 hàng | E2 dư |
| Population completeness | 8 expected IDs quan sát / 9 expected IDs | 88,89% | Thiếu E9 |
| Customer field completeness | 7 có ID / 8 events | 87,5% | Thiếu E3 |
| Currency validity | 7 hợp lệ / 8 events | 87,5% | E7 |
| Status domain validity | 8 / 8 | 100% | Không đánh giá tính đúng thực tế của status |
| Status/amount consistency | 7 / 8 | 87,5% | E6 |
| Referential match trên ID đã có | 6 match / 7 ID không trống | 85,71% | E4 không match; E3 báo riêng |
| Khả năng liên kết trên mọi event cần customer | 6 / 8 | 75% | E3 và E4 chưa liên kết |
| Timeliness ≤5 phút trên events quan sát được | 7 / 8 | 87,5% | E3 trễ |
| Accuracy amount/currency đã xác minh | 3 match / 4 verified | 75% | E4 sai |
| Verification coverage trên observed unique | 4 / 8 | 50% | Không đại diện toàn expected population |
| Verification coverage trên expected population | 4 / 9 | 44,44% | Có cả E9 chưa quan sát |

Tỷ lệ 6/7 không mâu thuẫn 6/8: hai câu hỏi và mẫu số khác nhau. Tỷ lệ thứ nhất hỏi “trong các ID đã có, bao nhiêu match master?”, tỷ lệ thứ hai hỏi “trong tất cả event cần customer, bao nhiêu đã liên kết được?”.

Đối với live SLA trên **toàn expected population**, cần xem deadline của event chưa đến. Fixture không cho timestamp của E9, nên không đủ dữ kiện tính on-time rate 7/9 hoặc 8/9. Báo 7/8 với nhãn “observed events” và báo thiếu E9 riêng.

`latest_load_age` lúc as-of là 00:21 - 00:20 = 1 phút. Dữ liệu vừa cập nhật nhưng E3 vẫn có delay 15 phút và population vẫn thiếu E9.

## 14. Mã tham chiếu Python tự chứa

Người học có thể lưu khối sau thành `quality_dimensions_reference.py` rồi tự chạy bằng Python 3.11. Mã dùng thư viện chuẩn, đồng hồ `AS_OF` cố định và không gọi API.

Đây là phép tính fixture để hiểu định nghĩa metric, không phải framework chất lượng production. Các `assert` mô tả kết quả kỳ vọng, không phải báo cáo mã đã được chạy khi soạn bài.

```python
from __future__ import annotations

import csv
from datetime import datetime, timedelta
import io


CSV_TEXT = """event_id,customer_id,event_at,available_at,status,currency,amount
E1,C1,2025-07-01T00:00:00Z,2025-07-01T00:02:00Z,PAID,VND,100
E2,C1,2025-07-01T00:03:00Z,2025-07-01T00:04:00Z,PAID,VND,50
E2,C1,2025-07-01T00:03:00Z,2025-07-01T00:04:00Z,PAID,VND,50
E3,,2025-07-01T00:05:00Z,2025-07-01T00:20:00Z,PAID,VND,40
E4,C9,2025-07-01T00:06:00Z,2025-07-01T00:07:00Z,PAID,VND,200
E5,C2,2025-07-01T00:07:00Z,2025-07-01T00:08:00Z,REFUNDED,VND,-30
E6,C2,2025-07-01T00:08:00Z,2025-07-01T00:09:00Z,REFUNDED,VND,30
E7,C3,2025-07-01T00:09:00Z,2025-07-01T00:10:00Z,PAID,XXX,10
E8,C3,2025-07-01T00:10:00Z,2025-07-01T00:11:00Z,PAID,VND,1000000
"""
EXPECTED_IDS = {f"E{number}" for number in range(1, 10)}
MASTER_CUSTOMERS = {"C1", "C2", "C3"}
ALLOWED_CURRENCIES = {"VND", "USD"}
ALLOWED_STATUSES = {"PAID", "REFUNDED"}
VERIFIED = {
    "E1": ("VND", 100),
    "E4": ("VND", 250),
    "E5": ("VND", -30),
    "E8": ("VND", 1000000),
}


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Offset required")
    return parsed


AS_OF = timestamp("2025-07-01T00:21:00Z")
WINDOW_START = timestamp("2025-07-01T00:00:00Z")
WINDOW_END = timestamp("2025-07-01T00:15:00Z")
SLA = timedelta(minutes=5)


def read_snapshot() -> list[dict]:
    rows = []
    for raw in csv.DictReader(io.StringIO(CSV_TEXT)):
        row = {
            **raw,
            "event_at": timestamp(raw["event_at"]),
            "available_at": timestamp(raw["available_at"]),
            "amount": int(raw["amount"]),
        }
        if not WINDOW_START <= row["event_at"] < WINDOW_END:
            raise ValueError("Fixture row outside event window")
        if row["available_at"] > AS_OF:
            raise ValueError("Fixture row not observable at AS_OF")
        rows.append(row)
    return rows


def unique_events(rows: list[dict]) -> tuple[list[dict], int]:
    by_id: dict[str, dict] = {}
    duplicate_excess = 0
    for row in rows:
        event_id = row["event_id"].strip()
        if not event_id:
            raise ValueError("Missing event key requires a separate policy")
        previous = by_id.get(event_id)
        if previous is not None:
            if previous != row:
                raise ValueError(f"Conflicting duplicate {event_id}")
            duplicate_excess += 1
        else:
            by_id[event_id] = row
    return [by_id[key] for key in sorted(by_id)], duplicate_excess


def ratio(name: str, numerator: int, denominator: int) -> str:
    if denominator == 0:
        return f"{name}: UNKNOWN denominator=0"
    return (
        f"{name}: {numerator}/{denominator}"
        f" = {100 * numerator / denominator:.2f}%"
    )


def main() -> None:
    raw = read_snapshot()
    events, duplicate_excess = unique_events(raw)
    observed_ids = {row["event_id"] for row in events}
    missing_ids = EXPECTED_IDS - observed_ids
    unexpected_ids = observed_ids - EXPECTED_IDS

    missing_customer = [
        row["event_id"] for row in events
        if not row["customer_id"].strip()
    ]
    known_customer_rows = [
        row for row in events if row["customer_id"].strip()
    ]
    orphan_ids = [
        row["event_id"] for row in known_customer_rows
        if row["customer_id"] not in MASTER_CUSTOMERS
    ]
    linked = sum(
        row["customer_id"] in MASTER_CUSTOMERS for row in events
    )
    invalid_currency = [
        row["event_id"] for row in events
        if row["currency"] not in ALLOWED_CURRENCIES
    ]
    invalid_status = [
        row["event_id"] for row in events
        if row["status"] not in ALLOWED_STATUSES
    ]

    def sign_consistent(row: dict) -> bool:
        return (
            row["status"] == "PAID" and row["amount"] >= 0
        ) or (
            row["status"] == "REFUNDED" and row["amount"] <= 0
        )

    inconsistent_sign = [
        row["event_id"] for row in events if not sign_consistent(row)
    ]
    negative_delay = []
    late_ids = []
    on_time = 0
    for row in events:
        delay = row["available_at"] - row["event_at"]
        if delay < timedelta(0):
            negative_delay.append(row["event_id"])
        elif delay <= SLA:
            on_time += 1
        else:
            late_ids.append(row["event_id"])

    verified_rows = [
        row for row in events if row["event_id"] in VERIFIED
    ]
    accuracy_failures = [
        row["event_id"] for row in verified_rows
        if (row["currency"], row["amount"]) != VERIFIED[row["event_id"]]
    ]
    matched = len(verified_rows) - len(accuracy_failures)
    latest_load_age = AS_OF - max(row["available_at"] for row in events)

    assert len(raw) == 9 and len(events) == 8
    assert duplicate_excess == 1
    assert missing_ids == {"E9"} and unexpected_ids == set()
    assert missing_customer == ["E3"]
    assert orphan_ids == ["E4"] and linked == 6
    assert invalid_currency == ["E7"] and invalid_status == []
    assert inconsistent_sign == ["E6"]
    assert negative_delay == [] and late_ids == ["E3"] and on_time == 7
    assert accuracy_failures == ["E4"] and matched == 3
    assert latest_load_age == timedelta(minutes=1)

    print(f"raw={len(raw)} unique={len(events)} duplicate_excess={duplicate_excess}")
    print(f"missing={sorted(missing_ids)} unexpected={sorted(unexpected_ids)}")
    print(ratio("population_completeness", len(EXPECTED_IDS & observed_ids), len(EXPECTED_IDS)))
    print(ratio("customer_field_completeness", len(events) - len(missing_customer), len(events)))
    print(ratio("referential_match_nonempty", linked, len(known_customer_rows)))
    print(ratio("linkable_all_observed", linked, len(events)))
    print(ratio("currency_validity", len(events) - len(invalid_currency), len(events)))
    print(ratio("status_amount_consistency", len(events) - len(inconsistent_sign), len(events)))
    print(ratio("on_time_observed", on_time, len(events)))
    print(ratio("accuracy_amount_currency_verified", matched, len(verified_rows)))
    print(ratio("verification_coverage_observed", len(verified_rows), len(events)))
    print(f"latest_load_age_seconds={int(latest_load_age.total_seconds())}")


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng:

```text
raw=9 unique=8 duplicate_excess=1
missing=['E9'] unexpected=[]
population_completeness: 8/9 = 88.89%
customer_field_completeness: 7/8 = 87.50%
referential_match_nonempty: 6/7 = 85.71%
linkable_all_observed: 6/8 = 75.00%
currency_validity: 7/8 = 87.50%
status_amount_consistency: 7/8 = 87.50%
on_time_observed: 7/8 = 87.50%
accuracy_amount_currency_verified: 3/4 = 75.00%
verification_coverage_observed: 4/8 = 50.00%
latest_load_age_seconds=60
```

Hàm ratio chọn UNKNOWN khi denominator bằng 0. Một sản phẩm khác có thể định nghĩa NOT_APPLICABLE cho một số trường hợp rỗng, nhưng phải viết chính sách cụ thể thay vì tự đổi thành 100%.

Mã từ chối duplicate xung đột thay vì tự bỏ một bản. Nó cũng chỉ chấp nhận timestamp parse được và key có sẵn; trong pipeline thực, các dòng không parse được phải được đếm/quarantine, không biến mất khỏi metric.

## 15. Chọn chiều ưu tiên cho từng consumer

Không lấy kết quả fixture rồi đặt ngưỡng sao cho mọi rule đều đạt. Quy tắc phải xuất phát từ hậu quả lỗi và được chủ sản phẩm thống nhất trước khi dùng để công bố.

### Consumer A: theo dõi luồng trực tiếp

Giả sử đội vận hành cần biết sự kiện có đến serving trong 5 phút. Khi luồng có vấn đề, màn hình tình trạng phải báo vấn đề, không biến mất vì quality gate ngăn cả metric được công bố.

Ưu tiên:

- Timeliness của event đã quan sát.
- Completeness theo nguồn expected nếu có.
- Lỗi timestamp và độ bao phủ quan sát.
- Freshness để phát hiện cả nguồn hoặc pipeline ngừng cập nhật.

Với fixture, cần báo “1/8 event quan sát bị trễ, thiếu expected E9, latest availability cách một phút”. Không ghi “nguồn khỏe vì vừa load một phút trước”.

Một ngưỡng minh họa có thể là cảnh báo khi on-time rate dưới 99% trên cửa sổ có định nghĩa, hoặc phát hiện expected ID chưa tới hạn/đã quá hạn. 99% là lựa chọn giả định của consumer này, không là mặc định ngành. Với chỉ 8 event, một lỗi làm tỷ lệ thay đổi lớn; phải giữ cả số lỗi tuyệt đối để diễn giải.

### Consumer B: kết quả đối soát một đợt đã chốt

Giả sử sản phẩm yêu cầu có đủ mọi expected event, không cộng trùng, currency thuộc domain và amount khớp quy tắc/chứng cứ cần thiết trước công bố.

Ưu tiên:

- Completeness population.
- Uniqueness tại grain của event.
- Validity currency và consistency status/amount.
- Accuracy/đối soát với reference phù hợp.
- Timeliness theo hạn chốt, khác với SLA live 5 phút.

Fixture chưa được phép công bố kết quả đã chốt: thiếu E9, E7 có currency chưa dùng được, E6 có dấu amount không phù hợp, E4 sai amount đã xác minh. Dedup E2 chỉ giải một lỗi trong chuỗi.

Accuracy trên mẫu 3/4 không chứng minh amount của các event ngoài mẫu. Nếu sản phẩm cần đối soát toàn population, phải có reference/ledger và quy trình đủ phạm vi; một test mẫu không thể thay yêu cầu đó.

### Consumer C: tra cứu theo khách hàng

Giả sử bảng serving chỉ nhận record có customer ID và liên kết hợp lệ. Completeness customer và consistency liên kết trở thành điều kiện trực tiếp.

E3/E4 chưa đủ điều kiện vào phần tra cứu theo customer. Có thể cách ly chúng và công bố phần còn lại nếu hợp đồng cho phép, nhưng phải báo hai record bị cách ly và không gọi phần đã lọc là toàn bộ snapshot đầy đủ.

Khách hàng C1 có nhiều event không là lỗi uniqueness của customer. Khóa serving có thể cần event ID hoặc quan hệ customer–event, không ép customer ID duy nhất trên bảng giao dịch.

Mỗi consumer cũng cần validity của thuộc tính hiển thị. Việc một record liên kết được customer không cho phép âm thầm hiển thị currency chưa xác định hoặc amount mâu thuẫn.

## 16. Ngưỡng, số lỗi và chi phí quyết định

Một rule cần đủ ba phần:

```text
đo cái gì
mức nào được dùng cho mục đích nào
vượt mức thì làm gì
```

| Kiểu quy tắc | Khi hữu ích | Ví dụ |
|---|---|---|
| Bất biến chính xác | Điều kiện không được vi phạm theo hợp đồng | Key của bảng trạng thái phải duy nhất |
| Ngưỡng tỷ lệ | Có tolerance được thống nhất | Tối đa X% record có thuộc tính tùy chọn trống |
| Ngưỡng số lượng | Một số lỗi nhỏ vẫn nghiêm trọng | Không chấp nhận event ID xung đột |
| Ngưỡng độ lớn | Ảnh hưởng phụ thuộc quy mô sai lệch | Sai lệch amount tuyệt đối theo đơn vị |
| Ngưỡng thời gian | Có hạn sử dụng | Partition phải ready trước mốc chốt |
| Dấu hiệu thống kê | Phát hiện thay đổi cần điều tra | Volume lệch khỏi baseline theo mùa |

Một ngưỡng thống kê phát hiện bất thường không tự xác nhận dữ liệu sai. Doanh số có thể tăng thật do chương trình bán hàng; volume bình thường cũng có thể chứa tập khách hàng sai.

Đối với validity, domain phải được quản lý theo version. Thêm một status mới có thể là thay đổi nguồn hợp lệ cần cập nhật contract, hoặc là dữ liệu ngoài hợp đồng hiện tại. Không tự mở mọi domain để test hết lỗi.

Khi xác định ngưỡng, trao đổi:

- Hậu quả của việc cho dữ liệu sai đi qua.
- Hậu quả của việc chặn dữ liệu đúng.
- Thời gian còn lại để sửa trước lúc consumer cần.
- Có thể công bố một phần hoặc một bản tạm thời rõ nhãn không.
- Ai được chấp thuận ngoại lệ và ngoại lệ hết hạn khi nào.
- Có đủ dữ kiện để đo phạm vi cần cam kết không.

Nếu rule là điều kiện bắt buộc, không để nhiều rule dễ đạt bù điểm cho nó. Một score tổng có thể phục vụ tổng quan, nhưng quyết định công bố phải đọc các điều kiện chặn riêng.

## 17. Quyết định sử dụng: đạt, không đạt, chưa biết, không áp dụng

Một kết quả đo nên có trạng thái tách bạch:

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Có bằng chứng trong phạm vi được định nghĩa và đạt ngưỡng |
| FAIL | Đo được và vi phạm ngưỡng |
| UNKNOWN | Thiếu dữ liệu, lỗi phép đo hoặc reference chưa đủ để kết luận |
| NOT_APPLICABLE | Rule không áp dụng cho đối tượng/trường hợp đã định nghĩa |

Ví dụ:

- Query không truy cập được registry: completeness là UNKNOWN, không phải 100%.
- Không có record nào cần thuộc tính tùy chọn: rule có thể NOT_APPLICABLE theo policy.
- Mẫu reference không chứa E3: accuracy của E3 chưa biết, không phải đúng.
- Customer ID E3 trống: field completeness FAIL; không làm nó biến thành một match master.
- Nguồn xác nhận không có giao dịch: có thể PASS completeness của tập rỗng, nếu bằng chứng xác nhận được quản lý.

Thiếu reference là giới hạn quan sát, khác với dữ liệu bị chứng minh sai. Tuy nhiên một consumer có thể yêu cầu “UNKNOWN cũng chặn công bố” nếu bằng chứng bắt buộc chưa có.

Quyết định có thể gồm:

```text
RELEASED       đạt các điều kiện của bản công bố này
PROVISIONAL    được dùng có điều kiện, có phạm vi và thời hạn rõ
BLOCKED        vi phạm hoặc thiếu bằng chứng bắt buộc
QUARANTINED    một phần record bị tách khỏi luồng dùng
```

Tên trạng thái là quy ước thiết kế trong bài, không phải enum chung của mọi công cụ. Cần mô tả consumer được phép làm gì với từng trạng thái.

## 18. Một quy tắc chất lượng có thể review

Ví dụ cho consumer tra cứu:

```yaml
rule_id: customer_linkability_v1
product: customer_order_lookup
dimension: consistency
grain: unique_business_event
scope:
  snapshot: orders-observed-v1
  event_window_start: "2025-07-01T00:00:00Z"
  event_window_end: "2025-07-01T00:15:00Z"
  as_of: "2025-07-01T00:21:00Z"
population:
  includes: all_observed_unique_events_requiring_customer
  duplicate_policy: exact_payload_duplicate_removed
measure:
  numerator: events_with_nonempty_customer_matching_master
  denominator: observed_unique_events_requiring_customer
  evidence: customer_master_snapshot_v1
threshold:
  required_fraction: 1.0
  missing_reference_result: UNKNOWN
action:
  failed_records: quarantine
  partial_release: requires_explicit_product_policy
owners:
  producer: order_source_team
  reference: customer_master_team
  consumer: customer_lookup_owner
```

Đây là hồ sơ hợp đồng, không phải cấu hình chạy trực tiếp của dbt, Spark hoặc một thư viện kiểm tra.

Trong fixture, kết quả metric này là 6/8. Hai nguyên nhân cần ghi riêng: E3 không có ID, E4 có ID nhưng không match. Nếu chỉ thông báo “linkability 75%”, người xử lý chưa biết sửa ở source hay master.

Cần bổ sung version của query/logic và timestamp hiệu lực master. Khi customer master thay đổi, phải biết metric đã dùng snapshot nào để tái lập kết luận.

Không lưu dữ liệu nhạy cảm không cần thiết vào hồ sơ lỗi. Có thể giữ event ID và tham chiếu tới nơi được cấp quyền xem chi tiết.

## 19. Từ hợp đồng đến các truy vấn kiểm tra

Các SQL sau minh họa trên PostgreSQL với các bảng đã có. Chúng chưa tạo schema hay kết nối và không được báo là đã chạy.

Giả định:

- `quality_lab.events_unique` chứa grain event sau bước dedup có kiểm soát.
- `snapshot_id` chỉ rõ dữ liệu quan sát, timestamp dùng `timestamptz`.
- `expected_events` là registry độc lập.
- `customer_master` có một ID duy nhất trong snapshot được chọn.
- Người triển khai phải giữ lại raw metric và duplicate conflict ở bước trước.

### Expected IDs bị thiếu

```sql
select e.event_id
from quality_lab.expected_events e
left join quality_lab.events_unique o
  on o.snapshot_id = 'orders-observed-v1'
 and o.event_id = e.event_id
where e.registry_version = 'expected-orders-v1'
  and o.event_id is null;
```

Cần kiểm tra unexpected IDs theo chiều ngược lại. Chỉ có đủ N hàng không chứng minh đủ đúng N expected keys.

### Field completeness với chuỗi trống

```sql
select
    count(*) as denominator,
    count(*) filter (
        where nullif(trim(customer_id), '') is not null
    ) as populated,
    count(*) filter (
        where nullif(trim(customer_id), '') is null
    ) as missing
from quality_lab.events_unique
where snapshot_id = 'orders-observed-v1';
```

Không có WHERE loại bỏ row thiếu customer trước phép đo. Nếu loại trước, mẫu số sẽ nhỏ đi và kết quả đẹp hơn một cách sai nghĩa.

### Domain và dấu amount

```sql
select event_id, status, currency, amount
from quality_lab.events_unique
where snapshot_id = 'orders-observed-v1'
  and (
       status is null
       or status not in ('PAID', 'REFUNDED')
       or currency is null
       or currency not in ('VND', 'USD')
       or amount is null
       or (status = 'PAID' and amount < 0)
       or (status = 'REFUNDED' and amount > 0)
  );
```

SQL xử lý NULL tường minh. Biểu thức `currency not in (...)` đơn lẻ không chọn ra NULL theo logic ba giá trị của SQL.

### Relationship với lý do riêng

```sql
select
    f.event_id,
    case
        when nullif(trim(f.customer_id), '') is null then 'MISSING_CUSTOMER_ID'
        when d.customer_id is null then 'UNMATCHED_CUSTOMER_ID'
    end as reason
from quality_lab.events_unique f
left join quality_lab.customer_master d
  on d.master_version = 'customer-master-v1'
 and d.customer_id = f.customer_id
where f.snapshot_id = 'orders-observed-v1'
  and (
       nullif(trim(f.customer_id), '') is null
       or d.customer_id is null
  );
```

Nếu master có lịch sử, thêm predicate hiệu lực theo event time. Đồng thời kiểm tra cardinality: hai master rows cùng match một fact có thể làm downstream nhân hàng.

### Timeliness trên events quan sát

```sql
select event_id,
       available_at - event_at as observed_delay,
       case
           when available_at is null or event_at is null then 'UNKNOWN'
           when available_at < event_at then 'INVALID_TIME_ORDER'
           when available_at <= event_at + interval '5 minutes' then 'ON_TIME'
           else 'LATE'
       end as result
from quality_lab.events_unique
where snapshot_id = 'orders-observed-v1';
```

Truy vấn không đo event chưa tới bảng. Muốn tính SLA của missing expected events cần registry có thời điểm sự kiện/deadline đủ để đánh giá.

## 20. Dùng dbt và Spark để thực thi đúng phép đo

dbt data tests có thể biểu diễn assertion trên model/source; một singular test thường là query trả về bản ghi vi phạm. Các test generic phổ biến bao gồm không null, duy nhất, giá trị thuộc domain và quan hệ tham chiếu. Việc test đạt chỉ xác nhận assertion trong phạm vi query, không chứng minh mọi chiều. [Tài liệu dbt về data tests](https://docs.getdbt.com/docs/build/data-tests).

Ví dụ singular test cho dấu refund:

```sql
select event_id, status, amount
from {{ ref('orders_unique') }}
where status = 'REFUNDED'
  and amount > 0
```

Đây là nội dung một test trong project đã có model tương ứng. Nó không sửa amount và không chứng minh reference accuracy. Cần test riêng cho NULL/domain nếu hợp đồng yêu cầu.

Một `unique` test phải gắn khóa đúng grain. Test customer ID unique trên bảng một dòng mỗi event sẽ báo lỗi nhiều khách hàng có nhiều giao dịch bình thường.

dbt khai báo sources giúp mô tả nguồn, dependency và các kiểm tra liên quan; freshness là một cơ chế riêng cần cấu hình theo phiên bản đang dùng. Không chép một recipe của phiên bản khác rồi coi là bằng chứng phép đo đã đúng. [Tài liệu dbt về sources](https://docs.getdbt.com/docs/build/sources).

Với Spark, vẫn cần giữ cùng định nghĩa:

- Chọn đúng snapshot, cửa sổ event và as-of.
- Phân biệt `count(*)`, count non-null và distinct key.
- Phát hiện duplicate conflict trước một thao tác loại trùng.
- Không dựa vào thứ tự partition để chọn bản thắng.
- Chốt timezone và kiểu timestamp trước khi tính delay.
- Trả metric và tham chiếu mẫu lỗi, tránh thu toàn bộ dữ liệu lớn về driver.
- Đo riêng dữ liệu không parse được thay vì để nó bị lọc mất.

Một engine xử lý phân tán không tự quyết định mẫu số, severity hoặc quyền công bố. Những phần đó vẫn thuộc hợp đồng sản phẩm dữ liệu.

## 21. Đặt kiểm tra ở các lớp của pipeline

| Lớp | Bằng chứng phù hợp | Hành động khi lỗi |
|---|---|---|
| Thu thập/raw | File/shard/offset, schema nhận, timestamp đến | Giữ bản gốc và trạng thái tiếp nhận |
| Chuẩn hóa | Parse, đơn vị, timezone, domain, key | Tách lỗi có lý do, không mất dấu vết |
| Curated | Grain, duplicate, relationship, quy tắc nghiệp vụ | Chặn/cách ly theo contract |
| Sản phẩm/serving | Population, deadline, đối soát và phạm vi dùng | Công bố có trạng thái, version và quality evidence |
| Sau công bố | Dữ liệu muộn, sự cố reference, phản hồi người dùng | Revision/thu hồi/thông báo và đối soát lại |

Không cần chạy mọi test đắt tiền ở mọi lớp. Chọn điểm có đủ bằng chứng và còn kịp hành động. Một lỗi cấu trúc có thể phát hiện sớm; completeness theo đợt chốt có thể cần chờ manifest; accuracy có thể cần quy trình chứng từ bên ngoài.

Cần bảo vệ cả phần không thể đưa vào curated. Nếu pipeline bỏ 10% raw rows do parse lỗi rồi chạy not-null trên phần còn lại, curated có thể 100% not-null nhưng sản phẩm mất population đáng kể.

Một báo cáo nên có cân bằng dòng:

```text
raw_received
= accepted
+ exact_duplicates
+ quarantined
+ excluded_by_explicit_scope
```

Từng nhóm phải được định nghĩa để không đếm lặp. Duplicate xung đột hoặc dòng thiếu key cần policy riêng; không tự nhét vào một nhóm cho số liệu cân bằng.

Không dùng chất lượng để hợp thức hóa việc sửa dữ liệu không có chứng cứ. Điền customer thiếu bằng một khách hàng phổ biến có thể làm completeness tăng nhưng accuracy và quyền sử dụng xấu đi.

## 22. Quan sát, lineage và xử lý sự cố

Mỗi lần kiểm tra nên lưu:

```text
rule_id và rule_version
product/consumer
dataset và snapshot
event_window và as_of
grain, numerator, denominator
result và threshold
reference_version
query/code_artifact
failing_ids hoặc tham chiếu mẫu lỗi
owner, action, publication_decision
observed_at
```

Timestamp `observed_at` phục vụ vận hành; as-of và cửa sổ mô tả dữ liệu mà kết luận áp dụng. Chạy lại vào ngày khác với nguồn đã đổi có thể cho metric khác nếu không chốt snapshot.

Metric tổng hợp cần có cách điều tra: từ một tỷ lệ xuống rule, partition và lý do. Không đặt mọi event ID làm nhãn metric không giới hạn; giữ chi tiết ở nơi có quyền truy cập và retention phù hợp.

Khi một quality gate không đạt:

1. Xác nhận rule/snapshot/reference có đúng không.
2. Phân loại lỗi dữ liệu, lỗi phép đo hoặc thay đổi hợp đồng.
3. Xác định consumer/partition bị ảnh hưởng từ lineage.
4. Áp quyết định công bố, cách ly hoặc bản tạm theo policy.
5. Sửa nguyên nhân ở nguồn hoặc logic được sở hữu.
6. Đo lại đúng phạm vi và ghi version/quyết định mới.

Nếu reference service không truy cập được, báo UNKNOWN/measurement failure riêng. Không để một outage của công cụ bị diễn giải thành dữ liệu đã được xác minh đúng.

Một ngoại lệ cần có phạm vi, owner, lý do và ngày hết hạn. Tắt rule vô thời hạn rồi tiếp tục hiển thị “quality pass” làm mất bằng chứng mà consumer đang dựa vào.

## 23. Các nhầm lẫn cần tránh khi chọn chiều chất lượng

| Nhận định vội | Vì sao chưa đủ | Cách diễn đạt có căn cứ |
|---|---|---|
| “Không null nên đủ dữ liệu” | Chỉ đo những hàng đã có | Báo field completeness và population completeness riêng |
| “Có 9 hàng nên đủ 9 event” | Một hàng có thể là giao lại | So expected keys; raw fixture có 9 hàng nhưng thiếu E9 |
| “Unique ratio bằng completeness” | Có thể trùng con số do tình cờ | Ghi riêng tử số/mẫu số; fixture đều 8/9 nhưng đo việc khác |
| “Currency là chuỗi ba ký tự nên đúng” | Đúng định dạng không chứng minh domain/ý nghĩa | Kiểm tra domain sản phẩm và reference khi cần |
| “Amount dương nên chính xác” | E4 dương nhưng không khớp chứng từ | Phân biệt validity với accuracy |
| “Amount âm luôn sai” | Refund có thể âm theo hợp đồng | Kiểm tra có điều kiện theo loại giao dịch |
| “Master match nên đúng khách hàng” | ID hợp lệ vẫn có thể gán sai người | Ghi phạm vi bằng chứng tham chiếu, cần đối chiếu liên kết thực tế |
| “Freshness một phút nên mọi event đúng hạn” | Hàng mới nhất che event trễ/thiếu | Báo per-event delay và completeness |
| “Accuracy 75% của toàn bảng” | Chỉ bốn event được xác minh | Báo 3/4 verified, coverage 4/8 observed |
| “Tăng threshold cho test qua là sửa lỗi” | Đổi tiêu chuẩn, không sửa dữ liệu | Review rủi ro và version contract |
| “Loại dòng lỗi rồi model 100% sạch” | Mất population có thể bị che | Báo lượng cách ly và quyết định consumer |
| “Tất cả test xanh nên dùng được mọi nơi” | Chỉ kiểm tra một tập assertion | Nêu product, scope và điều chưa xác minh |

Một rule có thể được viết đúng SQL nhưng sai nhu cầu. Ví dụ `email not null` không giúp bảng tổng doanh thu nếu email không tham gia phép tính, trong khi thiếu một partition nguồn lại không được kiểm tra.

Ngược lại, không cần bỏ mọi test cấu trúc vì chúng chưa chứng minh accuracy. Chúng là lớp bảo vệ cần thiết khi chọn đúng grain và được đặt trong một hợp đồng đủ rộng.

Có thể bắt đầu bằng ít rule nhưng gắn với các lỗi gây tác động thực tế. Thêm rule khi có nhu cầu/bằng chứng, tránh một danh sách dài không có owner hoặc hành động.

## 24. Bài tập thực hành

Dùng đúng dữ kiện fixture và as-of đã nêu, trừ khi đề nói khác.

1. Vì sao 9 hàng raw không chứng minh đã có đủ 9 expected event?
2. Tính customer field completeness trên event sau dedup. Có được bỏ E3 khỏi mẫu số vì nó không có customer ID không?
3. Vì sao referential match là 6/7 nhưng khả năng liên kết trên toàn observed population là 6/8?
4. Tính population completeness. Cần nguồn nào để biết thiếu E9?
5. E4 đạt kiểu số, amount dương, currency VND. Nó đạt accuracy amount không? Bằng chứng nào quyết định?
6. E5 amount -30 và status REFUNDED có phải lỗi validity chung không?
7. E8 amount một triệu được reference xác nhận. Một rule nhỏ hơn một triệu sẽ gây loại lỗi quyết định nào?
8. Latest availability age là bao nhiêu phút? Nó có chứng minh per-event SLA 5 phút đạt không?
9. Có thể tính on-time rate 7/9 cho toàn expected population từ fixture hiện tại không?
10. Accuracy amount/currency trên verified sample và coverage trên observed population là bao nhiêu?
11. Nếu reference được sinh từ cùng cột amount của target, việc khớp có chứng minh accuracy thực tế không?
12. Một script parse bỏ mất dòng timestamp lỗi trước mọi phép đo. Những metric nào có thể bị báo đẹp hơn thực tế?
13. Chọn ba chiều ưu tiên cho một màn hình tra cứu theo customer và viết một quyết định cho E3/E4.
14. Một ngày nguồn xác nhận không có sự kiện khác ngày không có manifest như thế nào?
15. Thiết kế một rule cho sản phẩm của bạn, gồm grain, population, as-of, numerator/denominator, reference, threshold, hành động và owner.

Bài mở rộng: tạo một bản fixture độc lập trong đó E2 giao lại với amount khác. Hãy xác định chính sách xử lý conflict trước khi viết code. Không tự sửa reference/expected để làm chương trình qua assert.

## 25. Tự đối chiếu

1. E2 có hai hàng vật lý, nên chỉ có E1–E8 là 8 event khác nhau. Expected registry có E1–E9; E9 thiếu. Duplicate có thể che missing khi chỉ nhìn count.
2. 7/8 = 87,5%. E3 vẫn cần customer theo hợp đồng nên phải ở mẫu số; loại nó sẽ đổi câu hỏi.
3. Có 7 event có customer ID; trong đó 6 match, E4 không match. Khi xét cả 8 event cần customer, E3 cũng chưa liên kết, nên 6/8 = 75%.
4. 8/9 ≈ 88,89%, dựa trên registry expected độc lập. Không suy missing population chỉ từ bảng observed.
5. Không. Reference đã xác minh amount E4 là 250 VND; target là 200. Đúng kiểu/range không thay thế đối chiếu thực tế.
6. Không theo hợp đồng của bài. Refund phải có amount ≤0 nên E5 đạt; E6 +30 mới vi phạm consistency dấu theo status.
7. Nó báo sai một giá trị được xác minh hợp lệ, tạo false positive và có thể chặn dữ liệu đúng. Không chọn ngưỡng chỉ vì giá trị trông lớn.
8. Một phút. E3 có delay 15 phút và on-time observed chỉ 7/8. Một load gần đây không chứng minh mọi event đúng hạn.
9. Không đủ dữ kiện. Chưa có event time/deadline của E9 để biết nó đã quá hạn hay chưa. Có thể báo 7/8 observed và thiếu expected E9 riêng.
10. Accuracy = 3/4 = 75%; verification coverage = 4/8 = 50%. Coverage trên expected population là 4/9, phải ghi rõ nếu dùng.
11. Không. Có thể chỉ xác nhận tính nhất quán của hai bản sao cùng nguồn lỗi. Cần biết độ độc lập và giá trị chứng cứ của reference.
12. Field completeness, uniqueness, validity và on-time rate có thể dùng mẫu số thiếu, làm sai diễn giải. Cần giữ rejected rows/parse failures và population trước lọc.
13. Ưu tiên completeness customer, consistency/master linkage và uniqueness đúng grain; thêm freshness/validity theo SLA. E3/E4 bị cách ly hoặc chặn theo policy, không được tự gán một customer để tăng tỷ lệ.
14. Trường hợp đầu có bằng chứng `EMPTY_CONFIRMED`; trường hợp sau là thiếu bằng chứng, có thể UNKNOWN hoặc FAIL theo deadline. Bảng chi tiết cùng 0 hàng chưa phân biệt được hai trạng thái.
15. Rule đạt yêu cầu nếu người khác tái lập được phép đo và biết khi nào phải hành động. “Đặt unique/not-null trên mọi cột” chưa trả lời được nhu cầu.

Điểm quan trọng khi tự đối chiếu là giải thích **metric đang nói về population nào**, không chỉ tính đúng phần trăm.

## 26. Mẫu hồ sơ quyết định sử dụng dữ liệu

Có thể ghi kết quả fixture theo cấu trúc sau:

```yaml
assessment:
  snapshot: orders-observed-v1
  grain: unique_business_event_after_exact_duplicate_removal
  event_window:
    start: "2025-07-01T00:00:00Z"
    end_exclusive: "2025-07-01T00:15:00Z"
  as_of: "2025-07-01T00:21:00Z"
  raw_rows: 9
  observed_unique_events: 8
  expected_events: 9
  duplicate_excess: 1
  missing_expected_ids: [E9]

measurements:
  customer_field_completeness:
    numerator: 7
    denominator: 8
    failures: [E3]
  referential_match_nonempty:
    numerator: 6
    denominator: 7
    failures: [E4]
  linkable_all_observed:
    numerator: 6
    denominator: 8
  currency_validity:
    numerator: 7
    denominator: 8
    failures: [E7]
  status_amount_consistency:
    numerator: 7
    denominator: 8
    failures: [E6]
  on_time_observed:
    numerator: 7
    denominator: 8
    late_ids: [E3]
    expected_population_sla: UNKNOWN
  amount_currency_accuracy_verified:
    numerator: 3
    denominator: 4
    failures: [E4]
    verified_ids: [E1, E4, E5, E8]
  verification_coverage_observed:
    numerator: 4
    denominator: 8
  latest_load_age_seconds: 60

decisions:
  closed_reconciliation:
    state: BLOCKED
    reasons:
      - missing_expected_event
      - unsupported_currency
      - inconsistent_status_amount
      - verified_amount_mismatch
    unresolved:
      - unverified_records_require_product_policy
  customer_lookup:
    state: REQUIRES_QUARANTINE_POLICY
    unlinked_ids: [E3, E4]
    additional_attribute_failures: [E6, E7]
  live_pipeline_health:
    state: ALERT
    reasons:
      - observed_event_late
      - expected_event_missing
    recent_load_does_not_override_alert: true
```

Các trạng thái là quy ước review trong bài, không phải output trực tiếp của mã Python hoặc enum của một sản phẩm cụ thể. Một assessment thật còn cần owner, rule version, master/reference version, artifact, bằng chứng thực thi và thời hạn xử lý.

Không sao chép hồ sơ trên thành một kết quả “đã chạy” cho hệ thống khác. Mọi con số áp dụng cho fixture đã cho; dữ liệu thật phải được đo đúng snapshot và hợp đồng của nó.

Một hồ sơ sử dụng dữ liệu nên giúp consumer biết:

- Dữ liệu có thể dùng cho quyết định nào.
- Chiều nào đã được kiểm tra và phạm vi kiểm tra.
- Những bản ghi/partition chưa đạt hoặc chưa biết.
- Có công bố tạm, cách ly hay chặn và vì sao.
- Khi nào sẽ có bản sửa/đối soát tiếp theo.
- Ai sở hữu quyết định và cách truy bằng chứng.

Chọn chiều chất lượng theo nhu cầu giúp biến một danh sách test thành một hợp đồng có thể đo, hành động và giải thích cho người sử dụng dữ liệu.
