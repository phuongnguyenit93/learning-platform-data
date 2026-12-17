# Kiểm tra tracking thiếu, sự kiện trùng và người dùng đi nhiều đường

## Mục tiêu học tập

Trong chương **Funnel và chuyển đổi** của module **DATA_ANALYTICS**, một funnel thường được vẽ rất gọn: người dùng đủ điều kiện → xem sản phẩm → bắt đầu thanh toán → hoàn tất booking. Nhưng luồng sản phẩm thật ít khi thẳng như hình vẽ. Người dùng có thể vào qua **deep link**, chọn sản phẩm từ **kết quả tìm kiếm**, quay lại xem một sản phẩm nhiều lần, chuyển thiết bị hoặc gặp lỗi ghi nhận sự kiện. Hệ thống ghi log cũng có thể **gửi lại cùng một event**, hoặc phát **hai event khác nhau cho cùng một booking**.

Vì vậy, một funnel có tỷ lệ hoàn tất thấp **không tự chứng minh người dùng đã bỏ cuộc tại bước đang báo cáo**. Trước khi tối ưu giao diện, phải chứng minh **mẫu số, sự kiện, thời gian, danh tính, nhánh và nguồn sự thật nghiệp vụ** đều được hiểu đúng.

Sau bài học, bạn có thể:

1. Chốt **cohort, đơn vị người dùng, mốc vào funnel, thứ tự các bước, cửa sổ theo dõi** và conversion theo cùng định nghĩa.
2. Phân biệt **thiếu tracking** với **người dùng đi theo nhánh hợp lệ không phát sự kiện của đường chuẩn**.
3. Phân biệt **retry trùng event_id**, **lặp thao tác thật có event_id khác nhau** và **phát nhiều sự kiện cho cùng booking_id**.
4. Đếm **người dùng duy nhất đã đạt từng bước theo đúng thứ tự**, không lấy tổng event rows làm số người.
5. Thiết kế funnel **đa nhánh (*path-aware funnel*)**, tránh đếm trùng một người đi qua nhiều nhánh.
6. Dùng **event_ts, received_at, session_id và identity unit** đúng cách để xử lý event đến muộn, chuyển phiên và cửa sổ.
7. Đối soát **client tracking** với **backend booking ledger** nhằm phát hiện sai lệch đo lường.
8. Thực hành **Python/pandas, SQL kiểu PostgreSQL và base R**, rồi viết chẩn đoán, giới hạn bằng chứng và kế hoạch khắc phục.

> Toàn bộ dữ liệu bài học là **giả lập, chỉ để học phương pháp**. Việc backend ghi nhận booking nhưng client thiếu một sự kiện tạo ra **tín hiệu nghi vấn cần điều tra**, không tự xác định chính xác SDK, mạng, consent hay đường đi nào gây ra lỗi. Không dùng các số ở đây như bằng chứng cho hiệu quả của một tính năng thật.

## 1. Câu hỏi kinh doanh: funnel thấp do người dùng hay do dữ liệu?

Giả sử một nền tảng cho thuê muốn hiểu:

> “Trong số người dùng đủ điều kiện bắt đầu quy trình đặt thuê, bao nhiêu người đã hoàn tất ít nhất một booking trong vòng 24 giờ, và họ rời quy trình ở đâu?”

Đội sản phẩm đề xuất bốn bước:

1. **eligible** — người dùng đủ điều kiện vào cohort, nguồn server.
2. **view_item** — xem chi tiết món hàng, nguồn client.
3. **checkout_started** — bắt đầu quy trình thanh toán, nguồn client.
4. **booking_completed** — booking hoàn tất, nguồn server.

Nếu chỉ nhìn các sự kiện của **đường chính**, ta có thể vô tình bỏ qua khách:

- Mở thẳng trang checkout từ deep link.
- Chọn món trong kết quả tìm kiếm mà không phát view_item.
- Đi qua cả trang chi tiết lẫn tìm kiếm rồi mới checkout.
- Hoàn tất booking trong backend nhưng client không gửi checkout_started.
- Nhấn xem món hai lần, khiến event rows nhiều hơn user.
- Hoàn tất một booking nhưng server gửi nhiều bản ghi trạng thái trùng nhau.

**Mục tiêu của analyst:** tách ba vấn đề khác nhau:

\[
\text{Hành vi thật}
\quad\ne\quad
\text{hành vi được ghi log}
\quad\ne\quad
\text{cách funnel định nghĩa hành vi}.
\]

Sai ở lớp nào cần kiểm tra lớp ấy. Không “sửa” conversion bằng cách đơn giản xóa các người dùng tạo ra số liệu bất tiện.

## 2. Hợp đồng đo lường phải được viết trước khi tính

Trong bài, ta sử dụng đúng một thí nghiệm quan sát giả lập, không có randomization.

| Thành phần | Định nghĩa |
| --- | --- |
| **Population** | **12 user_id** U01–U12 có sự kiện eligible trên server |
| **Cohort entry** | Lần eligible đầu tiên của mỗi user trong buổi sáng ngày **03/11/2026**, theo UTC |
| **Đơn vị** | **user_id** đã xác thực; không phải session_id, device_id hoặc event rows |
| **t0** | event_ts của eligible đầu tiên |
| **Outcome kinh doanh** | Có **ít nhất một booking_id completed trên nguồn booking ledger** trong vòng 24 giờ sau t0 |
| **Cửa sổ** | \([t0,\ t0+24\text{ giờ}]\); bước sau phải xảy ra **sau** bước trước |
| **Bước khám phá sản phẩm** | Một trong view_item, deep_link_checkout, search_result_select |
| **Bước checkout** | checkout_started; theo hợp đồng tracking, **mọi checkout hoàn tất phải từng đi qua checkout này** |
| **Bước thành công log** | booking_completed; có thể phát lại, cần đối soát booking_id |
| **Nguồn chuẩn booking** | Backend booking ledger có booking_id, user_id, checkout_intent_id, completed_at, status |
| **Quy tắc đếm** | Mỗi người tối đa **một lần ở mỗi stage**; mỗi booking_id tối đa một lần trong số booking nghiệp vụ |
| **Chất lượng dữ liệu** | Kiểm tra sự kiện trùng, identity, thứ tự, missing event, cửa sổ, logger source và độ đầy đủ |

### 2.1. Tử số và mẫu số phải có cùng grain

Chỉ số kinh doanh chính:

\[
\boxed{
CR_{\mathrm{business}}
=
\frac{\#\{\text{user thuộc eligible cohort có }\ge1\text{ booking completed trong 24h}\}}
{\#\{\text{user thuộc eligible cohort}\}}
}.
\]

Không dùng **số booking / số user** rồi gọi đó là user conversion rate nếu một user có nhiều booking.

Cũng không lấy số user đã đến checkout làm mẫu số rồi gọi đó là **conversion trên toàn cohort**. Tỷ lệ checkout→booking là metric **có điều kiện trên một stage** và trả lời câu hỏi khác.

### 2.2. Không lấy conversion từ việc “có event đâu đó trong kỳ”

Người dùng phải có **eligible tại t0** trước rồi mới được xét các stage sau t0, theo cửa sổ 24 giờ.

Nếu có booking trước t0 hoặc booking của một người ngoài cohort, nó **không** được tính vào conversion cohort này.

Định nghĩa \([t0,t0+24h]\) cho phép booking đúng thời điểm đóng cửa sổ; các event trung gian phải tăng theo event_ts. Hệ thống thật cần quy định rõ xử lý sự kiện cùng timestamp (tie-breaking theo sequence/order_id đáng tin).

## 3. Mô hình event: ba cấp khóa không được trộn

Một event thường có ít nhất:

| Trường | Ý nghĩa | Kiểm tra |
| --- | --- | --- |
| **event_id** | Một lần phát sinh sự kiện logic; retry nên giữ nguyên ID | Deduplicate bản gửi lại cùng event_id |
| **event_name** | eligible, view_item, checkout_started... | Phiên bản tracking plan và event allowlist |
| **event_ts** | Thời điểm hành vi xảy ra, UTC | Phải hợp lý và nhất quán với nguồn server |
| **received_at** | Thời điểm pipeline nhận event | Cho biết event đến muộn hoặc retry |
| **user_id** | Principal đã xác thực | Dùng cùng đơn vị cho mọi stage |
| **session_id** | Phiên quan sát | Có thể nhiều session trên một user |
| **source** | client hoặc server | Phân biệt lỗi instrumentation |
| **checkout_intent_id** | Khóa checkout nghiệp vụ | Nối đúng checkout với booking |
| **booking_id** | Khóa booking nghiệp vụ | Dedup conversion trên ledger |
| **schema_version** | Phiên bản hợp đồng sự kiện | Audit thay đổi |
| **analytics_allowed** | Quyền xử lý dữ liệu theo chính sách | Không tự giả định được phép trong thực tế |

Ba grain khác nhau:

- **Event:** có bao nhiêu lần logic event xảy ra?
- **User:** bao nhiêu người đã chạm bước?
- **Booking:** bao nhiêu booking nghiệp vụ hoàn tất?

Một user có thể thực sự xem món **hai lần** và tạo **hai event_id khác nhau**. Đây không nhất thiết là lỗi. Ngược lại, hai dòng có **cùng event_id** do retry thường chỉ là **một event logic**.

Một booking cũng có thể có **hai event_id booking_completed khác nhau** do bug/delivery, nên chỉ dedup event_id vẫn chưa đủ để đếm **booking duy nhất**.

## 4. Bộ dữ liệu giả lập: 12 người và nhiều con đường

Mọi người dùng trong bảng sau có đúng **một eligible event**; các bước diễn ra sau đó trong cùng ngày, theo thứ tự event_ts. Hình là **logic hành vi đã cấu hình cho ví dụ**, chưa bao gồm các dòng retry do pipeline thêm vào.

**Chú giải:** E = eligible; V = view_item; C = checkout_started; P = payment_submitted; B = booking_completed; D = deep_link_checkout; S = search_result_select.

| User | Chuỗi sự kiện logic theo thời gian | Booking completed? | Chẩn đoán ban đầu |
| --- | --- | --- | --- |
| **U01** | E → V → C → B | B01 | Đường chuẩn |
| **U02** | E → V → C → P → B | B02 | Có bước payment phụ |
| **U03** | E → V → C → B | B03 | Một event C bị gửi lại cùng event_id |
| **U04** | E → V → B | B04 | **Thiếu C trên client**, có checkout intent trong ledger |
| **U05** | E → D → C → B | B05 | **Deep link** bỏ qua V hợp lệ |
| **U06** | E → V → V → C | — | Xem món **hai lần thật**, chưa booking |
| **U07** | E → V | — | Không tới checkout |
| **U08** | E → S → C → B | B08 | **Search path**, event C đến pipeline trễ |
| **U09** | E → V → C | — | Bắt đầu checkout, chưa booking |
| **U10** | E | — | Chỉ vào cohort |
| **U11** | E → V → C → P → B | B11 | Một event B bị gửi lại cùng event_id |
| **U12** | E → V → S → C → B | B12 | Đi qua **hai nhánh**, có thêm event B cùng booking_id nhưng event_id mới |

Trong ví dụ:

- **D** và **S** là những đường khám phá món hàng **hợp lệ**, không phải lỗi tracking.
- Sự kiện C được yêu cầu bởi hợp đồng **trước mọi B**, trên tất cả các đường.
- **U04** có B04 với **checkout_intent_id=CI04** ở ledger nhưng client thiếu C; cần điều tra chênh lệch giữa server và client.
- **U06** có hai lần xem V, **hai event_id khác nhau**; người này vẫn chỉ là **một user ở bước V**.
- **U12** phát cả V và S; nếu cộng số người trên hai nhánh thì **đếm U12 hai lần**.

### 4.1. Đối soát sự kiện logic, chưa tính retry

| event_name | Số event logic | Số user duy nhất |
| --- | ---: | ---: |
| eligible | **12** | **12** |
| view_item | **10** | **9** |
| deep_link_checkout | **1** | **1** |
| search_result_select | **2** | **2** |
| checkout_started | **9** | **9** |
| payment_submitted | **2** | **2** |
| booking_completed | **8** | **8** |
| **Tổng event logic** | **44** | **12 user trong toàn tập** |

Vì U06 xem hai lần, **10 view_item events** không bằng **9 người đã xem**.

Số event của ba nhánh khám phá là:

\[
10+1+2=\boxed{13\text{ events}}.
\]

Tổng số **user khác nhau** qua ba nhánh là:

\[
|\text{V}\cup\text{D}\cup\text{S}|=\boxed{11}.
\]

Ngay cả cộng **distinct users theo từng nhánh** cũng có:

\[
9+1+2=12>11,
\]

vì **U12 nằm trong cả V và S**. Đó là lý do cần **union distinct user_id** tại stage chung, không cộng cột nhánh.

### 4.2. Cùng booking, nhiều event và sự kiện đến muộn

Sau khi 44 event logic phát sinh:

1. **U03:** checkout_started được **gửi lại** một dòng có **cùng event_id**.
2. **U11:** booking_completed được **gửi lại** một dòng có **cùng event_id**.
3. **U12:** booking_completed được phát **thêm một event_id mới**, nhưng **vẫn cùng booking_id=B12**.
4. **U08:** checkout_started có event_ts trước booking, nhưng **received_at sau booking** do gửi muộn; đây là đảo thứ tự **ingestion**, không phải đảo thứ tự hành vi.

Vì vậy:

| Đơn vị đếm | Số lượng |
| --- | ---: |
| Dòng event thô sau retries và emission bổ sung | **47** |
| Distinct event_id trên raw | **45** |
| Dòng còn lại sau dedup cùng event_id | **45** |
| Dòng còn lại sau tiếp tục dedup booking_completed theo booking_id | **44** |
| Dòng booking_completed trong raw | **10** |
| Dòng booking_completed sau dedup event_id | **9** |
| Booking_id unique sau đối soát ledger | **8** |

**Không** có nghĩa phải xóa event V thứ hai của U06: nó có event_id khác và là thao tác hợp lệ. Chỉ có **hai dòng retry cùng event_id** và **một emission dư cho cùng booking_id**.

## 5. Sơ đồ funnel: tuyến tính, đa nhánh và kết quả nghiệp vụ

### 5.1. Funnel tuyến tính nghiêm ngặt

Funnel “đường chính”:

~~~mermaid
flowchart LR
    E["eligible"] --> V["view_item"]
    V --> C["checkout_started"]
    C --> B["booking_completed"]
~~~

Người dùng chỉ được tính vào stage \(j\) nếu đã đạt **mọi stage trước đó theo đúng thứ tự event_ts** trong cửa sổ 24 giờ.

Đếm từ bảng giả lập:

| Stage | User đã đạt **theo chuỗi E→V→C→B** | So với cohort 12 |
| --- | ---: | ---: |
| eligible | **12** | 100,00% |
| view_item sau eligible | **9** | 75,00% |
| checkout_started sau view_item | **7** | 58,33% |
| booking_completed sau checkout | **5** | **41,67%** |

Những user hoàn tất đủ chuỗi là **U01, U02, U03, U11, U12**.

Tỷ lệ chuyển từng bước:

\[
CR_{E\rightarrow V}=\frac9{12}=\boxed{75\%},
\]

\[
CR_{V\rightarrow C}=\frac7{9}\approx\boxed{77{,}78\%},
\]

\[
CR_{C\rightarrow B}=\frac5{7}\approx\boxed{71{,}43\%}.
\]

Đây là các **stage-to-stage conditional conversions**. Tổng tỷ lệ cuối trên cohort là \(5/12\), không phải \(5/7\).

### 5.2. Vì sao 5/12 không phải conversion kinh doanh?

Trong 8 user có booking ở ledger:

- **U04:** có V và B nhưng thiếu C.
- **U05:** có D, C, B nhưng không có V — **đường deep link hợp lệ**.
- **U08:** có S, C, B nhưng không có V — **đường tìm kiếm hợp lệ**.

Ba người này được loại khỏi funnel tuyến tính **dù có booking**. Vì vậy, **5/12** là tỷ lệ “đi trọn đường được vẽ và có log đầy đủ”, **không phải** tỷ lệ người dùng đã hoàn tất booking.

Đừng gọi U05 và U08 là **drop-off sau eligible**: họ **không bỏ cuộc**, chỉ không đi qua bước V do cách vào sản phẩm.

### 5.3. Funnel hiểu các đường đi hợp lệ

Định nghĩa stage **qualified_product_intent** là một trong:

\[
I=\text{view_item}\ \lor\ \text{deep_link_checkout}\ \lor\ \text{search_result_select}.
\]

~~~mermaid
flowchart TD
    E["eligible"] --> V["view_item"]
    E --> D["deep_link_checkout"]
    E --> S["search_result_select"]
    V --> I["qualified_product_intent: union distinct user"]
    D --> I
    S --> I
    I --> C["checkout_started"]
    C --> B["booking_completed"]
~~~

Điều kiện thứ tự:

\[
t_{eligible}<t_{intent}<t_{checkout}<t_{booking}
\le t_0+24h.
\]

Chỉ chọn **một mốc intent đầu tiên hợp lệ** cho mỗi user; U12 đi qua V rồi S nhưng **không được tính hai lần** vào intent.

Funnel đa nhánh:

| Stage | User đã đạt stage theo đường hợp lệ | So với cohort 12 |
| --- | ---: | ---: |
| eligible | **12** | 100,00% |
| qualified_product_intent | **11** | 91,67% |
| checkout_started | **9** | 75,00% |
| booking_completed sau checkout | **7** | **58,33%** |

Tỷ lệ stage-to-stage:

\[
CR_{E\rightarrow I}=\frac{11}{12}\approx\boxed{91{,}67\%},
\]

\[
CR_{I\rightarrow C}=\frac9{11}\approx\boxed{81{,}82\%},
\]

\[
CR_{C\rightarrow B}=\frac79\approx\boxed{77{,}78\%}.
\]

Bảy người đạt đủ chuỗi đa nhánh là **U01, U02, U03, U05, U08, U11, U12**.

### 5.4. Nguồn nghiệp vụ xác nhận tám người converted

Ledger ghi nhận booking hợp lệ của:

**U01, U02, U03, U04, U05, U08, U11, U12**.

Vì vậy:

\[
\boxed{
CR_{\mathrm{business}}=\frac8{12}
=\boxed{66{,}67\%}.
}
\]

Ba kết quả không đồng nghĩa:

| Cách đo | User converted | Rate trên cohort 12 | Ý nghĩa |
| --- | ---: | ---: | --- |
| **Strict logged path** | **5** | **41,67%** | Đủ log V→C→B đường chuẩn |
| **Path-aware logged path** | **7** | **58,33%** | Đủ log theo một nhánh hợp lệ |
| **Backend booking ledger** | **8** | **66,67%** | Có booking completed thật theo source chuẩn |

**Khoảng cách 1 user giữa 7 và 8** là U04, trường hợp có bằng chứng booking nhưng **không có checkout_started client**.

**Khoảng cách 2 user giữa 5 và 7** là U05 và U08, hai **đường đi hợp lệ khác V**.

Cách phân rã này là phần quan trọng nhất của bài:

\[
8-5=\underbrace{2}_{\text{nhánh hợp lệ khác}}
+\underbrace{1}_{\text{checkout client thiếu}}.
\]

**Không nên cộng các nguyên nhân như vậy nếu cùng một user có thể bị ảnh hưởng bởi nhiều vấn đề mà chưa phân rã chồng lấp.** Bộ giả lập này được thiết kế để ba trường hợp tách biệt rõ.

## 6. Định nghĩa drop-off: chuyển đổi thất bại hay thiếu khả năng quan sát?

Funnel có thể mất người vì ít nhất bốn lý do:

1. **Rời hành trình thật:** người dùng không tới bước tiếp theo.
2. **Đi đường khác:** người dùng đến cùng mục tiêu qua event thuộc nhánh khác.
3. **Thiếu tracking:** thao tác đã xảy ra nhưng event cần có không được ghi/nhận.
4. **Sai xử lý phân tích:** event có nhưng bị lọc, join sai hoặc sắp theo received_at.

### 6.1. Phân loại theo bằng chứng, không theo suy đoán

| Dấu hiệu | Trường hợp bài học | Điều có thể kết luận | Cần kiểm tra tiếp |
| --- | --- | --- | --- |
| Có eligible và view_item, chưa checkout/booking | U07 | Chưa thấy checkout/booking trong cửa sổ | Cửa sổ đã mature? Event nguồn đầy đủ? |
| Có view_item, checkout nhưng không booking | U06, U09 | Chưa có booking ledger | Sản phẩm, thanh toán, từ bỏ; không biết nguyên nhân từ log này |
| Có deep_link_checkout → checkout → booking | U05 | Đường khác hợp lệ, không cần view_item | Tracking plan mô tả nhánh này chưa? |
| Có search_result_select → checkout → booking | U08 | Nhánh khác hợp lệ, còn event C đến muộn | Dùng event_ts đúng chưa? |
| Có view_item, booking ledger với checkout_intent, thiếu client checkout | U04 | **Mâu thuẫn client/backend** cần điều tra | SDK, route, consent, client crash, event loss |
| Hai dòng cùng event_id | U03 C, U11 B | Delivery retry hoặc duplicate storage | Quy tắc idempotency |
| Cùng booking_id, event_id khác | U12 B | Phát nhiều event cho cùng booking | Ledger/source truth, event lifecycle |
| Hai view_item khác event_id | U06 | Có thể là hai lượt xem thật | Không xóa tùy tiện |

**Không dùng “drop-off” như một chẩn đoán nguyên nhân.** Nó là **khoảng thiếu giữa các stage được định nghĩa**; muốn xác định người dùng rời thật phải kiểm tra khả năng quan sát và nhánh.

### 6.2. Không tự tạo event bị thiếu

Với U04, không được tự thêm một dòng checkout_started vào raw stream chỉ để “đóng funnel”. Có thể:

- Giữ **raw client log** nguyên trạng.
- Tạo **derived flag**: checkout event missing vs server ledger.
- Báo **coverage rate** của client tracking.
- Tính conversion nghiệp vụ trực tiếp từ ledger.
- Nêu những trường hợp thiếu và nguồn bằng chứng.

Nếu cần tạo **synthetic state** để vẽ một funnel nghiệp vụ dựa trên backend, đặt tên khác với checkout_started client và công bố rõ provenance, **không giả vờ đó là log client đã tồn tại**.

## 7. Ba loại trùng phải được xử lý theo ba khóa phù hợp

### 7.1. Trùng do gửi lại cùng event_id

Ứng dụng gửi một event; mạng mất phản hồi, client/queue retry lại cùng message. Nếu ID ổn định:

~~~text
event_id=E123, event_name=checkout_started, user=U03
event_id=E123, event_name=checkout_started, user=U03
~~~

Hai dòng là **một sự kiện logic**, nên dedup ở cấp event_id.

Nếu nội dung khác nhau đáng kể nhưng cùng event_id, không nên âm thầm chọn dòng đầu; phải **flag collision/conflict**, xác minh nguồn ID.

### 7.2. Hai event khác nhau nhưng cùng booking_id

Ví dụ:

~~~text
event_id=E200, booking_id=B12, booking_completed
event_id=E201, booking_id=B12, booking_completed
~~~

Chúng là **hai event IDs**, nhưng booking nghiệp vụ **chỉ là một booking**. Với KPI số booking hoàn tất, phải dựa **booking_id và trạng thái chuẩn**, ưu tiên ledger.

Không loại tất cả event B trùng booking_id nếu mục đích khác là kiểm tra **các chuyển trạng thái hợp lệ**; trước hết cần biết event_name có nghĩa “thời điểm đạt trạng thái completed” hay “đã phát snapshot completed”.

### 7.3. Cùng user_id + event_name nhưng hai thao tác thật

U06 xem sản phẩm hai lần:

~~~text
event_id=E301, user=U06, event_name=view_item
event_id=E302, user=U06, event_name=view_item
~~~

Đây **không mặc nhiên là duplicate**. Nếu analyst dedup theo **(user_id, event_name, date)**, họ có thể xóa thao tác thật và làm sai số lần xem.

**Funnel user-level** vẫn đếm U06 **một lần ở stage V** thông qua DISTINCT user_id hoặc bộ máy trạng thái. Sự khác biệt giữa **dedup log** và **dedup user-stage trong phép tổng hợp** rất quan trọng.

### 7.4. Bảng tóm tắt

| Mục tiêu | Khóa/logic | Điều không nên làm |
| --- | --- | --- |
| Ngăn retry nhân đôi event | **event_id** ổn định | Xóa mọi event cùng user/event_name |
| Đếm booking hoàn tất | **booking_id** + source of truth | COUNT(*) trên raw booking_completed |
| Đếm người đạt stage | **distinct user_id** sau khi kiểm tra order/window | COUNT(*) event rows |
| Đếm sessions | **session_id** và phiên bản session logic | Gọi sessions là users |
| Đếm người qua nhánh hợp lệ | **union distinct user_id** giữa các nhánh | Cộng tổng user từng nhánh |
| Phân tích số lượt xem thật | Event logic sau dedup event_id | Xóa V lặp chỉ vì cùng user |

## 8. Python: dựng toàn bộ dữ liệu raw và ledger độc lập

Khối code sau **tự chứa**, dùng pandas và NumPy. Nó tạo **44 event logic**, thêm ba dòng delivery/emission bất thường thành **47 dòng raw**, đồng thời tạo ledger nghiệp vụ giả lập.

~~~python
import pandas as pd
import numpy as np

flows = {
    "U01": ["eligible", "view_item",
            "checkout_started", "booking_completed"],
    "U02": ["eligible", "view_item",
            "checkout_started", "payment_submitted",
            "booking_completed"],
    "U03": ["eligible", "view_item",
            "checkout_started", "booking_completed"],
    "U04": ["eligible", "view_item",
            "booking_completed"],  # client checkout thiếu
    "U05": ["eligible", "deep_link_checkout",
            "checkout_started", "booking_completed"],
    "U06": ["eligible", "view_item", "view_item",
            "checkout_started"],  # hai lượt xem thật
    "U07": ["eligible", "view_item"],
    "U08": ["eligible", "search_result_select",
            "checkout_started", "booking_completed"],
    "U09": ["eligible", "view_item", "checkout_started"],
    "U10": ["eligible"],
    "U11": ["eligible", "view_item", "checkout_started",
            "payment_submitted", "booking_completed"],
    "U12": ["eligible", "view_item", "search_result_select",
            "checkout_started", "booking_completed"],
}

completed_users = [
    "U01", "U02", "U03", "U04",
    "U05", "U08", "U11", "U12",
]

origin = pd.Timestamp("2026-11-03 09:00:00", tz="UTC")
rows = []
next_event_id = 1

for user_index, (user_id, steps) in enumerate(flows.items()):
    for step_index, event_name in enumerate(steps):
        event_ts = origin + pd.Timedelta(
            minutes=10*user_index + step_index
        )
        received_at = event_ts + pd.Timedelta(seconds=5)

        # U08 gửi checkout event trễ: received_at sau booking,
        # còn event_ts vẫn đúng thứ tự hành vi.
        if user_id == "U08" and event_name == "checkout_started":
            received_at = event_ts + pd.Timedelta(minutes=12)

        is_checkout_context = event_name in [
            "checkout_started", "booking_completed"
        ]

        row = {
            "event_id": f"EV{next_event_id:03d}",
            "user_id": user_id,
            "session_id": f"S{user_id[1:]}",
            "event_name": event_name,
            "event_ts": event_ts,
            "received_at": received_at,
            "source": (
                "server" if event_name in [
                    "eligible", "booking_completed"
                ] else "client"
            ),
            "checkout_intent_id": (
                f"CI{user_id[1:]}" if is_checkout_context
                else None
            ),
            "booking_id": (
                f"B{user_id[1:]}" if event_name == "booking_completed"
                else None
            ),
            "schema_version": 1,
        }
        rows.append(row)
        next_event_id += 1

logical_events = pd.DataFrame(rows)

assert len(logical_events) == 44
assert logical_events["event_id"].is_unique

# Retry 1: U03 checkout, cùng event_id.
retry_checkout = logical_events.loc[
    logical_events["user_id"].eq("U03")
    & logical_events["event_name"].eq("checkout_started")
].iloc[0].copy()
retry_checkout["received_at"] += pd.Timedelta(minutes=20)

# Retry 2: U11 booking, cùng event_id.
retry_booking = logical_events.loc[
    logical_events["user_id"].eq("U11")
    & logical_events["event_name"].eq("booking_completed")
].iloc[0].copy()
retry_booking["received_at"] += pd.Timedelta(minutes=20)

# Emission dư: U12 booking có event_id MỚI nhưng cùng booking_id.
extra_booking_event = logical_events.loc[
    logical_events["user_id"].eq("U12")
    & logical_events["event_name"].eq("booking_completed")
].iloc[0].copy()

extra_booking_event["event_id"] = f"EV{next_event_id:03d}"
extra_booking_event["event_ts"] += pd.Timedelta(seconds=10)
extra_booking_event["received_at"] = (
    extra_booking_event["event_ts"] + pd.Timedelta(seconds=5)
)

raw_events = pd.concat([
    logical_events,
    pd.DataFrame([
        retry_checkout, retry_booking, extra_booking_event
    ])
], ignore_index=True)

# Ledger giả lập: tạo từ kịch bản flows, không đếm raw B rows.
ledger_rows = []
for user_index, (user_id, steps) in enumerate(flows.items()):
    if user_id not in completed_users:
        continue

    b_index = steps.index("booking_completed")
    completed_at = origin + pd.Timedelta(
        minutes=10*user_index + b_index
    )

    ledger_rows.append({
        "user_id": user_id,
        "booking_id": f"B{user_id[1:]}",
        "checkout_intent_id": f"CI{user_id[1:]}",
        "completed_at": completed_at,
        "status": "completed",
    })

ledger = pd.DataFrame(ledger_rows)

assert len(raw_events) == 47
assert raw_events["event_id"].nunique() == 45
assert len(ledger) == 8
assert ledger["booking_id"].is_unique
assert raw_events.loc[
    raw_events["event_name"].eq("booking_completed")
].shape[0] == 10

print("Raw event rows:", len(raw_events))
print("Unique raw event_id:", raw_events["event_id"].nunique())
print("Completed ledger bookings:", len(ledger))
~~~

**Ý nghĩa hai nguồn:** Trong bài, cả event stream và ledger được tạo từ **cùng kịch bản giả lập** để có kết quả nhất quán. Trong hệ thống sản xuất, booking ledger phải là **nguồn nghiệp vụ được đối soát độc lập** với client analytics, không đơn thuần là bảng tạo lại từ raw event.

### 8.1. Xác nhận đa nhánh và lặp thao tác thật

~~~python
# Chạy tiếp sau khối ở mục 8.
assert (
    logical_events.loc[
        logical_events["event_name"].eq("view_item")
    ].shape[0] == 10
)

assert (
    logical_events.loc[
        logical_events["event_name"].eq("view_item"),
        "user_id"
    ].nunique() == 9
)

assert (
    logical_events.loc[
        logical_events["user_id"].eq("U06")
        & logical_events["event_name"].eq("view_item"),
        "event_id"
    ].nunique() == 2
)

# U12 có cả view_item và search_result_select.
u12_steps = set(
    logical_events.loc[
        logical_events["user_id"].eq("U12"),
        "event_name"
    ]
)
assert {"view_item", "search_result_select"}.issubset(u12_steps)

# U04 có checkout_intent trong ledger nhưng không có C client.
assert (
    logical_events.loc[
        logical_events["user_id"].eq("U04")
        & logical_events["event_name"].eq("checkout_started")
    ].empty
)
assert (
    ledger.loc[ledger["user_id"].eq("U04"),
               "checkout_intent_id"].iloc[0] == "CI04"
)
~~~

## 9. Python: khử trùng đúng hai tầng và đo chất lượng raw

### 9.1. Bước 1 — Xóa bản retry cùng event_id

~~~python
import pandas as pd

by_event_id = (
    raw_events
    .sort_values(["received_at", "event_id"])
    .drop_duplicates("event_id", keep="first")
    .reset_index(drop=True)
)

assert len(raw_events) == 47
assert len(by_event_id) == 45
assert by_event_id["event_id"].is_unique

repeat_event_id_rows = (
    len(raw_events) - raw_events["event_id"].nunique()
)
assert repeat_event_id_rows == 2

print("Duplicate event_id rows:", repeat_event_id_rows)
~~~

Giữ dòng nhận đầu tiên cho mỗi event_id chỉ là **chính sách minh họa** khi các retry có cùng payload logic. Trong pipeline thật, nếu hai dòng trùng event_id nhưng **khác user_id, booking_id, event_ts hoặc event_name**, cần **quarantine và điều tra**, không tự lấy một dòng theo received_at rồi bỏ phần còn lại.

### 9.2. Bước 2 — Một booking completed cho mỗi booking_id

~~~python
booking_mask = by_event_id["event_name"].eq("booking_completed")

non_booking_events = by_event_id.loc[~booking_mask].copy()

booking_events = (
    by_event_id.loc[booking_mask]
    .sort_values(["event_ts", "received_at", "event_id"])
    .drop_duplicates("booking_id", keep="first")
)

curated_events = (
    pd.concat([non_booking_events, booking_events], ignore_index=True)
    .sort_values(["event_ts", "event_id"])
    .reset_index(drop=True)
)

assert len(by_event_id) == 45
assert len(booking_events) == 8
assert booking_events["booking_id"].is_unique
assert len(curated_events) == 44

# Hai view_item thật của U06 vẫn có mặt.
assert curated_events.loc[
    curated_events["user_id"].eq("U06")
    & curated_events["event_name"].eq("view_item")
].shape[0] == 2

print(curated_events["event_name"].value_counts().sort_index())
~~~

**Lưu ý:** Đây là một bản dữ liệu **curated để phân tích trạng thái completed**. Nếu pipeline thật có nhiều kiểu thay đổi trạng thái booking hoặc sửa giao dịch, phải dựa vào booking ledger và định nghĩa nghiệp vụ để lấy **trạng thái đúng tại thời điểm báo cáo**, không dùng một quy tắc drop_duplicates cho mọi loại event.

### 9.3. Đối soát với ledger: event và booking đều là các tầng riêng

~~~python
business_bookings = ledger.loc[
    ledger["status"].eq("completed")
].copy()

ledger_ids = set(business_bookings["booking_id"])
event_ids_as_bookings = set(booking_events["booking_id"])

assert len(ledger_ids) == 8
assert event_ids_as_bookings == ledger_ids

print("Business bookings:", len(ledger_ids))
print("Client/server event booking IDs:", len(event_ids_as_bookings))
~~~

Đối soát bằng **booking_id** giúp xác minh số lượng booking, nhưng **không** tự xác minh checkout_started client đầy đủ. Đây là **một phép kiểm tra độc lập** ở mục 11.

## 10. Python: tính funnel theo đúng thứ tự và cửa sổ

Không đủ để hỏi “user có từng phát V, C, B hay không?”. Nếu booking xảy ra **trước** eligible hoặc C xảy ra **sau** B, chúng không tạo thành một đường chuyển đổi hợp lệ.

Hàm sau:

- Lấy **eligible đầu tiên** theo user.
- Chỉ xét event trong **24 giờ từ t0**.
- Với mỗi stage, chọn thời điểm đầu tiên **sau stage trước**.
- Nếu user không đạt stage thì dừng; không cho user “nhảy qua” stage mà vẫn được đếm vào funnel nghiêm ngặt.
- Mỗi user chỉ đóng góp **0 hoặc 1** cho một stage.

~~~python
import pandas as pd

def ordered_funnel(events_df, stages, window_hours=24):
    eligible = (
        events_df.loc[
            events_df["event_name"].eq("eligible"),
            ["user_id", "event_ts"]
        ]
        .groupby("user_id", as_index=False)["event_ts"]
        .min()
        .rename(columns={"event_ts": "t0"})
    )

    stage_users = [set() for _ in stages]
    end_offset = pd.Timedelta(hours=window_hours)

    for user_id, t0 in eligible[["user_id", "t0"]].itertuples(
        index=False, name=None
    ):
        timeline = events_df.loc[
            events_df["user_id"].eq(user_id)
            & (events_df["event_ts"] >= t0)
            & (events_df["event_ts"] <= t0 + end_offset)
        ]

        previous_ts = t0 - pd.Timedelta(nanoseconds=1)

        for i, allowed_names in enumerate(stages):
            candidate = timeline.loc[
                timeline["event_name"].isin(allowed_names)
                & (timeline["event_ts"] > previous_ts)
            ]

            if candidate.empty:
                break

            previous_ts = candidate["event_ts"].min()
            stage_users[i].add(user_id)

    counts = [len(x) for x in stage_users]
    return counts, stage_users


strict_steps = [
    {"eligible"},
    {"view_item"},
    {"checkout_started"},
    {"booking_completed"},
]

path_steps = [
    {"eligible"},
    {"view_item", "deep_link_checkout",
     "search_result_select"},
    {"checkout_started"},
    {"booking_completed"},
]

strict_counts, strict_users = ordered_funnel(
    curated_events, strict_steps
)
path_counts, path_users = ordered_funnel(
    curated_events, path_steps
)

assert strict_counts == [12, 9, 7, 5]
assert path_counts == [12, 11, 9, 7]

assert strict_users[-1] == {
    "U01", "U02", "U03", "U11", "U12"
}
assert path_users[-1] == {
    "U01", "U02", "U03", "U05",
    "U08", "U11", "U12"
}

print("Strict:", strict_counts)
print("Path-aware:", path_counts)
print("Strict user conversion:", strict_counts[-1]/strict_counts[0])
print("Path-aware user conversion:", path_counts[-1]/path_counts[0])
~~~

### 10.1. Kiểm tra không được tăng người ở stage sau

~~~python
def stage_to_stage_rates(counts):
    result = []
    for i in range(1, len(counts)):
        rate = (
            counts[i]/counts[i-1]
            if counts[i-1] else float("nan")
        )
        result.append(rate)
    return result

assert all(
    strict_counts[i] <= strict_counts[i-1]
    for i in range(1, len(strict_counts))
)
assert all(
    path_counts[i] <= path_counts[i-1]
    for i in range(1, len(path_counts))
)

print("Strict step rates:", stage_to_stage_rates(strict_counts))
print("Path step rates:", stage_to_stage_rates(path_counts))
~~~

**Vì sao stage count không tăng?** Vì bộ máy **yêu cầu đạt stage trước mới được xét stage sau**, và mỗi stage là **tập con của cohort đã qua stage trước**. Nếu số ở stage 3 lớn hơn stage 2 trong biểu đồ được gọi là sequential funnel, có khả năng tác giả đang dùng **independent event counts** hoặc không có cùng denominator.

Một số loại báo cáo **non-sequential/any-step funnel** có thể cho số stage sau lớn hơn stage trước. Điều đó không tự sai, nhưng **phải ghi rõ đó không phải sequential funnel**.

### 10.2. Phân biệt crossing nhiều nhánh và đếm người duy nhất

~~~python
intent_names = [
    "view_item", "deep_link_checkout",
    "search_result_select",
]

intent_events = curated_events.loc[
    curated_events["event_name"].isin(intent_names)
]

individual_unique = (
    intent_events.groupby("event_name")["user_id"]
    .nunique()
)

summed_across_branches = int(individual_unique.sum())
union_unique = intent_events["user_id"].nunique()

assert summed_across_branches == 12
assert union_unique == 11

print("Sum of branch user counts:", summed_across_branches)
print("Union distinct users:", union_unique)
~~~

U12 có cả V và S. Khi vẽ biểu đồ đường đi có thể hiển thị **hai lần tương tác nhánh** của U12, nhưng khi đo “người đã thể hiện product intent” phải dùng **union distinct user_id**.

## 11. Python: phát hiện tracking thiếu bằng đối soát checkout intent

Bước checkout client được yêu cầu trước mọi completed booking trong thiết kế mô phỏng. Ledger backend có **checkout_intent_id** tương ứng cho mỗi booking.

### 11.1. Anti-join ledger với event checkout

~~~python
# Một checkout intent trên một user trong bộ dữ liệu bài học.
logged_checkouts = (
    curated_events.loc[
        curated_events["event_name"].eq("checkout_started"),
        ["user_id", "checkout_intent_id", "event_ts"]
    ]
    .rename(columns={"event_ts": "checkout_event_ts"})
)

audit = business_bookings.merge(
    logged_checkouts,
    on=["user_id", "checkout_intent_id"],
    how="left",
    validate="one_to_one",
    indicator=True,
)

audit["missing_client_checkout"] = audit["_merge"].eq("left_only")

print(audit[[
    "user_id", "booking_id", "checkout_intent_id",
    "checkout_event_ts", "missing_client_checkout"
]].to_string(index=False))

missing_users = set(
    audit.loc[audit["missing_client_checkout"], "user_id"]
)

assert missing_users == {"U04"}
assert int(audit["missing_client_checkout"].sum()) == 1

missing_rate_among_bookings = (
    audit["missing_client_checkout"].mean()
)
assert missing_rate_among_bookings == 1/8

print("Missing checkout client among completed bookings:",
      missing_rate_among_bookings)
~~~

Trong bộ giả lập:

\[
\boxed{
\text{Client checkout missing among booked}
=\frac18=12{,}5\%.
}
\]

Đây là tỷ lệ **trong 8 booking completed**, không phải tỷ lệ thiếu trên toàn bộ những người bắt đầu checkout. Để đo **coverage chung của checkout_started**, cần một **nguồn chuẩn cho tất cả checkout intents**, bao gồm cả ý định chưa hoàn tất booking, rồi đối soát event tương ứng.

### 11.2. Thứ tự thời gian cũng cần kiểm tra

Một match theo ID nhưng client event phát sinh **sau booking** là bất thường:

~~~python
matched = audit.loc[
    ~audit["missing_client_checkout"]
].copy()

assert (
    matched["checkout_event_ts"] < matched["completed_at"]
).all()

print("Matched and ordered checkouts:", len(matched))
~~~

Trong sản xuất, một booking có thể có **nhiều checkout attempts**, retry thanh toán hoặc sửa đơn. Khi ấy cần bảng intent/attempt có khóa thật, quan hệ booking→intent và khoảng thời gian có hiệu lực. Không ghép booking với **bất kỳ checkout_started nào của cùng user** nếu user có thể tạo nhiều intent.

### 11.3. View_item thiếu trong booking không phải đều là lỗi

~~~python
booked_users = set(business_bookings["user_id"])

users_with_view = set(
    curated_events.loc[
        curated_events["event_name"].eq("view_item"),
        "user_id"
    ]
)

booked_without_view = booked_users - users_with_view

assert booked_without_view == {"U05", "U08"}

print("Booked without view_item:", booked_without_view)
~~~

U05 và U08 đi qua **nhánh khác được định nghĩa hợp lệ**. Nếu analyst gắn nhãn hai người này “tracking thiếu view_item” và yêu cầu SDK phát view_item giả, funnel sẽ dễ nhìn hơn nhưng **ngữ nghĩa sự kiện bị phá hỏng**.

**Chỉ yêu cầu view_item khi thật sự hiển thị màn chi tiết.** Bước business-level chung của các nhánh nên có **tên trừu tượng khác** như qualified_product_intent, tính từ các sự kiện được phép.

## 12. Event time và ingestion time: vì sao funnel có thể đảo thứ tự?

Với U08, thứ tự hành vi được giả lập:

| Event | event_ts (UTC) | received_at (UTC) |
| --- | --- | --- |
| search_result_select | **10:11** | 10:11:05 |
| checkout_started | **10:12** | **10:24:00** |
| booking_completed | **10:13** | 10:13:05 |

Nếu sắp theo **received_at**, pipeline thấy booking completed **trước** checkout_started và có thể loại U08 khỏi funnel, dù hành vi thật đúng thứ tự.

### 12.1. Kiểm tra bằng Python

~~~python
u08 = (
    raw_events.loc[
        raw_events["user_id"].eq("U08")
        & raw_events["event_name"].isin([
            "search_result_select",
            "checkout_started",
            "booking_completed",
        ])
    ]
    .sort_values("event_ts")
)

print(u08[[
    "event_name", "event_ts", "received_at"
]].to_string(index=False))

checkout_ts = u08.loc[
    u08["event_name"].eq("checkout_started"), "event_ts"
].min()
booking_ts = u08.loc[
    u08["event_name"].eq("booking_completed"), "event_ts"
].min()

checkout_received = u08.loc[
    u08["event_name"].eq("checkout_started"), "received_at"
].min()
booking_received = u08.loc[
    u08["event_name"].eq("booking_completed"), "received_at"
].min()

assert checkout_ts < booking_ts
assert checkout_received > booking_received
~~~

### 12.2. Không luôn tin tuyệt đối client event_ts

event_ts do client ghi cũng có thể sai khi:

- Đồng hồ thiết bị lệch.
- Client giữ event offline nhiều giờ.
- Timezone bị gửi dưới dạng giờ địa phương nhưng không có offset.
- Event bị phát lại với timestamp mới.
- Nhiều thiết bị của một user có đồng hồ khác nhau.

Bài học đúng là: **phân biệt thời gian hành vi và thời gian nhận**, chọn nguồn thời gian đáng tin, đồng bộ clock hoặc áp quy tắc hiệu chỉnh được ghi rõ, **không dùng received_at một cách mù quáng**.

### 12.3. Data maturity và watermark

Nếu cửa sổ outcome là 24 giờ nhưng client có thể gửi event trễ 12 giờ, phân tích cohort mới nhất cần xét **cả follow-up và độ trễ**.

Ví dụ, user vào cohort lúc 20:00 ngày 03/11:

- Cửa sổ outcome kết thúc 20:00 ngày 04/11.
- Nếu cho phép late arrival thêm 12 giờ, snapshot trước 08:00 ngày 05/11 có thể còn thiếu event client.

Backend ledger cũng có thể có độ trễ xử lý trạng thái. Phải có **maturity rule dựa trên nguồn cụ thể**, không tùy tiện coi chưa thấy event là không xảy ra.

### 12.4. Trật tự theo user hay theo session?

Trong bộ dữ liệu, mỗi user có một session. Thực tế, user có thể:

- Xem món trên điện thoại, checkout trên web.
- Bắt đầu nhiều checkout trong nhiều phiên.
- Đổi account giữa quy trình.
- Mở nhiều tab cùng lúc.

Nếu estimand là **user conversion trong 24 giờ**, có thể cho phép cross-session theo user_id đã xác thực và cùng mục đích nghiệp vụ. Nhưng để diễn giải **một hành trình checkout cụ thể**, nên ưu tiên **checkout_intent_id hoặc journey_id** thay vì ghép mọi event theo user trong 24 giờ.

Không nối event của hai người trên cùng device chỉ để tạo funnel đầy đủ.

## 13. SQL: đếm event, user và booking đúng cấp độ

Dưới đây là cú pháp **kiểu PostgreSQL**, với hai bảng nguồn giả định:

- **analytics.raw_events**: event_id, user_id, session_id, event_name, event_ts, received_at, source, checkout_intent_id, booking_id.
- **core.bookings**: booking_id, user_id, checkout_intent_id, completed_at, status.

Các tên bảng là **minh họa**, không hàm ý đã đọc hệ thống thật. Trong hệ thống thật, thêm điều kiện quyền xử lý, bot/test traffic, schema version và quy tắc thời gian.

### 13.1. Phân biệt duplicate event và duplicate booking

~~~sql
-- Có bao nhiêu event_id được gửi nhiều lần?
SELECT
    event_id,
    COUNT(*) AS n_rows
FROM analytics.raw_events
GROUP BY event_id
HAVING COUNT(*) > 1;

-- Có bao nhiêu booking_id phát nhiều sự kiện completed?
SELECT
    booking_id,
    COUNT(*) AS raw_completed_events,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM analytics.raw_events
WHERE event_name = 'booking_completed'
  AND booking_id IS NOT NULL
GROUP BY booking_id
HAVING COUNT(*) > 1;
~~~

Trên dữ liệu mẫu:

- Event_id bị lặp: **hai ID**, mỗi ID có **hai dòng**.
- Booking_id B11 bị lặp do **cùng event_id retry**.
- Booking_id B12 bị lặp do **hai event_id khác nhau**.
- Dòng booking_completed raw = **10**, booking_id unique = **8**.

Đừng xóa B12 chỉ vì nó “cùng user đã booking”: cần đối soát **cùng booking_id**. Người dùng có thể hoàn tất nhiều booking thật, khi đó số booking **phải** được tính nhiều.

### 13.2. Tạo nguồn event curated theo hai tầng

~~~sql
WITH ranked_event AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY event_id
            ORDER BY received_at, event_ts
        ) AS rn_event
    FROM analytics.raw_events AS e
),
dedup_event AS (
    SELECT *
    FROM ranked_event
    WHERE rn_event = 1
),
ranked_business AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                CASE
                    WHEN e.event_name = 'booking_completed'
                    THEN 'booking:' || e.booking_id
                    ELSE 'event:' || e.event_id
                END
            ORDER BY e.event_ts, e.received_at, e.event_id
        ) AS rn_business
    FROM dedup_event AS e
)
SELECT
    event_id,
    user_id,
    session_id,
    event_name,
    event_ts,
    received_at,
    source,
    checkout_intent_id,
    booking_id
FROM ranked_business
WHERE rn_business = 1;
~~~

**Điều kiện áp dụng:** event_id ổn định và payload retry nhất quán; booking_completed thực sự chỉ cần một completed event cho mỗi booking_id trong mục đích phân tích này. SQL này chưa tự giải quyết xung đột payload, account ownership, cancel/refund, identity collision hay event ngoài thời gian hợp lệ.

Nên materialize một **curated view/version** có QA và provenance, thay vì viết logic dedup khác nhau ở mọi dashboard.

## 14. SQL: funnel nhiều nhánh với thứ tự và cửa sổ 24 giờ

Giả sử **analytics.curated_events** đã được xây đúng từ quy tắc mục 13.2.

Truy vấn sau tính sequential path-aware funnel, với **eligible đầu tiên** theo user, mỗi stage cần timestamp sau stage trước. **LEFT JOIN LATERAL** chọn mốc đầu tiên hợp lệ.

~~~sql
WITH eligible AS (
    SELECT
        user_id,
        MIN(event_ts) AS t0
    FROM analytics.curated_events
    WHERE event_name = 'eligible'
      AND event_ts >= TIMESTAMPTZ '2026-11-03 00:00:00+00'
      AND event_ts <  TIMESTAMPTZ '2026-11-04 00:00:00+00'
    GROUP BY user_id
),
intent AS (
    SELECT
        e.user_id,
        e.t0,
        i.intent_ts
    FROM eligible AS e
    LEFT JOIN LATERAL (
        SELECT MIN(c.event_ts) AS intent_ts
        FROM analytics.curated_events AS c
        WHERE c.user_id = e.user_id
          AND c.event_name IN (
              'view_item',
              'deep_link_checkout',
              'search_result_select'
          )
          AND c.event_ts > e.t0
          AND c.event_ts <= e.t0 + INTERVAL '24 hours'
    ) AS i ON TRUE
),
checkout AS (
    SELECT
        i.user_id,
        i.t0,
        i.intent_ts,
        c.checkout_ts
    FROM intent AS i
    LEFT JOIN LATERAL (
        SELECT MIN(e.event_ts) AS checkout_ts
        FROM analytics.curated_events AS e
        WHERE e.user_id = i.user_id
          AND e.event_name = 'checkout_started'
          AND e.event_ts > i.intent_ts
          AND e.event_ts <= i.t0 + INTERVAL '24 hours'
    ) AS c ON TRUE
),
booked AS (
    SELECT
        c.user_id,
        c.t0,
        c.intent_ts,
        c.checkout_ts,
        b.booking_ts
    FROM checkout AS c
    LEFT JOIN LATERAL (
        SELECT MIN(e.event_ts) AS booking_ts
        FROM analytics.curated_events AS e
        WHERE e.user_id = c.user_id
          AND e.event_name = 'booking_completed'
          AND e.event_ts > c.checkout_ts
          AND e.event_ts <= c.t0 + INTERVAL '24 hours'
    ) AS b ON TRUE
)
SELECT
    COUNT(*) AS n_eligible,
    COUNT(*) FILTER (WHERE intent_ts IS NOT NULL) AS n_intent,
    COUNT(*) FILTER (WHERE checkout_ts IS NOT NULL) AS n_checkout,
    COUNT(*) FILTER (WHERE booking_ts IS NOT NULL) AS n_booking
FROM booked;
~~~

Kỳ vọng trên bộ giả lập: **12, 11, 9, 7**.

**Vì sao dùng MIN theo thứ tự?** Một user có thể xem món nhiều lần hoặc đi hai nhánh; mỗi stage được tính theo **mốc hợp lệ đầu tiên sau stage trước**. Việc ghép thẳng tất cả event với tất cả event khác của cùng user có thể tạo **tích Descartes** và đếm sai.

### 14.1. Giới hạn của phép nối theo user

SQL trên đủ cho **bài tập một journey/user**. Nếu người thật có hai checkout_intent trong cửa sổ:

- Một event B có thể bị ghép nhầm với C của booking khác.
- Một user có nhiều phiên có thể tạo chuỗi stage “đúng thứ tự” nhưng **không cùng journey nghiệp vụ**.

Đối với funnel booking phức tạp, cần mở rộng quy tắc:

- Gắn **checkout_intent_id** hoặc journey_id thống nhất qua các bước.
- Giữ session boundary và điều kiện cross-session hợp lệ.
- Xem các nhánh có yêu cầu **cùng item_id/account_id** hay không.
- Nếu user-level conversion chỉ cần **bất kỳ booking**, tính outcome trực tiếp từ ledger theo cohort để tránh ép một chuỗi UI không tồn tại.

### 14.2. Booking thật: tính trực tiếp từ nguồn chuẩn

~~~sql
WITH cohort AS (
    SELECT
        user_id,
        MIN(event_ts) AS t0
    FROM analytics.curated_events
    WHERE event_name = 'eligible'
      AND event_ts >= TIMESTAMPTZ '2026-11-03 00:00:00+00'
      AND event_ts <  TIMESTAMPTZ '2026-11-04 00:00:00+00'
    GROUP BY user_id
)
SELECT
    COUNT(*) AS n_eligible_users,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM core.bookings AS b
            WHERE b.user_id = c.user_id
              AND b.status = 'completed'
              AND b.completed_at >= c.t0
              AND b.completed_at <= c.t0 + INTERVAL '24 hours'
        )
    ) AS n_converted_users
FROM cohort AS c;
~~~

Kỳ vọng: **12 eligible, 8 converted**. Đây là KPI **user-level E→booking** và không yêu cầu client có đủ view_item/checkout_started.

### 14.3. Anti-join booking với client checkout intent

~~~sql
SELECT
    b.user_id,
    b.booking_id,
    b.checkout_intent_id,
    b.completed_at
FROM core.bookings AS b
WHERE b.status = 'completed'
  AND NOT EXISTS (
      SELECT 1
      FROM analytics.curated_events AS e
      WHERE e.event_name = 'checkout_started'
        AND e.user_id = b.user_id
        AND e.checkout_intent_id = b.checkout_intent_id
        AND e.event_ts <= b.completed_at
  )
ORDER BY b.user_id, b.booking_id;
~~~

Trên dữ liệu giả lập, kết quả chứa **U04/B04/CI04**.

**Lưu ý production:** thêm phạm vi cohort/cửa sổ và policy event, xử lý event_ts trước checkout nhưng nằm ngoài kỳ; tham chiếu checkout intent và ledger phải đáng tin; kết quả không tự chứng minh root cause cụ thể của lỗi ghi sự kiện.

## 15. Base R: tái tạo ví dụ và ba tỷ lệ conversion

Khối sau **độc lập**, không cần Python. Nó dùng cùng danh sách 12 flow, tạo 44 event logic và ba dòng bất thường.

~~~r
origin <- as.POSIXct(
  "2026-11-03 09:00:00",
  tz = "UTC"
)

flows <- list(
  U01=c("eligible","view_item",
        "checkout_started","booking_completed"),
  U02=c("eligible","view_item",
        "checkout_started","payment_submitted",
        "booking_completed"),
  U03=c("eligible","view_item",
        "checkout_started","booking_completed"),
  U04=c("eligible","view_item","booking_completed"),
  U05=c("eligible","deep_link_checkout",
        "checkout_started","booking_completed"),
  U06=c("eligible","view_item","view_item",
        "checkout_started"),
  U07=c("eligible","view_item"),
  U08=c("eligible","search_result_select",
        "checkout_started","booking_completed"),
  U09=c("eligible","view_item","checkout_started"),
  U10=c("eligible"),
  U11=c("eligible","view_item","checkout_started",
        "payment_submitted","booking_completed"),
  U12=c("eligible","view_item","search_result_select",
        "checkout_started","booking_completed")
)

rows <- list()
event_counter <- 1L

for (i in seq_along(flows)) {
  user_id <- names(flows)[i]
  steps <- flows[[i]]

  for (j in seq_along(steps)) {
    event_name <- steps[j]
    event_ts <- origin + 60*(10*(i-1L) + (j-1L))
    received_at <- event_ts + 5

    if (user_id == "U08" &&
        event_name == "checkout_started") {
      received_at <- event_ts + 12*60
    }

    context <- event_name %in% c(
      "checkout_started", "booking_completed"
    )

    rows[[length(rows)+1L]] <- data.frame(
      event_id=sprintf("EV%03d", event_counter),
      user_id=user_id,
      session_id=paste0("S", substring(user_id, 2)),
      event_name=event_name,
      event_ts=event_ts,
      received_at=received_at,
      source=ifelse(
        event_name %in% c("eligible", "booking_completed"),
        "server", "client"
      ),
      checkout_intent_id=if (context) {
        paste0("CI", substring(user_id,2))
      } else NA_character_,
      booking_id=if (event_name=="booking_completed") {
        paste0("B", substring(user_id,2))
      } else NA_character_,
      stringsAsFactors=FALSE
    )
    event_counter <- event_counter+1L
  }
}

logical_events <- do.call(rbind, rows)
row.names(logical_events) <- NULL

stopifnot(
  nrow(logical_events) == 44,
  anyDuplicated(logical_events$event_id) == 0
)

u03_retry <- subset(
  logical_events,
  user_id=="U03" & event_name=="checkout_started"
)
u03_retry$received_at <- u03_retry$received_at+20*60

u11_retry <- subset(
  logical_events,
  user_id=="U11" & event_name=="booking_completed"
)
u11_retry$received_at <- u11_retry$received_at+20*60

u12_extra <- subset(
  logical_events,
  user_id=="U12" & event_name=="booking_completed"
)
u12_extra$event_id <- sprintf("EV%03d", event_counter)
u12_extra$event_ts <- u12_extra$event_ts+10
u12_extra$received_at <- u12_extra$event_ts+5

raw_events <- rbind(
  logical_events, u03_retry, u11_retry, u12_extra
)
row.names(raw_events) <- NULL

stopifnot(
  nrow(raw_events) == 47,
  length(unique(raw_events$event_id)) == 45,
  sum(raw_events$event_name=="booking_completed")==10
)

# Giữ bản đầu tiên theo received_at cho mỗi event_id.
by_event_id <- raw_events[order(raw_events$received_at), ]
by_event_id <- by_event_id[
  !duplicated(by_event_id$event_id), ]
stopifnot(nrow(by_event_id)==45)

# Giữ một completed event cho mỗi booking_id.
non_booking <- subset(
  by_event_id, event_name!="booking_completed"
)
booking_rows <- subset(
  by_event_id, event_name=="booking_completed"
)
booking_rows <- booking_rows[order(booking_rows$event_ts), ]
booking_rows <- booking_rows[
  !duplicated(booking_rows$booking_id), ]

curated <- rbind(non_booking, booking_rows)
stopifnot(
  nrow(curated)==44,
  nrow(booking_rows)==8
)

cat("Raw rows:", nrow(raw_events), "\n")
cat("Unique event IDs:", nrow(by_event_id), "\n")
cat("Curated rows:", nrow(curated), "\n")
cat("Business booking IDs:", nrow(booking_rows), "\n")
~~~

### 15.1. R: máy trạng thái funnel thứ tự

~~~r
ordered_counts <- function(events, stages) {
  cohort <- unique(
    events$user_id[events$event_name=="eligible"]
  )
  stage_users <- lapply(stages, function(x) character(0))

  for (u in cohort) {
    ev <- events[events$user_id==u, ]
    t0 <- min(ev$event_ts[ev$event_name=="eligible"])
    ev <- ev[
      ev$event_ts >= t0 &
      ev$event_ts <= t0+24*3600, ]
    previous_time <- t0-1

    for (j in seq_along(stages)) {
      candidates <- ev[
        ev$event_name %in% stages[[j]] &
        ev$event_ts > previous_time, ]

      if (nrow(candidates)==0) break

      previous_time <- min(candidates$event_ts)
      stage_users[[j]] <- c(stage_users[[j]], u)
    }
  }

  as.integer(vapply(
    stage_users,
    function(x) length(unique(x)),
    integer(1)
  ))
}

strict <- ordered_counts(
  curated, list(
    "eligible", "view_item",
    "checkout_started", "booking_completed"
  )
)

path_aware <- ordered_counts(
  curated, list(
    "eligible",
    c("view_item", "deep_link_checkout",
      "search_result_select"),
    "checkout_started", "booking_completed"
  )
)

stopifnot(
  identical(strict, c(12L,9L,7L,5L)),
  identical(path_aware, c(12L,11L,9L,7L))
)

print(strict)
print(path_aware)
cat("Strict:", strict[4]/strict[1], "\n")
cat("Path-aware:", path_aware[4]/path_aware[1], "\n")
cat("Backend converted users:", 8/12, "\n")
~~~

**Vì sao R và Python phải cho cùng counts?** Dữ liệu ví dụ được xây **xác định**, không dùng RNG. Nếu code không cho 12/9/7/5, 12/11/9/7, 8/12, hãy kiểm tra thứ tự event, dedup logic và cách lấy cohort trước khi tin biểu đồ.

## 16. Chẩn đoán sự kiện thiếu: đo độ phủ phù hợp với nguồn chuẩn

### 16.1. Missing event rate không chỉ có một mẫu số

Câu hỏi “tracking thiếu bao nhiêu?” cần chỉ rõ:

- Thiếu so với **tất cả đơn vị có cơ hội phát event**?
- Thiếu trong **những người đã completed booking**?
- Thiếu trong **checkout intents do server tạo**?
- Thiếu trong **session có render UI**?
- Thiếu theo **client app version, channel hay network status**?

Với bộ giả lập, ta **chỉ có đủ dữ liệu** để nói:

> Trong 8 completed booking có checkout intent trên ledger, **1** không có client checkout_started matching intent ⇒ **12,5% trong số booking completed**.

Ta **không đủ dữ liệu** để ước tính tỷ lệ mất event trên **mọi checkout attempt chưa hoàn tất booking**, vì ledger giả lập chưa chứa các checkout attempt dở dang.

### 16.2. Một bảng audit production cần chứa gì?

| Khóa/thuộc tính | Mục đích |
| --- | --- |
| **checkout_intent_id** | Khóa ghép đúng thao tác checkout |
| **user_id / account_id tại thời điểm** | Giảm join nhầm và xuyên tenant |
| **server_intent_created_at** | Nguồn chuẩn để biết intent tồn tại |
| **client_checkout_event_id** | Kiểm tra event client có hay không |
| **client_event_ts / received_at** | Phân biệt chưa nhận, trễ, timestamp sai |
| **app_version / sdk_version / platform** | Tìm release gây mất log |
| **session_id / journey_id** | Giữ đúng ngữ cảnh hành trình |
| **consent/permission state** | Xác định event nào **được phép** thu thập |
| **booking_id / status** | Kiểm tra outcome theo ledger |
| **data_snapshot / watermark** | Cửa sổ đã đủ maturity chưa? |

### 16.3. Missing do quyền riêng tư khác missing do bug

Nếu người dùng từ chối analytics tracking, một client event có thể **không được phép thu**, trong khi backend vẫn phải xử lý booking nghiệp vụ. Không thể coi sự vắng mặt đó là lỗi SDK cần “khôi phục”.

Báo cáo cần phân biệt:

- **Not expected to track:** không nằm trong phạm vi được phép/được thiết kế.
- **Expected but not observed:** có cơ sở kỳ vọng event nhưng không thấy sau thời gian chờ hợp lý.
- **Observed late:** đến sau snapshot.
- **Ambiguous:** chưa đủ bằng chứng phân loại.

Đừng tìm cách fingerprint, bypass consent hoặc suy diễn định danh chỉ để làm funnel trông đầy đủ.

## 17. Multi-path funnel: cách thiết kế stage mà không đổi nghĩa sự kiện

### 17.1. OR-path stage hợp lệ

Khi có nhiều đường vào chung:

\[
I_i =
\mathbf{1}\left(
V_i\lor D_i\lor S_i
\right).
\]

Người dùng đạt intent nếu có **ít nhất một loại event được chấp nhận** trong cửa sổ, sau eligible. U12 có cả V và S vẫn chỉ đóng góp **1**.

Đây là **một phép hợp các tập người dùng**, không phải phép cộng event counts.

### 17.2. Khi nào nên thiết kế funnel tách nhánh?

Tách nhánh khi bạn thực sự muốn biết:

- Bao nhiêu người vào qua deep link, search, trang chi tiết?
- Mỗi nhánh có conversion rate sau entry thế nào?
- Nhánh nào có thời gian checkout dài hơn?
- Người dùng **chuyển nhánh** có hành vi khác không?

Nhưng phải chốt quy tắc attribution để tránh một người thuộc nhiều nhánh:

- **First touch trong funnel** — nhánh đầu tiên sau eligible.
- **Last touch trước checkout** — nhánh cuối trước checkout.
- **Multi-touch** — cho phép một người đóng góp vào nhiều nhánh, **không cộng kết quả thành total unique**.
- **Primary entry source** — chọn nhánh theo thông tin server khi có.

Bộ giả lập: U12 vừa V vừa S. Nếu báo tỷ lệ theo **first touch**, U12 thuộc **V**; nếu last touch trước checkout, U12 thuộc **S**. Hai kết quả trả lời câu hỏi **khác nhau**. Không chọn rule sau khi biết nhánh nào có conversion cao.

### 17.3. Re-entry và vòng lặp

U06 có V→V→C: đây là **vòng lặp trước checkout**, không phải hai người.

Trong môi trường thật còn có:

- C→V→C: quay lại trang chi tiết rồi checkout lại.
- C→payment_failed→C: thử lại thanh toán.
- Nhiều checkout_intent cho cùng user.
- Một booking được nhiều người trong account cùng tác động.

Với **user-level funnel**, cần quy định dùng **first valid completion** hay **mọi journey**. Với **journey-level funnel**, cần khóa hành trình (journey_id/checkout_intent_id) và đếm nhiều journey cùng user được phép. Không đổi qua lại hai grain rồi so tỷ lệ trực tiếp.

### 17.4. Nếu bước không bắt buộc thì đừng ép thành stage

**payment_submitted** chỉ có ở U02 và U11 trong kịch bản; một số luồng hoàn tất có thể không phát bước này. Nếu đưa P thành bước bắt buộc của funnel E→I→C→P→B, ta loại nhiều booking hợp lệ vì **thiết kế luồng không yêu cầu P**.

Trước khi gọi một bước là “drop-off”, hãy hỏi:

> “Mọi người dùng hoàn tất booking **có bắt buộc** đi qua hành vi này không?”

Nếu không, hoặc tách funnel theo **branch**, hoặc định nghĩa stage chung ở cấp nghiệp vụ có bằng chứng tương đương.

## 18. Funnel và suy luận: tránh kết luận nhân quả từ tỷ lệ mô tả

### 18.1. So trước/sau khi sửa tracking

Giả sử sau khi sửa SDK, funnel path-aware B tăng từ 7/12 lên 8/12 trên **cùng tập booking nghiệp vụ**. Việc tăng đó có thể hoàn toàn do **coverage tracking**, không phải conversion người dùng tăng.

Vì vậy cần báo **hai chuỗi**:

1. **Business conversion**, dựa trên ledger và cohort được xác định ổn định.
2. **Tracking coverage**, dựa trên các event client kỳ vọng.

Nếu cả hai cùng tăng, vẫn cần kiểm tra mix, seasonality, maturity và thiết kế kiểm định trước khi khẳng định một thay đổi sản phẩm đã gây tăng.

### 18.2. Funnel analysis không thay được A/B test

Tỷ lệ checkout→booking cao ở người vào deep link không chứng minh **deep link làm tăng conversion**:

- Người vào deep link có thể đã có ý định mua mạnh hơn.
- Kênh vào có thể liên quan cohort, chiến dịch hoặc thiết bị.
- User có thể tự chọn nhánh.
- Dữ liệu client của nhánh khác có thể thiếu.

Đó là **selection/confounding**, không tự sửa bằng biểu đồ path hoặc hồi quy thiếu biến.

Nếu muốn đánh giá tác động của thay đổi luồng:

- Xác định **đơn vị randomization** trước (user/account/...).
- Chốt **primary ITT outcome** trên cohort gốc, ưu tiên ledger.
- Theo dõi **exposure**, contamination và tracking quality theo arm.
- Bảo vệ **guardrail** như lỗi thanh toán, hủy, khiếu nại.
- Không lọc những người “đi đúng funnel” sau randomization rồi gọi đó là ITT.

### 18.3. Không so trực tiếp các conversion rate khác denominator

| Chỉ số | Công thức | Ý nghĩa |
| --- | --- | --- |
| **Business user conversion** | 8/12 | Booking completed / eligible user |
| **Strict funnel completion** | 5/12 | Đủ toàn bộ bước E→V→C→B |
| **Path-aware funnel completion** | 7/12 | Đủ E→I→C→B |
| **Strict checkout-to-booking** | 5/7 | Chỉ người đã qua checkout theo strict path |
| **Path-aware checkout-to-booking** | 7/9 | Chỉ người qua checkout theo path-aware path |
| **Raw booking event density** | 10/12 | Dòng B raw trên eligible user; **không là conversion rate** |

Một biểu đồ không nên đặt **10/12 raw events** cạnh **8/12 unique booked users** rồi gọi phần chênh là “doanh thu tăng”. Đó là đổi đơn vị.

## 19. Quy trình khắc phục có thể giao cho kỹ thuật và sản phẩm

### Bước 1 — Xác định câu hỏi và nguồn chuẩn

Chốt người đủ điều kiện, t0, conversion, cửa sổ, identity và nguồn ledger. Không bắt đầu bằng một ảnh funnel mà chưa biết mẫu số.

### Bước 2 — Lập sơ đồ đường đi được phép

Liệt kê:

- Đường chuẩn view_item.
- Deep link hợp lệ.
- Search-result entry hợp lệ.
- Các event tùy chọn như payment_submitted.
- Các vòng lặp/retry checkout.
- Điều kiện business bắt buộc: mọi completed booking có checkout_intent_id.

Mỗi **stage chung** phải có định nghĩa logic rõ, không ép các nhánh thành một hàng sự kiện giả.

### Bước 3 — QA raw events

Kiểm tra:

- Trùng event_id và payload conflict.
- booking_id trùng event_id khác nhau.
- user_id và session_id hợp lệ.
- event_ts so received_at, clock skew, lateness.
- schema_version, SDK/platform và quyền xử lý.
- Số eligible nguồn server so event client.

### Bước 4 — Chọn đúng grain và dedup

Một event_id → một event logic; một booking_id completed → một booking nghiệp vụ; một user-stage → một user đạt stage.

Không dedup theo user_name/event_name tùy tiện và cũng không để join nhiều-nhiều tạo ra conversion ảo.

### Bước 5 — Tính funnel strict và path-aware song song

Strict giúp phát hiện rằng **thiết kế funnel tuyến tính không mô tả hết hành trình**. Path-aware giúp nhìn các con đường hợp lệ và giảm drop-off ảo.

**Cả hai vẫn phải đối chiếu ledger** để không bỏ qua client event bị thiếu.

### Bước 6 — Tính business outcome trực tiếp từ ledger

Lấy eligible cohort cố định; kiểm tra **t0 + 24h**, booking status, timestamp, user/account ownership.

Báo:

- 12 eligible.
- 8 user có booking.
- Business conversion 66,67%.

Đây là nguồn đánh giá hiệu quả nghiệp vụ, sau khi chắc chắn ledger đúng và cohort mature.

### Bước 7 — Chẩn đoán các mismatch theo nguyên nhân khả dĩ

Ví dụ:

- U05/U08: không có view_item **do nhánh hợp lệ**.
- U04: thiếu client checkout tương ứng ledger, **cần kiểm tra instrumentation/consent/delivery**.
- U03/U11: retry cùng event_id, cần idempotent ingestion.
- U12: duplicate business event_id cho cùng booking, cần booking-level dedup.
- U08: received_at đảo thứ tự, cần event-time pipeline.

### Bước 8 — Sửa và đo lại với version rõ

Sau khi sửa:

- Tracking plan version **v2** mô tả các nhánh.
- Ingestion dedup giữ cả event_id và booking_id đúng mục đích.
- Dashboard ghi “strict”, “path-aware”, “business ledger”.
- Backfill lịch sử chỉ khi có nguồn và quyền hợp lệ.
- Có kiểm thử SDK theo app/browser version, thời gian nhận và session boundary.
- Không thay đổi số liệu đã công bố mà không ghi lý do, phiên bản và ngày snapshot.

### Bước 9 — Đề xuất hành động phù hợp

Nếu chỉ có tracking bug: ưu tiên sửa pipeline, **chưa kết luận người dùng bỏ checkout**.

Nếu ledger và tracking đã đúng nhưng checkout→booking thấp: phân tích lỗi thanh toán, giá, bước pháp lý, chất lượng UX, rồi thiết kế thử nghiệm đo được tác động.

**Hành động phải bắt nguồn từ nguyên nhân đã được kiểm chứng, không từ “cột funnel đỏ nhất”.**

## 20. Checklist và lỗi thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| COUNT(*) event rows làm số người | Retry/lặp thao tác làm phình stage | DISTINCT user_id theo stage |
| Xóa event cùng user+event_name | Xóa hai lượt xem thật của U06 | Event dedup bằng event_id |
| Chỉ dedup event_id cho booking | B12 vẫn trùng hai event khác ID | Booking-level dedup bằng booking_id/ledger |
| Đếm B raw là số booking | 10 rows thay vì 8 booking | Nguồn ledger, unique booking_id |
| Coi mọi người không có view_item là rời đi | U05/U08 có đường khác hợp lệ | Path-aware intent stage |
| Cộng người của V+D+S | U12 bị tính hai lần | Union distinct users |
| Coi payment_submitted bắt buộc cho tất cả | Bỏ các luồng hợp lệ | Tách nhánh, thiết kế stage có nghĩa |
| Dùng received_at làm event order | U08 checkout tới sau booking | Event-time với clock validation |
| Chỉ nhìn log client để đo booking nghiệp vụ | U04 không được nhận conversion | Đối soát backend ledger |
| Tự chèn checkout_started ảo | Làm sai provenance dữ liệu | Derived flag + source ghi rõ |
| Ghép checkout của bất kỳ session cùng user | Dễ nối hành trình khác | checkout_intent_id/journey_id |
| Join chỉ user_id vào booking/account | Fan-out và booking sai chủ | Join đủ khóa nghiệp vụ + thời gian |
| Đếm user chưa đủ 24h là nonconverter | Censoring, thấp giả | Maturity rule và watermark |
| Đổi app version mà không audit | Lỗi log bị nhầm thành thay đổi hành vi | QA theo SDK/schema version |
| Bỏ qua quyền riêng tư/opt-out | Xử lý trái chính sách | Consent-aware measurement |
| Không kiểm tra event_id collision | Dedup nhầm payload khác nhau | Quarantine conflicts |
| Không kiểm tra source theo stage | So client và server như đồng nhất | Tracking plan + source truth |
| So conversion từ hai cohort khác nhau | Sai denominator | Cùng eligibility/cohort |
| Tỷ lệ stage sau lớn hơn stage trước nhưng gọi sequential funnel | Logic không còn nested | Máy trạng thái theo thứ tự |
| Lấy p-value từ hàng triệu event làm hàng triệu user | Sai đơn vị độc lập | Inference theo randomization/cluster |
| Chọn nhánh attribution sau xem outcome | Selection và reporting bias | Pre-specify first/last/multi touch |
| Xem missing event là bằng chứng user bỏ cuộc | Nhầm dữ liệu thiếu với hành vi | Điều tra bằng ledger/alternate route |
| Gọi deep link “lỗi thiếu V” | Gây phát sinh event giả | Định nghĩa path hợp lệ |
| Backfill toàn bộ event về user mới login | Sai identity và rủi ro privacy | Link có bằng chứng và phạm vi |
| Tối ưu KPI chỉ bằng hình funnel | Không biết nguyên nhân, có thể giảm guardrail | Điều tra dữ liệu, thử nghiệm đúng |

## 21. Bài tập thực hành

Các bài tập sau sử dụng **duy nhất bộ dữ liệu giả lập 12 user** ở mục 4–12 trừ khi ghi rõ là tình huống độc lập. Không tự cộng dữ liệu của các ví dụ độc lập vào bộ 12 user.

### Bài 1 — Định nghĩa mẫu số

Với 12 người eligible, một người có hai view_item và một người có hai completed bookings, hãy phân biệt:

1. Số event rows.
2. Số user đạt stage.
3. Số booking duy nhất.
4. Tỷ lệ user conversion.

### Bài 2 — Phân biệt các loại trùng

Trong dữ liệu:

- U03 gửi lại checkout_started cùng event_id.
- U11 gửi lại booking_completed cùng event_id.
- U12 phát một booking_completed thứ hai với event_id mới nhưng booking_id giữ nguyên.
- U06 xem item hai lần với hai event_id.

Trường hợp nào được dedup theo event_id, trường hợp nào cần booking_id, và trường hợp nào không nên xóa?

### Bài 3 — Tổng các event logic

Từ bảng flow, tính số event logic theo từng tên và tổng trước retry. Vì sao view_item có nhiều event hơn số user duy nhất ở bước V?

### Bài 4 — Raw so curated

Sau khi thêm ba dòng bất thường, hãy tính:

1. Raw event rows.
2. Số unique event_id.
3. Số dòng sau dedup event_id.
4. Số dòng sau dedup thêm booking_completed theo booking_id.
5. Số booking_id hoàn tất.

### Bài 5 — Funnel strict

Tính bốn stage của E→V→C→B với thứ tự đúng và cửa sổ 24h. Viết tên người dùng hoàn tất chuỗi và tỷ lệ converted trên 12 eligible.

### Bài 6 — Funnel path-aware

Định nghĩa intent = V OR D OR S.

1. Tính stage counts E→Intent→C→B.
2. Nêu tên những người được thêm vào stage B so với strict funnel.
3. Vì sao U12 không được đếm hai lần ở intent?

### Bài 7 — Tỷ lệ qua từng bước

Tính ba stage-to-stage conversion rates cho strict và path-aware. Phân biệt các tỷ lệ này với overall conversion trong cohort.

### Bài 8 — Ledger truth

Ledger có 8 booking completed cho 8 user. Tính tỷ lệ business conversion. Vì sao khác 5/12 và 7/12?

### Bài 9 — Tracking thiếu checkout

U04 có booking B04, checkout_intent_id=CI04 trong ledger nhưng không có checkout_started client.

1. Tỷ lệ thiếu checkout trong những booking đã hoàn tất là bao nhiêu?
2. Có thể gọi đây là tỷ lệ mất checkout trên **tất cả attempts** không?
3. Liệt kê ba nguyên nhân khả dĩ cần điều tra, không được khẳng định khi chưa có dữ liệu.

### Bài 10 — Missing view hay đường hợp lệ?

U05 và U08 không có view_item nhưng có booking. Hãy mô tả hai đường họ đã đi, và giải thích tại sao không cần phát event view_item giả.

### Bài 11 — Event time và received time

Trong U08, checkout_started có event_ts=10:12 và received_at=10:24; booking_completed có event_ts=10:13 và received_at=10:13:05.

1. Thứ tự hành vi thật là gì?
2. Nếu sort received_at, funnel bị sai như thế nào?
3. Có nên tin tuyệt đối timestamp client trong hệ thống thật không?

### Bài 12 — OR-path và nhiều nhánh

Số unique users theo V, D và S lần lượt là 9,1,2. Tại sao tổng 12 khác union unique 11? Đề xuất hai quy tắc phân nhánh **không chồng lấp** nếu muốn so sánh hiệu quả từng đường.

### Bài 13 — Funnel chưa đủ thời gian theo dõi

Một user eligible lúc 20:00 ngày 03/11 và báo cáo chạy lúc 08:00 ngày 04/11. Với outcome window 24h, có nên coi user không có booking là nonconverter đã chốt chưa? Nếu pipeline có thêm độ trễ 12h thì sao?

### Bài 14 — Identity và multi-session

Một user xem item trên điện thoại, checkout trên web, nhưng chỉ được nhận dạng user_id khi đăng nhập trên web. Khi nào có thể nối hành trình? Khi nào phải giữ tách anonymous context?

### Bài 15 — Python tạo và làm sạch event

Chạy mục 8–9. Xác minh raw rows=47, unique event_id=45, curated rows=44, booking_id unique=8 và hai lượt xem thật của U06 còn nguyên.

### Bài 16 — Python path-aware funnel

Chạy mục 10–11. Kiểm tra strict [12,9,7,5], path-aware [12,11,9,7], missing checkout U04, booked_without_view U05/U08. Ghi rõ từng kết quả đo loại đại lượng nào.

### Bài 17 — R end-to-end

Chạy mục 15. Giải thích cách base R xử lý hai tầng dedup và tính funnel theo thứ tự. Vì sao không cần set.seed?

### Bài 18 — SQL đúng grain

Viết một query đếm **distinct user_id trong cohort eligible có booking completed trên ledger** trong 24 giờ. Nêu vì sao COUNT(*) sau JOIN có thể sai khi một user có nhiều booking.

### Bài 19 — Thiết kế funnel khác theo mục đích

Nếu PM muốn biết **nơi người dùng bỏ quy trình**, còn CFO muốn biết **booking hoàn tất**, họ nên dùng chung một hình hay hai metric khác nhau? Viết tên metric, nguồn và caveat phù hợp.

### Bài 20 — Chẩn đoán release

Sau cập nhật SDK, strict funnel B từ 5/12 lên 8/12, nhưng booking ledger vẫn 8/12. Đưa ra ít nhất bốn giả thuyết và kiểm tra để không nhầm **sửa tracking** với **tăng chuyển đổi thật**.

### Bài 21 — Viết báo cáo cho lãnh đạo

Viết sáu đến tám câu giải thích sự khác biệt giữa strict 41,67%, path-aware 58,33% và ledger 66,67%; nêu đúng ba nhóm nguyên nhân, kế hoạch kiểm tra, giới hạn nhân quả và điều kiện trước rollout.

### Gợi ý tự đối chiếu

1. **Bài 1:** Event rows đếm log; user-stage đếm distinct user sau điều kiện thứ tự; booking count dùng distinct booking_id/source ledger; user conversion dùng distinct eligible users có ≥1 booking chia cohort. Không đổi tên các đơn vị.
2. **Bài 2:** U03 và U11 là **retry cùng event_id**; U12 cần **dedup theo booking_id** khi đếm booking; U06 có **hai lượt xem thật**, phải giữ event để đo số lượt xem, nhưng user-stage V chỉ đếm một.
3. **Bài 3:** eligible=12, V=10, D=1, S=2, C=9, P=2, B=8; tổng **44 event logic**. U06 có hai view_item khác event_id nên chỉ có **9 user V**.
4. **Bài 4:** Raw **47**; unique event_id **45**; sau dedup event_id **45**; sau booking-level dedup **44**; unique completed booking_id **8**.
5. **Bài 5:** **[12,9,7,5]**; user hoàn tất **U01,U02,U03,U11,U12**; overall strict **5/12=41,67%**.
6. **Bài 6:** **[12,11,9,7]**; thêm **U05,U08** vào converted logged path. U12 đi cả V và S nhưng intent là **union distinct user_id**.
7. **Bài 7:** Strict E→V **9/12=75%**, V→C **7/9≈77,78%**, C→B **5/7≈71,43%**. Path-aware E→I **11/12≈91,67%**, I→C **9/11≈81,82%**, C→B **7/9≈77,78%**. Overall converted khác với tỷ lệ điều kiện trên stage.
8. **Bài 8:** **8/12=66,67%**. Strict bỏ U04/U05/U08; path-aware khôi phục U05/U08 là đường hợp lệ, vẫn thiếu U04 vì C client không có.
9. **Bài 9:** **1/8=12,5% completed bookings**; không áp cho tất cả checkout attempts. Cần kiểm tra SDK/platform, route, consent/policy, event loss, queue delay, server/client source và timestamp; chưa được kết luận root cause.
10. **Bài 10:** U05 **deep_link_checkout→C→B**; U08 **search_result_select→C→B**. Đây là nhánh sản phẩm hợp lệ, không yêu cầu V; phát V giả phá ngữ nghĩa event.
11. **Bài 11:** Thời gian hành vi C trước B, nên U08 thuộc funnel. Sort received_at sẽ nhìn B trước C và có thể đánh rớt U08 (path-aware cuối còn **6** thay vì **7**). Trong thực tế cần kiểm tra độ tin cậy timestamp, clock skew và nguồn server.
12. **Bài 12:** 9+1+2=12 nhưng union=11 vì **U12 thuộc V và S**. Có thể dùng first valid intent sau eligible hoặc last intent trước checkout; chốt rule trước nhìn outcome.
13. **Bài 13:** **Chưa** đủ 24h follow-up tại 08:00 ngày 04/11. Với late ingestion cần đợi cả cửa sổ outcome và watermark/độ trễ hợp lý cho từng nguồn; không tự gán missing thành nonconversion.
14. **Bài 14:** Chỉ nối khi có bằng chứng hợp lệ về user identity, session/journey, thời gian và quyền xử lý, đúng t0; nếu thiếu bằng chứng hoặc consent thì giữ anonymous context, không fingerprint theo device.
15. **Bài 15:** **47 raw**, **45 event IDs**, **44 curated**, **8 booking IDs**; hai V của U06 vẫn còn vì khác event_id.
16. **Bài 16:** Strict **[12,9,7,5]**, path-aware **[12,11,9,7]**, U04 thiếu C client, U05/U08 booking không có V hợp lệ. Các stage là user counts theo chuỗi, không phải event rows.
17. **Bài 17:** R giữ một bản/event_id theo received_at rồi một bản completed event/booking_id; máy trạng thái đếm mỗi user một lần khi các stage xuất hiện đúng thứ tự. Dữ liệu deterministic, **không dùng RNG** nên không cần seed.
18. **Bài 18:** Chọn distinct cohort user_id, dùng EXISTS tới ledger booking completed theo \([t0,t0+24h]\). COUNT(*) sau JOIN có thể đếm nhiều booking của cùng user và làm numerator phình.
19. **Bài 19:** PM xem strict/path-aware step funnel với ghi rõ các đường hợp lệ và coverage; CFO xem user conversion/booking count từ **backend ledger**. Hai metric bổ trợ nhưng không nên trộn denominator hay đổi tên.
20. **Bài 20:** Kiểm tra event allowlist/schema SDK, retry/idempotency, path classification, event_ts/received_at, cohort, consent, identity, late events và ledger đối soát. Nếu ledger không tăng, tăng strict funnel có thể chỉ do tracking/định nghĩa.
21. **Bài 21:** Ví dụ: “Trên 12 người đủ điều kiện của dữ liệu giả lập, funnel tuyến tính E→V→C→B có 5 người hoàn tất (41,67%). Khi chấp nhận ba đường khám phá hợp lệ, funnel ghi nhận 7 người (58,33%) vì U05 và U08 không cần đi qua view_item. Ledger có 8 người hoàn tất booking (66,67%) và thêm U04, người có checkout intent nhưng không có checkout_started phía client. Log thô còn có hai dòng retry cùng event_id và một event completed dư cho cùng booking_id, nên phải dedup đúng cấp. Nhóm sẽ kiểm tra tracking plan, SDK/consent, timestamp và đối soát nguồn server trước khi diễn giải drop-off như hành vi bỏ cuộc. Không có bằng chứng từ funnel này rằng một giao diện cụ thể gây tăng/giảm conversion. Quyết định cải tiến sản phẩm cần số liệu đã QA, outcome nghiệp vụ và thử nghiệm phù hợp với guardrail.”

## Kết luận

**Funnel là một phép đo có điều kiện trên dữ liệu và mô hình hành trình, không phải ảnh chụp hoàn hảo của ý định người dùng.** Một người có thể đi qua nhiều nhánh, xem lại một bước, hoặc hoàn tất booking dù client không ghi đủ các stage. Một event có thể gửi lại cùng event_id; một booking có thể được phát nhiều lần với event_id khác. Nếu trộn event rows, user counts và booking counts, biểu đồ có thể sai nghiêm trọng dù code chạy không lỗi.

Trong DATA_ANALYTICS, hãy bắt đầu từ **cohort, identity, cửa sổ và outcome nghiệp vụ**, sau đó kiểm tra **missing events, duplicates, paths, order, maturity, quyền dữ liệu và provenance**. Trên bộ giả lập, strict funnel là **5/12**, path-aware funnel **7/12**, còn nguồn booking chuẩn **8/12**; khác biệt đã được giải thích bằng **hai đường đi hợp lệ** và **một dấu hiệu tracking client thiếu**. Python, SQL và R giúp đối soát định lượng, nhưng kết luận nguyên nhân và quyết định triển khai phải dựa trên bằng chứng xác minh thêm để có **khuyến nghị kinh doanh có căn cứ**.
