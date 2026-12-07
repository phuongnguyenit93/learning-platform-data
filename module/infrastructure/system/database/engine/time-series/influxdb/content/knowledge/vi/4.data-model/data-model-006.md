# Danh tính điểm dữ liệu trong InfluxDB 1.x và 2.x

> **Chương:** Mô hình dữ liệu  
> **Phạm vi phiên bản:** InfluxDB **1.x** và **2.x OSS / Cloud TSM**, dùng storage engine TSM và line protocol. Nội dung về ghi trùng điểm trong bài **không được mặc nhiên áp dụng cho InfluxDB 3.x**.  
> **Bối cảnh ứng dụng:** Metrics máy chủ, cảm biến công nghiệp, số liệu vận hành và sự kiện có dấu thời gian. Đây là phần nền tảng để thiết kế tags, fields, timestamp; thu thập qua Telegraf; lưu giữ dữ liệu và truy vấn đáng tin cậy.

## 1. Một điểm dữ liệu trong InfluxDB được nhận diện bằng gì?

Đối với **InfluxDB 1.x và 2.x**, trong phạm vi một nơi lưu dữ liệu, **danh tính của point** được xác định bằng tổ hợp:

**Measurement + bộ tags (*tag set*) + timestamp**

Ký hiệu khái niệm:

```text
PointIdentity = (measurement, canonical_tag_set, timestamp)
```

**Field key** và **field value** không tham gia vào tổ hợp nhận diện point này. Một point có thể mang **nhiều fields**. Hai lần ghi cùng measurement, cùng tag set và cùng thời điểm được xử lý như **ghi vào cùng một point**: tập fields được hợp nhất, còn field key bị trùng nhận giá trị của lần ghi mới trong thứ tự ghi được xác định.

Ví dụ tối giản:

```text
sensor,device_id=s01,site=hcm temperature_c=24.0,humidity_pct=60.0 1704067200000000000
sensor,device_id=s01,site=hcm temperature_c=25.5 1704067200000000000
```

Sau khi **hai lần ghi tuần tự** thành công, point tại `2024-01-01T00:00:00Z` có:

| Thành phần | Kết quả |
| --- | --- |
| Measurement | `sensor` |
| Tag `device_id` | `s01` |
| Tag `site` | `hcm` |
| Timestamp | `1704067200000000000` ns |
| Field `temperature_c` | **25.5** — giá trị mới thay giá trị cũ |
| Field `humidity_pct` | **60.0** — được giữ lại vì lần ghi sau không nhắc tới |

Đây là **field-set union** (*hợp nhất tập fields*), không phải tự động tạo ra hai dòng lịch sử độc lập. Nếu yêu cầu nghiệp vụ là “ghi nhận hai sự kiện riêng biệt” thì hai sự kiện cần **danh tính point khác nhau** hoặc một mô hình lưu trữ sự kiện phù hợp hơn.

### Mục tiêu sau bài học

Bạn cần có khả năng:

1. Tự xác định hai dòng line protocol có cùng danh tính point hay không.
2. Dự đoán kết quả ghi trùng field, ghi thêm field và ghi khác tag/timestamp.
3. Phân biệt **point identity**, **series**, **field**, **tag** và **phạm vi lưu trữ**.
4. Giải thích vì sao thay precision từ nanosecond sang second có thể làm nhiều quan sát chồng nhau.
5. Thiết kế dữ liệu metrics, cảm biến và sự kiện để tránh mất thông tin khi gửi lại, ghi theo batch hoặc thu thập bằng Telegraf.
6. Kiểm tra hiện tượng này với InfluxQL của 1.x và Flux của 2.x.

---

## 2. Đọc một dòng line protocol đúng cách

Cấu trúc phổ biến:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [timestamp]
```

Dấu **cách đầu tiên** tách measurement/tags khỏi fields; dấu cách tiếp theo, nếu có, tách timestamp khỏi fields. Dấu **phẩy** nối các tags hoặc fields trong cùng phần.

Ví dụ:

```text
machine_metrics,host=web01,region=ap_southeast cpu_pct=83.2,requests=125i,healthy=true,status="busy" 1704067200000000000
```

| Phần | Ví dụ | Tham gia danh tính point? | Ghi chú |
| --- | --- | --- | --- |
| Measurement | `machine_metrics` | **Có** | Chỉ tên nhóm quan sát |
| Tag key/value | `host=web01` | **Có** | Dùng để định danh/phân nhóm nguồn |
| Tag key/value | `region=ap_southeast` | **Có** | Giá trị tag luôn là chuỗi |
| Field key/value | `cpu_pct=83.2` | **Không** | Float đo được |
| Field key/value | `requests=125i` | **Không** | Integer dùng hậu tố `i` |
| Field key/value | `healthy=true` | **Không** | Boolean |
| Field key/value | `status="busy"` | **Không** | Field string cần dấu nháy kép |
| Timestamp | `1704067200000000000` | **Có** | Unix nanoseconds, tương đương 2024-01-01T00:00:00Z |

Có thể đặt nhiều fields trên cùng point: ví dụ CPU phần trăm, số request và trạng thái của cùng máy ở cùng thời điểm. Chia mỗi field thành một dòng ghi riêng **không tạo ra nhiều point** nếu measurement, tags và timestamp vẫn giống nhau.

**Đừng nhầm phần có giá trị số với tag.** `host=web01` là tag vì nó đứng **trước dấu cách đầu tiên**; `requests=125i` là field vì nó đứng sau dấu cách. Tên key một mình không quyết định vai trò.

### 2.1. Tag set là một tập, không phải danh sách theo thứ tự viết

Hai dòng:

```text
cpu,host=web01,region=sg usage_pct=42.0 1704067200000000000
cpu,region=sg,host=web01 usage_pct=43.0 1704067200000000000
```

có **cùng measurement, cùng hai cặp tag key/value và cùng timestamp**. Thứ tự xuất hiện của các tags không làm thành danh tính khác. Với hai lần ghi tuần tự thành công, `usage_pct` cuối cùng là **43.0**.

Trong hệ thống thật, vẫn nên chuẩn hóa **thứ tự tag key** khi tạo line protocol vì giảm các biến thể không cần thiết và hỗ trợ nén/đường ghi hiệu quả hơn. Tuy nhiên, đổi vị trí `host` và `region` không được dùng làm cách “tạo bản ghi mới”.

### 2.2. Giá trị tag khác nhau dù chỉ một ký tự vẫn tạo danh tính khác

```text
cpu,host=web01,region=sg usage_pct=42.0 1704067200000000000
cpu,host=web01,region=vn usage_pct=42.0 1704067200000000000
```

Hai point **khác nhau** vì `region` khác (`sg` so với `vn`), dù measurement, host, field và thời gian giống hệt. Giá trị tag phân biệt chữ hoa/chữ thường, ví dụ `site=HCM` và `site=hcm` là hai giá trị khác nếu dữ liệu được ghi đúng như vậy.

Nếu một thiết bị đang `site=hcm` mà ứng dụng gửi lại ở `site=danang`, đó là **hai định danh point**, không phải phép cập nhật tag của point cũ. Đổi tag có thể làm dữ liệu được hiểu như **nguồn mới**.

### 2.3. Field set không phải khóa duy nhất của point

Hai dòng dưới đây **không phải hai point**:

```text
sensor,device_id=s01 temperature_c=24.0 1704067200000000000
sensor,device_id=s01 humidity_pct=62.0 1704067200000000000
```

Chúng tạo **một point có hai field** sau khi hợp nhất. Khi muốn lưu hai quan sát ở hai thời điểm khác nhau, phải thay timestamp; khi muốn phân biệt hai cảm biến, phải thay tag định danh cảm biến; khi muốn lưu hai đại lượng của **cùng** cảm biến tại **cùng** thời điểm, đặt hai fields trên cùng point là hợp lý.

---

## 3. Phạm vi của danh tính: 1.x và 2.x có “không gian tên” khác nhau

Tổ hợp measurement + tag set + timestamp chỉ có ý nghĩa **bên trong nơi lưu chứa point**.

### 3.1. InfluxDB 1.x: Database và retention policy

InfluxDB 1.x thường tổ chức dữ liệu:

```text
database
  └── retention policy
       └── measurement
            └── points
```

Ví dụ:

- Database `factory`, retention policy `raw_30d`, measurement `sensor`.
- Database `factory`, retention policy `hourly_1y`, measurement `sensor`.

Hai điểm có measurement/tags/timestamp giống hệt nhưng lưu ở **hai retention policies khác nhau** không ghi đè qua lại. Tương tự, hai databases khác nhau là những không gian lưu trữ riêng.

Để so sánh trên cùng namespace, hãy giữ cố định **database + retention policy**. Một HTTP write v1 có thể chỉ rõ `db` và `rp`:

```text
POST /write?db=factory&rp=raw_30d&precision=ns
```

Nếu bỏ `rp`, server dùng **retention policy mặc định** của database. Đừng trông chờ các lần ghi đến các RP khác nhau tự gộp thành một point.

### 3.2. InfluxDB 2.x: Organization và bucket

InfluxDB 2.x tổ chức:

```text
organization
  └── bucket
       └── measurement
            └── points
```

Bên trong **một bucket**, hai bản ghi cùng measurement + tag set + timestamp sẽ áp dụng quy tắc hợp nhất fields. Ghi cùng “danh tính hiển thị” vào **hai buckets khác nhau** vẫn tạo các dữ liệu độc lập. Một bucket cũng gắn với chính sách retention của nó; hết hạn giữ là chuyện **vòng đời dữ liệu**, không phải cơ chế tạo khóa của point.

Ví dụ endpoint ghi v2:

```text
POST /api/v2/write?org=factory&bucket=sensors_raw&precision=ns
```

**Lưu ý:** DBRP mapping khi dùng InfluxQL tương thích trên 2.x ánh xạ **database + retention policy của giao diện v1** đến **bucket thật**. Mapping này không biến hai buckets thành một và không thay đổi quy tắc nhận diện point bên trong mỗi bucket.

### 3.3. Bảng tóm tắt phạm vi

| Khía cạnh | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Không gian lưu trữ cần cố định | Database + retention policy | Organization/bucket |
| Khóa nhận diện point trong không gian đó | Measurement + tag set + timestamp | Measurement + tag set + timestamp |
| Hai lần ghi cùng khóa, field key khác | Hợp nhất fields | Hợp nhất fields |
| Hai lần ghi cùng khóa, cùng field key | Giá trị mới thay giá trị cũ theo thứ tự ghi | Giá trị mới thay giá trị cũ theo thứ tự ghi |
| Cùng khóa nhưng nơi lưu khác | Không hợp nhất giữa DB/RP khác | Không hợp nhất giữa buckets khác |
| Truy vấn điển hình | InfluxQL | Flux; InfluxQL khi cấu hình DBRP mapping |
| Engine | TSM | TSM (OSS/Cloud TSM) |

Các kết luận ở đây là về **InfluxDB 1.x/2.x**. InfluxDB 3 Core/Enterprise sử dụng engine mới và có **ngữ nghĩa xử lý ghi trùng khác**; không áp dụng máy móc quy tắc “lần ghi sau chắc chắn thắng” cho 3.x.

---

## 4. Quy tắc hợp nhất điểm khi ghi trùng: Làm rõ từng trường hợp

Giả sử ta ghi **tuần tự**, chờ mỗi lần ghi thành công, vào **cùng một bucket/DB-RP**. Tất cả dòng sau đều ở cùng measurement `environment`, cùng tags `site=hcm,device_id=s01` và timestamp `1704067200000000000`, trừ khi ghi chú khác đi.

### 4.1. Lần đầu: Tạo point

```text
environment,site=hcm,device_id=s01 temperature_c=25.0,humidity_pct=60.0 1704067200000000000
```

Kết quả:

| Field key | Giá trị |
| --- | ---: |
| `temperature_c` | 25.0 |
| `humidity_pct` | 60.0 |

### 4.2. Ghi cùng point và cùng field key: Overwrite field

```text
environment,device_id=s01,site=hcm temperature_c=26.0 1704067200000000000
```

Đổi thứ tự tags không làm thay đổi danh tính. `temperature_c` được cập nhật thành **26.0**; `humidity_pct` **vẫn là 60.0**.

Điều quan trọng: ghi lần hai **không xóa** field `humidity_pct` chỉ vì dòng mới không mang field này. Nếu muốn xóa dữ liệu/hủy một field khỏi point thì cần cơ chế xóa/phục hồi phù hợp, không thể coi “ghi lại point với ít fields hơn” là bản cập nhật thay thế toàn bộ bản ghi.

### 4.3. Ghi cùng point nhưng field key mới: Union

```text
environment,site=hcm,device_id=s01 battery_pct=90i 1704067200000000000
```

Kết quả chung:

| Field key | Giá trị | Nguồn |
| --- | ---: | --- |
| `temperature_c` | 26.0 | Ghi lần 2 |
| `humidity_pct` | 60.0 | Ghi lần 1 |
| `battery_pct` | 90 | Ghi lần 3 |

Ba lần ghi tương ứng với **một danh tính point** nhưng **ba fields**. Một cách viết tương đương về mặt nội dung là ghi ngay từ đầu:

```text
environment,device_id=s01,site=hcm temperature_c=26.0,humidity_pct=60.0,battery_pct=90i 1704067200000000000
```

### 4.4. Cùng measurement và timestamp nhưng khác tag: Point khác

```text
environment,device_id=s02,site=hcm temperature_c=31.0 1704067200000000000
```

Đây là **point thứ hai**, vì `device_id=s02` khác `s01`. Nó không ghi đè nhiệt độ của `s01`. Chỉ cần một tag khác là tag set khác.

### 4.5. Cùng measurement và tags nhưng khác timestamp: Point khác

```text
environment,device_id=s01,site=hcm temperature_c=27.0 1704067201000000000
```

Thời gian này là **2024-01-01T00:00:01Z**, muộn hơn point đầu đúng 1 giây. Dù measurement và tags giống hệt, đây là **point mới**. InfluxDB có thể lưu hai mức nhiệt khác nhau ở hai timestamp.

### 4.6. Cùng mọi thứ trừ measurement: Point khác

```text
ambient,device_id=s01,site=hcm temperature_c=26.0 1704067200000000000
```

`ambient` và `environment` là hai measurement khác. Chúng không hợp nhất point dù tag, field và timestamp giống nhau.

### 4.7. Bảng quyết định nhanh

| Hai lần ghi so với nhau | Có cùng point identity? | Điều xảy ra |
| --- | --- | --- |
| Measurement, tags, timestamp y hệt; field key trùng | **Có** | Field trùng lấy giá trị của ghi mới; fields khác giữ lại |
| Measurement, tags, timestamp y hệt; field key khác | **Có** | Hợp nhất tập fields |
| Tags chỉ đổi thứ tự | **Có** | Không tạo point mới |
| Một tag value khác | **Không** | Point khác |
| Một tag key bị thêm/bớt | **Không** | Point khác |
| Measurement khác | **Không** | Point khác |
| Timestamp khác dù chỉ 1 ns | **Không** | Point khác |
| DB/RP khác (1.x) hoặc bucket khác (2.x) | **Không cùng phạm vi** | Lưu độc lập |
| Chỉ field value khác | **Có** | Overwrite field tương ứng |

**Giới hạn thực tế:** Nếu nhiều client ghi **đồng thời** vào cùng danh tính, không nên dựa trên “đến mạng sau sẽ thắng” như một cơ chế giao dịch có thứ tự. Các ví dụ overwrite ở trên giả định **lần ghi trước đã hoàn tất** rồi mới ghi lần sau. InfluxDB 1.x/2.x là TSDB tối ưu thu thập dữ liệu theo thời gian, không phải bộ quản lý version hay khóa giao dịch để giải quyết tranh chấp cập nhật nghiệp vụ.

---

## 5. Point identity khác series và cardinality như thế nào?

Đây là một trong những chỗ dễ nhầm nhất.

### 5.1. Point: quan sát tại một thời điểm

Ví dụ:

```text
cpu,host=web01,cpu=cpu-total usage_user=12.4,usage_system=7.1 1704067200000000000
cpu,host=web01,cpu=cpu-total usage_user=14.2,usage_system=8.0 1704067210000000000
```

Có **hai points**, cách nhau 10 giây. Cùng measurement và tags nhưng timestamp khác. Mỗi point có hai fields.

### 5.2. Series: chuỗi một đại lượng theo thời gian

Về mặt phân tích, `usage_user` của `cpu` trên `host=web01,cpu=cpu-total` là **một chuỗi giá trị theo thời gian**; `usage_system` là một chuỗi field khác. Trong nhiều phần tài liệu InfluxDB 1.x/2.x, series được mô tả bằng **measurement + tag set + field key**, trong khi **point identity chỉ cần measurement + tag set + timestamp**. Đây là hai khái niệm ở hai cấp:

```text
Point identity:
  cpu + {host=web01, cpu=cpu-total} + 2024-01-01T00:00:00Z

Các chuỗi field quan sát qua thời gian:
  cpu + {host=web01, cpu=cpu-total} + usage_user
  cpu + {host=web01, cpu=cpu-total} + usage_system
```

Không được kết luận “cứ thêm một field thì tạo một point khác tại cùng timestamp”. **Field key** có thể tham gia cách phân biệt chuỗi giá trị field, nhưng **không** nằm trong khóa nhận diện **point** khi ghi trùng.

### 5.3. High series cardinality là gì?

**Cardinality** liên quan tới số tổ hợp định danh chuỗi khác nhau. Trong TSM 1.x/2.x, tag có nhiều giá trị khác nhau, đặc biệt tag **định danh từng request/event**, dễ làm tăng số chuỗi cần theo dõi.

Xét hai thiết kế metrics API:

**Thiết kế A — request ID thành tag:**

```text
http_requests,service=checkout,request_id=86a1 latency_ms=17.5 1704067200000000000
http_requests,service=checkout,request_id=86a2 latency_ms=21.3 1704067200000000000
http_requests,service=checkout,request_id=86a3 latency_ms=18.8 1704067200000000000
```

Mỗi `request_id` là một tag value khác. Hàng triệu requests sẽ tạo ra rất nhiều series identity, gây tốn index và bộ nhớ của InfluxDB 1.x/2.x.

**Thiết kế B — đo metrics tổng hợp trên chiều ổn định:**

```text
http_metrics,service=checkout,route=/orders,method=POST request_count=125i,latency_p95_ms=68.0 1704067200000000000
```

Ở đây tags phản ánh các chiều truy vấn ổn định hơn (`service`, `route`, `method`), còn số request và p95 là fields. Một log hoặc kho lưu sự kiện riêng có thể lưu từng request ID nếu cần điều tra chi tiết.

**Đánh đổi:** Biến `request_id` thành **field string** giảm áp lực cardinality do tag, nhưng không tự làm truy vấn “tìm đúng request ID bất kỳ” nhanh; field filtering trong TSM không được lập chỉ mục tag như các tag. Nếu truy vấn theo ID là yêu cầu cốt lõi, xem xét một kho log/sự kiện hoặc chỉ mục phù hợp.

---

## 6. Precision và timestamp có thể làm hai quan sát “vô tình thành một”

Timestamp là **một phần của danh tính point**. Mất độ chính xác timestamp có thể khiến nhiều quan sát khác nhau bị coi là một point, dù dữ liệu đúng nguồn và measurement.

### 6.1. Hai lần đo cách nhau 200 ms

Thiết bị đo:

| Thời điểm thực | Nhiệt độ |
| --- | ---: |
| 2024-01-01T00:00:00.100Z | 25.0°C |
| 2024-01-01T00:00:00.300Z | 29.0°C |

Nếu ghi **nanosecond** đúng:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200100000000
sensor,device_id=s01 temperature_c=29.0 1704067200300000000
```

Hai timestamp khác nhau → **hai points**.

Nếu gateway **cắt cả hai về giây** và cùng gửi `1704067200` với `precision=s`:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200
sensor,device_id=s01 temperature_c=29.0 1704067200
```

Hai dòng cùng measurement + tags + timestamp **sau quy đổi** → cùng point. Nếu ghi tuần tự, 29.0°C có thể thay 25.0°C. Đỉnh và lịch sử từng lần đo đã mất tính phân biệt.

**Giải pháp:** Chọn precision đủ cho tốc độ dữ liệu thật và bảo toàn timestamp quan sát của thiết bị; đừng hạ xuống giây chỉ vì dashboard hiển thị theo phút. Nếu hai sự kiện thực sự trùng timestamp ở precision tối đa mà vẫn cần giữ riêng, phải thiết kế bổ sung chiều định danh/đường lưu sự kiện phù hợp và cân nhắc cardinality.

### 6.2. Lỗi nhầm đơn vị khi ghi qua HTTP

V1 endpoint:

```text
/write?db=factory&precision=s
```

V2 endpoint:

```text
/api/v2/write?org=factory&bucket=sensors_raw&precision=s
```

Thông số `precision=s` nói timestamp trong payload là **giây**. Tương tự, có `precision=ms` cho milliseconds, `precision=us` cho microseconds và `precision=ns` cho nanoseconds theo API tương ứng.

Nếu gửi `1704067200` mà bỏ precision trên các endpoint mặc định **nanoseconds**, server có thể hiểu timestamp ở gần Unix epoch (năm 1970), không phải ngày 01/01/2024. Đây **không phải vấn đề point identity trùng**, nhưng dễ bị hiểu nhầm vì truy vấn “gần đây” trả rỗng.

Ngược lại, nếu gửi `1704067200000000000` nanoseconds nhưng khai báo `precision=s`, thời điểm quy đổi sẽ nằm cực xa tương lai/vượt giới hạn thời gian hỗ trợ và có thể bị từ chối. **Không đoán đơn vị timestamp theo số chữ số khi xử lý pipeline**; hãy quy định rõ từ nguồn tới API.

### 6.3. Không gửi timestamp có ổn không?

InfluxDB có thể gán **thời điểm server nhận point** nếu dòng ghi không cung cấp timestamp. Đây là lựa chọn tiện cho metrics thu thập trực tiếp hoặc demo, nhưng với IoT mất mạng/gửi bù thì **server receive time ≠ observation time**.

Một số rủi ro:

- Dữ liệu đến muộn bị đặt vào hiện tại, làm sai đồ thị và alert.
- Hai metrics được gửi ở các request/batch khác nhau sẽ mang timestamp khác nhau, khó đặt vào cùng point nếu lẽ ra cùng một chu kỳ đo.
- Cùng thiết bị gửi nhiều điểm mỗi giây nhưng độ chính xác nguồn chỉ đến giây sẽ dễ chồng điểm.
- Đồng hồ giữa collector và sensor không đồng bộ có thể gây dữ liệu “tương lai”, lệch thứ tự hoặc thiếu ở cửa sổ query.

Thiết kế tốt quy định **nguồn timestamp**, **độ chính xác**, **UTC**, đồng bộ NTP và chính sách xử lý dữ liệu gửi lại.

---

## 7. Hệ quả đối với Telegraf và các pipeline metrics

Telegraf thu thập CPU, RAM, disk, sensor hoặc message broker theo chu kỳ `interval` rồi ghi tới InfluxDB qua output plugin.

| Hệ thống | Output plugin thường dùng | Đích |
| --- | --- | --- |
| InfluxDB 1.x | `[[outputs.influxdb]]` | `database`, tùy chọn retention policy |
| InfluxDB 2.x OSS/Cloud (TSM) | `[[outputs.influxdb_v2]]` | `organization` và `bucket` |

Ví dụ **Telegraf → InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "YOUR_WRITE_TOKEN"
  organization = "factory"
  bucket = "metrics_raw"
```

Giả sử `inputs.cpu` tạo measurement `cpu` với tag host và `cpu=cpu-total`, chứa fields `usage_user`, `usage_system`, `usage_idle`. Ở mỗi timestamp, nó có thể tạo **một point với nhiều fields**. Nếu một agent/gateway khác cũng ghi cùng measurement, tags và timestamp nhưng giá trị field khác, có thể xảy ra **ghi đè**.

### 7.1. Cách tránh trùng không chủ đích

- **Định danh nguồn rõ ràng:** giữ tag `host`, `device_id` hoặc `sensor_id` thống nhất. Hai thiết bị khác nhau mà cùng thiếu tag định danh có thể chồng dữ liệu nếu đo cùng measurement và timestamp.
- **Không đổi tag theo cảm tính:** `host=server-1` và `host=SERVER-1` tạo hai danh tính khác nhau; kết quả group theo host phân mảnh.
- **Một nơi quyết định timestamp:** nếu cả gateway và agent cùng thay timestamp, khó kiểm soát việc nào là retry và việc nào là point mới.
- **Cẩn thận hai agent ghi cùng nguồn:** nhân đôi agent không đồng nghĩa tăng gấp đôi số points; có thể overwrite fields hoặc tạo các điểm có timestamp lệch nhau, tùy cách gửi.
- **Batch/retry nhất quán:** cùng point identity và cùng field values có thể gửi lại được, nhưng không được dùng cơ chế merge để tuyên bố pipeline đảm bảo *exactly once*. Cần đo cả số điểm gốc và retry/failure theo vận hành.
- **Không dùng field làm khóa định danh:** nếu muốn phân biệt `sensor_id`, nó nên là tag (trong phạm vi cardinality được kiểm soát) thay vì chỉ một field string.

### 7.2. Thiết kế cho phép gửi lại an toàn

Giả sử gateway thu mỗi 10 giây, mạng có thể gián đoạn 5 phút rồi gửi bù. Muốn retry một bản ghi không sinh ra lần đo mới:

1. Giữ nguyên **measurement**, **tag set**, **timestamp lấy lúc cảm biến quan sát**.
2. Giữ kiểu field và giá trị nếu retry đúng dữ liệu đã ghi.
3. Dùng batch và cơ chế retry có giới hạn, quan sát lỗi ghi.
4. Nếu cần **hiệu chỉnh** điểm cũ, ghi có chủ đích vào cùng danh tính với field key cần sửa, chờ xác nhận write; lưu audit ngoài nếu phải chứng minh ai/bao giờ đã sửa.
5. Nếu cần giữ **toàn bộ lịch sử của từng lần sửa**, không thể trông chờ union/overwrite của point cung cấp lịch sử các revision. Hãy dùng mô hình event log/version riêng.

Khi bổ sung một field mới, ví dụ `sensor_status` tại timestamp cũ, InfluxDB 1.x/2.x có thể hợp nhất với các fields đã có. Điều này hữu ích cho dữ liệu cùng chu kỳ, nhưng cũng có thể che giấu lỗi collector ghi thiếu field do các giá trị cũ không bị xóa.

---

## 8. Truy vấn xem kết quả trên InfluxDB 1.x và 2.x

Các ví dụ sau dùng cùng measurement `environment` và timestamp `1704067200000000000` (01/01/2024 UTC). Vì dữ liệu mẫu là **lịch sử**, môi trường thực hành cần retention đủ dài (hoặc thay bằng timestamp hiện thời phù hợp retention). Giả sử kết quả đã ghi trong một DB/RP hoặc bucket chưa có điểm trùng tương tự.

### 8.1. Ghi lần lượt ba dòng mô phỏng

```text
environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067200000000000
environment,site=hcm,device_id=s01 temperature_c=26.0 1704067200000000000
environment,device_id=s01,site=hcm battery_pct=90i 1704067200000000000
```

Sau khi ghi tuần tự, bạn sẽ có **một point** cho s01 tại thời điểm đó, ba fields: `temperature_c=26.0`, `humidity_pct=60.0` và `battery_pct=90i`.

**Ghi qua API v1 của InfluxDB 1.x** (ví dụ database `factory` đã tồn tại và server local không bật auth):

```bash
curl --request POST \
  'http://localhost:8086/write?db=factory&precision=ns' \
  --data-binary 'environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/write?db=factory&precision=ns' \
  --data-binary 'environment,site=hcm,device_id=s01 temperature_c=26.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/write?db=factory&precision=ns' \
  --data-binary 'environment,device_id=s01,site=hcm battery_pct=90i 1704067200000000000'
```

Nếu có nhiều retention policies, chỉ rõ `rp`; ví dụ ở đây dùng **RP mặc định**. Nếu server bật auth, thêm cơ chế xác thực đúng cấu hình.

**Ghi qua API v2 của InfluxDB 2.x OSS** (ví dụ organization `factory`, bucket `sensors_raw` đã tồn tại và có quyền ghi):

```bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary 'environment,device_id=s01,site=hcm temperature_c=25.0,humidity_pct=60.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary 'environment,site=hcm,device_id=s01 temperature_c=26.0 1704067200000000000'

curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary 'environment,device_id=s01,site=hcm battery_pct=90i 1704067200000000000'
```

Trong môi trường thật, thay `YOUR_WRITE_TOKEN` bằng giá trị được lấy an toàn từ secret store/biến môi trường, không commit token. Ví dụ lệnh được tách thành ba HTTP requests để **thứ tự overwrite có thể quan sát**, không gửi cùng lúc từ nhiều worker.

### 8.2. InfluxQL trên InfluxDB 1.x

Dùng query sau trên DB `factory` với RP mặc định:

```sql
SELECT *
FROM "environment"
WHERE "device_id" = 's01'
  AND "site" = 'hcm'
  AND time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T00:00:01Z';
```

Kết quả mong đợi về mặt logic là **một dòng** ở thời điểm `2024-01-01T00:00:00Z`, mang `temperature_c=26.0`, `humidity_pct=60.0`, `battery_pct=90`. Cột tag `device_id` và `site` xuất hiện theo giao diện hiển thị/query client. Nếu muốn kiểm tra tag key, có thể truy vấn metadata InfluxQL, nhưng tag order không ảnh hưởng identity.

**Truy vấn lọc thiết bị:**

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "environment"
WHERE "device_id" = 's01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T00:00:01Z';
```

Dữ liệu thuộc các thời điểm khác hay tag set khác không được xem là “bản sao” chỉ vì cũng nằm trong measurement `environment`. Luôn kiểm tra time range, DB và RP.

### 8.3. Flux trên InfluxDB 2.x: Vì sao thấy nhiều dòng cùng timestamp?

Flux thường biểu diễn mỗi **field** dưới dạng một hàng riêng với các cột `_time`, `_measurement`, `_field` và `_value`. Do đó sau khi lưu **một point có ba fields**, truy vấn Flux có thể cho **ba hàng**, thậm chí chia thành các **tables** khác nhau theo group key.

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:01Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01" and
    r.site == "hcm"
  )
  |> keep(columns: [
    "_time", "_measurement", "_field", "_value",
    "device_id", "site"
  ])
```

Diễn giải kết quả (bỏ qua các cột phụ):

| `_time` | `device_id` | `_field` | `_value` |
| --- | --- | --- | ---: |
| 2024-01-01T00:00:00Z | s01 | `temperature_c` | 26.0 |
| 2024-01-01T00:00:00Z | s01 | `humidity_pct` | 60.0 |
| 2024-01-01T00:00:00Z | s01 | `battery_pct` | 90 |

**Ba hàng trong kết quả Flux không có nghĩa ba point khác nhau.** Khi muốn nhìn các fields thành cột trên cùng hàng, dùng `pivot`:

```flux
from(bucket: "sensors_raw")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:01Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r.device_id == "s01" and
    r.site == "hcm"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> keep(columns: [
    "_time", "device_id", "site",
    "temperature_c", "humidity_pct", "battery_pct"
  ])
```

Kết quả có một hàng với ba cột giá trị, miễn là query giữ đúng group key và cùng measurement/tag set. `pivot` chỉ **đổi cách trình bày** kết quả truy vấn; không tạo hay gộp lại dữ liệu đã lưu trên ổ đĩa.

### 8.4. Đếm kết quả phải trả lời đúng “đếm cái gì?”

Trong hệ thống có 1.000 cảm biến và nhiều fields:

- **Số điểm nhận diện khác nhau:** số tổ hợp measurement + tags + timestamp bên trong namespace đang xét.
- **Số hàng trong Flux output:** có thể nhiều hơn số point vì một point có nhiều fields.
- **Số giá trị field hợp lệ:** phụ thuộc field được chọn, null/khuyết, range và pipeline.
- **Số sự kiện nghiệp vụ:** không nhất thiết bằng số point, vì hai sự kiện có thể va chạm danh tính hoặc một sự kiện có nhiều fields.

Khi làm alert “có tối thiểu 20 samples trong 5 phút”, cần xác định **field nào**, **sensor nào** và **cửa sổ nào**. Đếm mọi dòng Flux không qua filter `_field` có thể vô tình nhân số mẫu lên bằng số fields.

---

## 9. Lỗi thiết kế thực tế liên quan đến danh tính point

### 9.1. Thiếu tag định danh cảm biến

Thiết bị A và B cùng gửi:

```text
temperature,site=hcm value=24.0 1704067200000000000
temperature,site=hcm value=29.0 1704067200000000000
```

Nếu cùng bucket/DB-RP và ghi tuần tự, hai dòng cùng point identity; **value=29.0** có thể thay **24.0**. Hệ thống đánh mất phân biệt hai thiết bị.

**Sửa schema:**

```text
temperature,site=hcm,sensor_id=A value=24.0 1704067200000000000
temperature,site=hcm,sensor_id=B value=29.0 1704067200000000000
```

Lúc này là **hai points** vì tag set khác.

### 9.2. Dùng field để phân biệt nguồn

```text
temperature,site=hcm sensor_id="A",value=24.0 1704067200000000000
temperature,site=hcm sensor_id="B",value=29.0 1704067200000000000
```

`sensor_id` là **field**, không thuộc point identity. Hai dòng vẫn bị coi là **cùng point**. Field `sensor_id` cuối cùng là `"B"`, `value` cuối cùng là 29.0; số liệu của A mất. Đây là lý do các khóa phân biệt nguồn quan sát nên đặt ở **tag set** nếu cardinality và nhu cầu truy vấn cho phép.

### 9.3. Đổi tên host mà quên cân nhắc lịch sử

```text
cpu,host=web01 usage_idle=92.0 1704067200000000000
cpu,host=web-01 usage_idle=91.0 1704067200000000000
```

Hai tag values khác nhau, là **hai points**. Đồ thị group theo host sẽ thấy hai host; đổi tag không phải thao tác rename một series lịch sử. Khi chuẩn hóa tag, cần có bảng ánh xạ danh tính hoặc kế hoạch backfill nếu muốn nhất quán báo cáo dài hạn.

### 9.4. Ghi nhiều sự kiện trong cùng giây

Một ứng dụng phát ba events lúc 12:00:00.101, 12:00:00.256 và 12:00:00.913, nhưng chuyển chúng thành timestamp `12:00:00` và dùng chung measurement/tags/field `event_count=1i`. Ba lần ghi **không tương đương** một counter bằng 3; với cùng point identity, giá trị `1i` có thể liên tục overwrite, cuối cùng vẫn là **1**.

Nếu mục tiêu là **đếm số sự kiện**, có hai hướng:

- Tổng hợp phía ứng dụng/collector thành một point `events_per_second=3i` cho một cửa sổ đã xác định và quy định chính sách cộng dồn khi có retries.
- Giữ từng sự kiện với timestamp có độ chính xác phù hợp và/hoặc lưu event log thích hợp; cân nhắc cardinality nếu định dùng event ID làm tag.

**Không coi cơ chế union/overwrite là phép cộng.** InfluxDB không tự tăng `event_count` khi bạn ghi `event_count=1i` vào cùng khóa.

### 9.5. Sai kiểu field khi ghi sửa

Ví dụ:

```text
sensor,device_id=s01 temperature_c=25.0 1704067200000000000
sensor,device_id=s01 temperature_c="hot" 1704067200000000000
```

Lần đầu `temperature_c` là float, lần sau là string. Với InfluxDB 1.x/2.x TSM, một field key thường phải giữ **cùng kiểu dữ liệu trong cùng shard**; lần ghi thứ hai có thể bị từ chối với lỗi *field type conflict*. Vì vậy, khi sửa giá trị của cùng field, giữ loại dữ liệu nhất quán; đừng dùng string `"n/a"` thay cho số, mà có thể thiết kế thêm field trạng thái hoặc thể hiện thiếu dữ liệu bằng quy ước đã chuẩn hóa.

### 9.6. Nhầm retry với phép cộng hoặc phép cập nhật giao dịch

Tình huống: Gateway gửi điểm, timeout, không biết server đã nhận hay chưa, rồi gửi lại. Gửi lại **cùng measurement, tags, timestamp và fields** có thể tránh tạo điểm mới riêng trong TSM, nhưng chưa đủ để cam kết *exactly once* đối với toàn bộ pipeline. Các hệ thống có thể lặp batch, sắp thứ tự khác hoặc ghi thay đổi field value. Cần cơ chế giám sát và kiểm soát **ngữ nghĩa idempotent của ứng dụng**.

---

## 10. Thực hành tư duy: Tự xác định danh tính và kết quả

Giả sử mọi dòng sau được ghi **tuần tự**, cùng bucket `lab` của InfluxDB 2.x; timestamp được hiểu là nanosecond:

```text
# A
iot,device_id=s01,site=hcm t=20.0 1704067200000000000

# B
iot,site=hcm,device_id=s01 h=65.0 1704067200000000000

# C
iot,device_id=s01,site=hcm t=21.0 1704067200000000000

# D
iot,device_id=s01,site=hn t=18.0 1704067200000000000

# E
iot,device_id=s01,site=hcm t=22.0 1704067201000000000

# F
iot,device_id=s02,site=hcm t=23.0 1704067200000000000

# G
iot,device_id=s02,site=hcm battery=80i 1704067200000000000
```

**Lưu ý:** Các dòng bắt đầu bằng `# A`, `# B` là nhãn giải thích trong bài, **không phải dữ liệu line protocol để gửi cho InfluxDB**; khi thử thực tế chỉ gửi các dòng bắt đầu bằng `iot,`.

### 10.1. Câu hỏi

1. Sau A, B, C, có bao nhiêu point và những field nào?
2. D có thay thế dữ liệu A không?
3. E có tạo point mới không?
4. F và G thuộc cùng point hay hai points?
5. Toàn bộ A–G tạo bao nhiêu point có danh tính khác nhau?
6. Nếu chuyển `device_id` thành field, kết quả sẽ thay đổi ra sao?
7. Nếu mọi timestamp bị cắt xuống **giây**, E có còn khác A không?

### 10.2. Đáp án có giải thích

| Dòng | Danh tính | Kết quả |
| --- | --- | --- |
| A | `iot + {s01,hcm} + T0` | Tạo point P1: `t=20.0` |
| B | Như A, tag order đảo | P1 thêm `h=65.0` |
| C | Như A | P1 sửa `t=21.0`; giữ `h=65.0` |
| D | `iot + {s01,hn} + T0` | Tạo P2 do tag `site` khác |
| E | `iot + {s01,hcm} + T1` | Tạo P3 do timestamp khác (T1 = T0 + 1 giây) |
| F | `iot + {s02,hcm} + T0` | Tạo P4 do tag `device_id` khác |
| G | Như F | P4 thêm `battery=80i` |

Tổng: **bốn points** (P1, P2, P3, P4). P1 có `t=21.0` và `h=65.0`; P4 có `t=23.0` và `battery=80i`.

Nếu `device_id` chuyển từ **tag** sang **field**, A và F (giả sử measurement, các tags còn lại và timestamp đều giống) có thể bị nhập thành một point; bản ghi từ hai thiết bị va chạm. Nếu làm tròn timestamp về **giây**, E chỉ còn cùng giây với A/B/C? Ở dữ liệu này **không**: E cách A đúng **một giây**, nên vẫn khác. Muốn minh họa *va chạm do làm tròn*, thay E thành T0 + 200 ms; khi cắt xuống giây, E mới đụng P1. Phân biệt trường hợp này giúp tránh kết luận “cứ giảm precision là mọi point gần nhau đều trùng”.

---

## 11. Checklist thiết kế trước khi đưa vào production

Đối với mỗi measurement cho metrics/cảm biến/sự kiện, hãy ghi lại quyết định:

| Câu hỏi | Quyết định minh họa | Vì sao quan trọng |
| --- | --- | --- |
| Measurement đại diện cho điều gì? | `sensor_reading` | Tránh trộn quan sát khác nghĩa |
| Những tag nào phân biệt nguồn? | `sensor_id`, `site` | Tránh va chạm giữa thiết bị |
| Tag nào quá nhiều giá trị? | `request_id`, `event_uuid` | Cảnh giác series cardinality trên TSM 1.x/2.x |
| Fields đo gì và kiểu gì? | `temp_c` float, `battery_pct` integer | Dữ liệu tính toán được và không vướng field type |
| Timestamp lấy ở đâu? | Từ cảm biến, UTC | Giữ được thời điểm quan sát khi gửi bù |
| Precision nào đủ? | Millisecond hoặc nanosecond khi cần | Tránh hợp nhất các quan sát trong cùng giây |
| Nơi lưu cố định nào? | 1.x DB/RP; 2.x org/bucket | Nhận diện đúng phạm vi point |
| Retry có thay nội dung field không? | Retry giữ measurement/tags/time/field | Giảm ghi trùng không chủ đích |
| Cần giữ lịch sử sửa không? | Nếu có, lưu version/event ở nơi phù hợp | Point overwrite không phải audit log |
| Query đếm gì? | Points, field samples hay events? | Tránh đếm nhầm kết quả Flux |
| Giữ dữ liệu bao lâu? | Retention thô 30 ngày, tổng hợp lâu hơn | Retention không quyết định point identity |
| Alert chạy theo trường nào? | `temp_c`, ít nhất N mẫu/5 phút | Tránh tính thiếu mẫu hoặc nhân nhiều fields |

**Khi thấy dữ liệu “biến mất”, hãy kiểm tra theo thứ tự:** đúng database/RP hoặc bucket chưa → measurement/tags có bị thay đổi không → timestamp có sai precision/timezone không → nhiều nguồn có dùng chung point identity không → kiểu field có bị từ chối ghi không → retention có xóa dữ liệu cũ chưa → query Flux có đang tách một point thành nhiều hàng theo `_field` không.

### Điều cần nhớ

Đối với **InfluxDB 1.x và 2.x**, *point identity* là **measurement + tag set + timestamp, trong đúng không gian lưu trữ**. Các fields cùng thuộc một point sẽ **hợp nhất**, còn field key trùng có thể **bị ghi đè** bởi giá trị mới. Tag order không tạo danh tính mới; khác tag hoặc khác timestamp thì có. Dữ liệu metrics, cảm biến và sự kiện chỉ chính xác khi mô hình hóa đúng **nguồn**, **thời gian đo**, **field type** và **chiến lược retry**.

## Tài liệu tham khảo chính thức

Các trang dưới đây áp dụng cho **InfluxDB 1.x/2.x**; luôn chọn tài liệu khớp chính xác phiên bản triển khai trước khi thực hành.

1. [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — định danh point, duplicate points, quy tắc field-set union, kiểu dữ liệu.
2. [InfluxDB 1.x — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — point, measurement, tag set, field set, series, retention policy.
3. [InfluxDB 1.x — InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/) — truy vấn measurement, tag và thời gian.
4. [InfluxDB 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — measurement, tags, fields, timestamp và xử lý duplicate points.
5. [InfluxDB 2.x — Design your schema](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — tag/field, high-cardinality và lựa chọn schema.
6. [InfluxDB 2.x — Write data](https://docs.influxdata.com/influxdb/v2/write-data/) — API write, bucket và timestamp precision.
7. [InfluxDB 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — `range`, `filter`, `_field`, `_value`.
8. [Flux — pivot()](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/) — chuyển dữ liệu field-value từ nhiều hàng sang cột.
9. [InfluxDB 2.x — Buckets](https://docs.influxdata.com/influxdb/v2/admin/buckets/) — retention và phạm vi bucket.
