# Quy tắc dấu phân cách, khoảng trắng và kết thúc dòng

> **Chương:** Line Protocol · **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học tập trung vào **cú pháp theo từng ký tự/byte của InfluxDB Line Protocol** để ghi metrics, dữ liệu cảm biến và sự kiện. Lab có thể chạy với **InfluxDB OSS 1.8.x**, CLI `influx` v1 và HTTP `POST /write` v1. Cú pháp line protocol được chia sẻ giữa nhiều thế hệ InfluxDB, nhưng điểm đích ghi, xác thực, giới hạn kiểu dữ liệu và API truy vấn **khác nhau** giữa InfluxDB 1.x, 2.x và 3.x.

## 1. Vì sao một khoảng trắng có thể làm mất dữ liệu?

Hãy xét hai chuỗi rất giống nhau:

```text
weather,device=t-01,site=hcm temperature_c=28.5,online=true 1735689600000000000
weather,device=t-01,site=hcm,temperature_c=28.5,online=true 1735689600000000000
```

Dòng đầu hợp lệ: phần `weather,device=t-01,site=hcm` là **measurement + tag set**; dấu cách tiếp theo mở **field set**. Dòng thứ hai thiếu dấu cách trước `temperature_c`, khiến parser tiếp tục xem nó là **tag**, đến hết dòng vẫn không tìm được field set hợp lệ. Một dấu phẩy thay cho dấu cách có thể làm HTTP write bị từ chối.

Một lỗi khác:

```text
weather,device=t-01 temperature_c=28.5,note="air cool, fan on" 1735689600000000000
weather,device=t-01 temperature_c=28.5,note=air cool, fan on 1735689600000000000
```

Dòng đầu lưu `note` dạng **string** có dấu cách và dấu phẩy bên trong nháy kép. Dòng sau thiếu nháy kép của string field: dấu cách bên trong `air cool` bị hiểu theo cấu trúc của line protocol, không còn là một giá trị văn bản duy nhất.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc một point và chỉ ra chính xác **dấu phẩy**, **dấu bằng**, **dấu cách** nào mang ý nghĩa cấu trúc.
2. Viết và kiểm tra escaping cho measurement, tag key/value, field key và string field value.
3. Phân biệt dấu cách thực, dấu cách đã escape, dấu cách **bên trong** string và dấu xuống dòng **LF** (`\n`, byte `0x0A`).
4. Tạo payload nhiều point với ký tự kết thúc dòng chính xác trên Linux/macOS và Windows; biết vì sao `CRLF` (`\r\n`) gây lỗi parser.
5. Gửi dữ liệu bằng HTTP API v1, đọc lại bằng InfluxQL và phân tích lỗi `unable to parse` / `bad timestamp` / ghi sai schema.

## 2. Cú pháp một dòng: bốn thành phần và ba lớp dấu phân cách

### 2.1. Công thức chuẩn

```text
<measurement>[,<tag_key>=<tag_value>[,<tag_key>=<tag_value>...]] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Trong đó:

| Thành phần | Bắt buộc? | Vai trò |
|---|---|---|
| `measurement` | Có | Tên loại phép đo/measurement; InfluxDB 3 thường gọi đối tượng tương ứng là *table* |
| `tag set` | Không | Các cặp thuộc tính chuỗi thường dùng để lọc và nhóm series |
| `field set` | **Có, ít nhất một field** | Các giá trị đo: float, integer, boolean hoặc string trong InfluxDB 1.x |
| `timestamp` | Không | Unix timestamp; mặc định là **nanoseconds** nếu không chỉ định precision khác cho API v1; khi không gửi thì server gán thời điểm nhận |

Một dòng đại diện cho **một point**, có thể chứa nhiều field. Không gửi mỗi field thành một dòng mới nếu chúng thuộc cùng measurement, tag set và timestamp.

Ví dụ:

```text
cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true 1735689600000000000
```

Giải phẫu phần dữ liệu:

```text
cpu,host=edge-01,region=hcm usage_user=18.5,usage_idle=81.5,online=true 1735689600000000000
│  │            │          │           │               │           │
│  └─ tag set: 2 cặp ───────┘           └── field set: 3 cặp ───────┘
└─ measurement
                            ↑                                       ↑
                  SPACE #1: mở field set                   SPACE #2: mở timestamp
```

Trong ví dụ, `usage_user=18.5` là float, `online=true` là boolean, `host=edge-01` là tag string; `1735689600000000000` biểu thị `2025-01-01T00:00:00Z`. Đây là timestamp lịch sử để đối chiếu chính xác, không phải dữ liệu thời gian thực hiện tại.

### 2.2. Bảng ký tự điều khiển cú pháp

| Ký tự | Mã byte ASCII/UTF-8 | Công dụng **khi không được escape và nằm ngoài string đã quote** |
|---|---|---|
| Dấu phẩy `,` | `0x2C` | Phân tách measurement với tag đầu tiên, giữa các tag, giữa các field |
| Dấu bằng `=` | `0x3D` | Phân tách **key=value** trong từng cặp tag/field |
| Dấu cách ` ` | `0x20` | Phân tách measurement+tags → fields; fields → timestamp |
| Dấu gạch chéo ngược `\` | `0x5C` | Escape ký tự đặc biệt ở một số vị trí |
| Nháy kép `"` | `0x22` | Bao field value **string**; có thể chứa dấu cách/dấu phẩy trong string |
| Xuống dòng LF `\n` | `0x0A` | Kết thúc **một point**, bắt đầu point tiếp theo |
| Carriage return `\r` | `0x0D` | **Không** phải dấu kết thúc chuẩn mà InfluxDB line protocol v1 yêu cầu |

Để đọc bằng mắt, hãy đánh dấu **dấu cách phân đoạn đầu tiên** (bên ngoài các đoạn đã escape/quote), sau đó tìm dấu cách phân tách timestamp. Mọi thứ trước SPACE #1 chứa measurement và tags; ở giữa hai SPACE là field set; cuối cùng là timestamp nếu có.

```mermaid
flowchart LR
    A["Measurement"] -->|"dấu phẩy (nếu có tags)"| B["Tag key=value,tag key=value"]
    B -->|"SPACE #1"| C["Field key=value,field key=value"]
    C -->|"SPACE #2 nếu có"| D["Unix timestamp"]
    D -->|"LF 0x0A"| E["Point tiếp theo"]
```

Sơ đồ mô tả trường hợp có tags và timestamp. Nếu **không có tags**, dùng `measurement FIELD_SET`: **SPACE #1 vẫn bắt buộc**. Nếu **không có timestamp**, kết thúc sau field set rồi gửi LF nếu còn point khác.

## 3. Dấu phẩy và dấu bằng: chỉ phân tách trong đúng vùng

### 3.1. Dấu phẩy giữa measurement và tags

Đúng:

```text
weather,site=hcm,device=t-01 temperature_c=28.5 1735689600000000000
```

Sai:

```text
weather, site=hcm,device=t-01 temperature_c=28.5 1735689600000000000
weather ,site=hcm,device=t-01 temperature_c=28.5 1735689600000000000
weather,site=hcm ,device=t-01 temperature_c=28.5 1735689600000000000
```

Các dấu cách thừa làm thay đổi vị trí ranh giới mà parser đọc. Cần viết liên tục `weather,site=hcm,device=t-01`; đừng thêm dấu cách để “dễ nhìn” ở gần dấu phẩy. Nếu muốn đưa dấu cách **vào chính tên** measurement hoặc tag, phải escape nó như mục 4.

### 3.2. Dấu bằng và dấu phẩy trong cặp tag

```text
network,device=router-01,interface=eth0,region=hcm bytes_recv=9000i 1735689600000000000
```

- `device=router-01`: một cặp tag; không dùng `device = router-01`.
- `,interface=eth0`: dấu phẩy báo bắt đầu tag kế tiếp.
- Tất cả tag value là **chuỗi**, kể cả `rack=12`.
- Nên sắp xếp các tag theo **tag key** nhất quán để thuận lợi cho việc nén/index; tài liệu InfluxDB khuyến nghị thứ tự byte theo `Go bytes.Compare`. Đây là khuyến nghị hiệu năng, không phải dấu phân cách mới.

Ví dụ sai khi dùng dấu chấm phẩy hoặc hai dấu phẩy thay cho cú pháp:

```text
network,device=router-01;interface=eth0 bytes_recv=9000i 1735689600000000000
network,device=router-01,,interface=eth0 bytes_recv=9000i 1735689600000000000
```

Đừng đưa các dòng này vào môi trường sản xuất để “thử”. Dấu `;` **không** phân tách hai tag; nếu parser chấp nhận, nó có thể trở thành một phần tag value và cho ra dữ liệu khác dự kiến. Dấu phẩy liên tiếp tạo thành phần rỗng nên có thể báo lỗi parse.

### 3.3. Các field nằm sau dấu cách đầu tiên

Đúng:

```text
node,host=edge-01 cpu_pct=55.2,mem_used=2147483648i,healthy=true
```

Sai:

```text
node,host=edge-01,cpu_pct=55.2 mem_used=2147483648i,healthy=true
node,host=edge-01 cpu_pct=55.2, mem_used=2147483648i,healthy=true
node,host=edge-01 cpu_pct =55.2,mem_used=2147483648i,healthy=true
```

Ở dòng sai thứ nhất, `cpu_pct` nằm trong **tag set**, còn `mem_used` trở thành field đầu; đây đặc biệt nguy hiểm vì một payload có thể **vẫn parse được nhưng sai schema**. Ở hai dòng tiếp theo, dấu cách giữa dấu phẩy và field hoặc quanh dấu bằng gây sai cách tách field/timestamp.

**Mấu chốt:** Parser không biết `cpu_pct` “đáng ra” là field. Bạn phải đặt **dấu cách đúng vị trí** để nó nằm trong field set, đồng thời xác minh kết quả bằng `SHOW TAG KEYS` và `SHOW FIELD KEYS`.

## 4. Escape ký tự đặc biệt: giữ dữ liệu, không phá cấu trúc

### 4.1. Bảng quy tắc escape

InfluxDB line protocol dùng dấu gạch chéo ngược `\` để escape một số ký tự **trong chính tên hoặc giá trị**:

| Vị trí | Cần escape | Ví dụ nguồn | Cách mã hóa trong line protocol |
|---|---|---|---|
| **Measurement** | Dấu cách ` `, dấu phẩy `,` | `room temp` | `room\ temp` |
| Measurement | Dấu phẩy | `cpu,user` | `cpu\,user` |
| **Tag key** | Dấu cách, dấu phẩy, dấu bằng | `sensor id` | `sensor\ id` |
| **Tag value** | Dấu cách, dấu phẩy, dấu bằng | `north,west` | `north\,west` |
| Tag value | Dấu bằng | `mode=auto` | `mode\=auto` |
| **Field key** | Dấu cách, dấu phẩy, dấu bằng | `temp c` | `temp\ c` |
| **String field value** | Nháy kép `"` và gạch chéo ngược khi cần | `A "hot" day` | `"A \"hot\" day"` |
| **Timestamp** | Không áp dụng escaping | `1735689600000000000` | Viết số nguyên không quote |

Ví dụ có nhiều ký tự cần escape, vẫn là **một point**:

```text
room\ temp,device=t-01\,east,zone=hall\ A temp\ c=29.1,note="A \"hot\" day, fan=on" 1735689600000000000
```

Đọc được thành:

- Measurement: `room temp`.
- Tags: `device = t-01,east`; `zone = hall A`.
- Fields: `temp c = 29.1` (float), `note = A "hot" day, fan=on` (string).
- Timestamp: `2025-01-01T00:00:00Z`.

**Đừng escape tùy tiện mọi dấu phẩy.** Dấu phẩy giữa hai tag hoặc hai field **phải giữ nguyên** để parser nhận ra ranh giới. Chỉ `\,` khi dấu phẩy là **nội dung thật** của measurement, tag key/value hoặc field key.

### 4.2. Nháy kép dùng đúng chỗ

| Line protocol | Kết quả |
|---|---|
| `event,site=hcm message="sensor reconnected"` | Đúng: `message` là string có dấu cách |
| `event,site=hcm message="fan,on=true"` | Đúng: dấu phẩy và bằng là nội dung của string |
| `event,site=hcm message="user said \"ok\""` | Đúng: nháy kép bên trong string được escape |
| `event,site=hcm message='sensor reconnected'` | Sai: **nháy đơn không phải cú pháp quote string field value** |
| `event,site=hcm message=sensor reconnected` | Sai: string không quote và có space |
| `event,site="hcm" message="ok"` | Không nên: nháy kép của **tag value** trở thành một phần giá trị, dễ gây sai dữ liệu |
| `"event",site=hcm message="ok"` | Không nên: nháy kép quanh **measurement** trở thành một phần tên measurement |

Đặc biệt, **InfluxQL truy vấn** dùng quy tắc quote khác: dấu nháy kép bao **identifier** (ví dụ `"room temp"`), nháy đơn bao **giá trị string trong `WHERE`** (ví dụ `"site" = 'hcm'`). Không sao chép cách quote query sang line protocol; mỗi ngôn ngữ có vai trò riêng.

### 4.3. Escape có hiệu lực theo vị trí

Cùng ký tự `,`:

```text
metric,site=hcm,device=t-01 value=1.0
metric,site=hcm\,central,device=t-01 value=1.0
metric,site=hcm,device=t-01 note="hcm, central"
```

- Dòng 1: dấu phẩy giữa `site` và `device` là **phân cách tag**.
- Dòng 2: `\,` nằm trong tag value, nên `site` là `hcm,central`.
- Dòng 3: dấu phẩy nằm trong **string field đã quote**, không phải dấu phân cách field.

Tương tự, dấu cách trong `"fan is on"` được giữ nguyên; dấu cách trong tag `zone=hall\ A` được escape; dấu cách giữa `device=t-01` và `note=...` không được escape vì đó là ranh giới cần thiết.

### 4.4. Backslash liên tiếp

Backslash có thể vừa là ký tự thực vừa là ký tự escape. Các bản tài liệu line protocol có quy tắc xử lý **chuỗi backslash liên tiếp**, trong đó hai backslash có thể được diễn giải thành một backslash thực. Khi cần lưu văn bản chứa Windows path, dấu `\` hoặc chuỗi escape từ JSON, nên để **SDK/serializer** mã hóa theo đúng API/bản InfluxDB đang sử dụng, sau đó kiểm tra readback.

Ví dụ string field muốn chứa một nháy kép:

```text
audit,service=checkout note="received \"OK\"" 1735689600000000000
```

Không viết `note="received "OK""`: dấu nháy trong `OK` làm chuỗi bị đóng sớm. Nếu payload thực tế chứa dấu xuống dòng, không thể chỉ thêm nháy kép rồi chèn byte LF vào giữa string (xem mục 5).

## 5. Dấu cách: khi nào bắt buộc, khi nào là dữ liệu?

### 5.1. Hai ranh giới duy nhất ở mức cấu trúc point

Ba dạng phổ biến:

```text
# Có tags, có timestamp: hai dấu cách phân đoạn.
weather,site=hcm temperature_c=29.0 1735689600000000000

# Không có tags, có timestamp: vẫn phải có hai ranh giới.
weather temperature_c=29.0 1735689600000000000

# Có tags, không có timestamp: chỉ cần ranh giới thứ nhất.
weather,site=hcm temperature_c=29.0
```

Nếu không gửi timestamp, InfluxDB 1.x lấy **thời điểm nhận trên server** theo độ chính xác của hệ thống. Điều này phù hợp metrics “thu thập ngay”, nhưng sự kiện đến muộn cần truyền **event time** từ nguồn; không đánh đồng event time với ingest time.

### 5.2. Không dùng khoảng trắng để căn cột

Ví dụ nguy hiểm:

```text
weather,site=hcm    temperature_c=29.0    1735689600000000000
weather,site=hcm temperature_c=29.0 1735689600000000000
```

Dòng thứ hai là mẫu nên dùng. Dòng thứ nhất chèn nhiều dấu cách liên tiếp quanh các ranh giới; đừng dựa vào việc một bản parser có thể chấp nhận hoặc bỏ qua một số khoảng trắng. Với dữ liệu đưa vào production, hãy **mã hóa nhất quán bằng một dấu cách ASCII không escape ở mỗi ranh giới**.

Không dùng tab `\t` để thay thế dấu cách cấu trúc khi chuẩn hóa line protocol. Đừng tự động chạy công cụ **pretty print** hoặc formatter chèn khoảng trắng quanh dấu phẩy/dấu bằng: formatter kiểu CSV hoặc JSON có thể phá line protocol.

### 5.3. String có dấu cách không làm xuất hiện ranh giới mới

```text
events,service=checkout message="payment pending, retry in 10 seconds",ok=false 1735689600000000000
```

Ở đây các dấu cách trong `"payment pending, retry in 10 seconds"` thuộc **field value string**, không mở timestamp. Dấu phẩy trước `ok=false` là **phân cách field** vì nó nằm **ngoài** chuỗi đã quote.

Một lợi ích của parser/SDK đúng là quản lý được trạng thái “đang ở trong string hay ngoài string”, “ký tự này đã escape chưa”. Không được dùng `split(' ')` hoặc `split(',')` một cách mù quáng để phân tích line protocol do người dùng/agent gửi.

## 6. Kết thúc dòng: LF mới kết thúc một point

### 6.1. Một payload HTTP có thể chứa nhiều dòng

HTTP `POST /write` của InfluxDB 1.x nhận **nội dung text line protocol** trong request body. Một dòng tương ứng một point; các dòng được phân cách bởi **line feed**, ký tự `\n`, byte `0x0A`:

```text
weather,site=hcm temperature_c=29.0 1735689600000000000
weather,site=hcm temperature_c=29.5 1735689660000000000
weather,site=hcm temperature_c=28.7 1735689720000000000
```

Trong block trên, ba dòng có ba timestamp khác nhau, nên có **ba point**. Dấu cách ở cuối một dòng **không** có tác dụng nối tiếp point ở dòng dưới; parser chấm dứt một point khi thấy LF.

Một payload chứa ba point như trên **không phải** “một point có ba trường” và cũng không phải ba câu lệnh SQL. Đừng phân tách nhiều point bằng `;`, dấu phẩy, CR đơn lẻ, ký tự literal `\` + `n` hoặc bằng các dấu cách dài.

### 6.2. Phân biệt các byte rất dễ nhầm

| Biểu diễn khi nhìn văn bản | Byte thực tế | Diễn giải đúng |
|---|---|---|
| `\n` là **LF thật** | `0A` | Ranh giới giữa hai point |
| `\r\n` của tệp kiểu Windows | `0D 0A` | Không phải dạng kết thúc dòng chuẩn được tài liệu 1.x bảo đảm; dễ gặp `bad timestamp`/`unable to parse` |
| Hai ký tự hiển thị `\n` trong chuỗi | `5C 6E` | Dấu backslash và chữ `n`; **không** tự trở thành byte LF |
| Một dấu cách cuối dòng | `20` | Không kết thúc point; có thể làm parser nhầm phần timestamp |
| Không có LF cuối **file** | Không có byte kết thúc ở cuối | Không nên coi là quy tắc lỗi mặc định cho mọi bản; khuyến nghị có LF cuối file để nối batch an toàn |
| LF **bên trong** tag/field value | `0A` | **Không được hỗ trợ**; parser xem đây là ranh giới point |

Tài liệu FAQ chính thức InfluxDB 1.x lưu ý **LF `0x0A`** là ký tự kết thúc dòng mà API dựa vào; tệp dùng newline khác có thể lỗi `bad timestamp` hoặc `unable to parse`. Đây là khác biệt thực tế giữa môi trường Linux/macOS và tệp CRLF được tạo mặc định bởi một số trình soạn thảo trên Windows.

**Quy tắc tệp:** Đối với payload nhiều point, chủ động tạo file **UTF-8 không BOM, kết thúc mỗi point bằng LF**. Byte LF ở cuối file là khuyến nghị để thao tác nối/stream đơn giản; không khẳng định mọi request không có LF cuối file đều sai. Tránh dòng trống trong batch và giữ comment ở dòng riêng.

### 6.3. Xuống dòng trong event message

Sự kiện người dùng nhập:

```text
Thiết bị mất kết nối
Thử lại sau 30 giây
```

Nếu đặt byte xuống dòng thật vào trong field:

```text
event,site=hcm message="Thiết bị mất kết nối
Thử lại sau 30 giây" 1735689600000000000
```

**Không hợp lệ:** parser sẽ đọc thành hai dòng riêng, không phải một string field nhiều dòng. Không có cách “bao nháy kép qua nhiều dòng” như CSV để thay đổi quy tắc này.

Giải pháp: chuẩn hóa ở **producer** trước khi encode, ví dụ thay LF/CR bằng dấu cách, hoặc mã hóa message thành chuỗi một dòng theo quy ước ứng dụng; khi cần giữ log đa dòng nguyên trạng, lưu ở kho log/document rồi ghi một event với `trace_id`/`log_ref` để liên kết. Hãy kiểm thử quy ước encode/decode đầu cuối; không giả định line protocol tự giải mã `\n` kiểu JSON thành newline.

### 6.4. Comment và dòng trống

Tài liệu line protocol có quy tắc: nếu **`#` ở đầu dòng**, đó là comment và phần sau đến LF bị bỏ qua. Ví dụ minh họa:

```text
# Các mẫu đo nhiệt độ từ cảm biến thử nghiệm
weather,site=hcm temperature_c=29.0 1735689600000000000
```

Trong lab, giữ comment **đầu dòng** và tránh dùng `#` như “inline comment” sau timestamp:

```text
weather,site=hcm temperature_c=29.0 1735689600000000000 # 2025-01-01
```

Dòng thứ hai không phải cú pháp comment inline được tài liệu hỗ trợ: phần sau timestamp có thể gây lỗi `bad timestamp`. Nếu sinh payload tự động, tốt nhất để body chỉ chứa line protocol point; tách comment, thông tin xử lý và metadata của pipeline vào log riêng. Tránh gửi dòng trống hoặc dòng có toàn khoảng trắng để giảm khác biệt xử lý giữa parser/phiên bản.

## 7. Timestamp và precision: dấu cách thứ hai dẫn tới một số nguyên

Trong InfluxDB OSS 1.x, timestamp trong line protocol là **số nguyên Unix time**, mặc định được diễn giải theo **nanoseconds** khi gọi `/write` mà không có `precision`. Timestamp **không** bao nháy kép và không có đơn vị viết nối ở cuối:

```text
# Hợp lệ nếu API v1 dùng precision mặc định ns:
sensor,device=t-01 temperature_c=29.0 1735689600000000000

# Cùng thời điểm, chỉ hợp lệ nếu HTTP API truyền precision=s:
sensor,device=t-01 temperature_c=29.0 1735689600
```

Trên InfluxDB 1.x, viết `1735689600` nhưng **quên** tham số `precision=s` thường làm point rơi gần epoch 1970 (hoặc bị RP từ chối), dù field đúng. Đây là lỗi precision, không phải lỗi dấu phẩy hay escaping.

| Dữ liệu timestamp | Precision query string | Ý nghĩa |
|---|---|---|
| `1735689600` | `precision=s` | 2025-01-01 00:00:00 UTC |
| `1735689600000` | `precision=ms` | Cùng thời điểm |
| `1735689600000000` | `precision=u` | Cùng thời điểm (microseconds trong API v1) |
| `1735689600000000000` | `precision=ns` hoặc bỏ `precision` | Cùng thời điểm |

Giữ đồng hồ producer đồng bộ NTP. Với cảm biến phát lại dữ liệu offline, truyền **timestamp lúc đo hoặc xảy ra sự kiện**; đừng dùng ingest time nếu cần giữ thứ tự lịch sử chính xác. Nếu timestamp quá cũ so với RP, điểm có thể bị loại khỏi vùng được giữ, dù cú pháp line protocol hoàn toàn hợp lệ.

## 8. Lab thực hành: nhìn được chính xác từng dấu phân cách

**Điều kiện:** InfluxDB OSS 1.8.x trên máy thử nghiệm tại `http://localhost:8086`; có CLI `influx` v1 và `curl`. Các lệnh shell dùng **Bash Linux/macOS** trừ khi có nhãn PowerShell. Ví dụ dùng timestamp **cố định trong năm 2025**, vì vậy sẽ tạo RP **`DURATION INF`** để dữ liệu lịch sử không hết hạn khi chạy bài vào ngày sau đó. Chỉ làm trên instance lab, không sử dụng database sản xuất.

### 8.1. Tạo database và RP phù hợp

Trong shell, khởi động CLI:

```bash
influx -precision rfc3339
```

Trong dấu nhắc `>` của CLI v1, chạy **từng câu lệnh**:

```sql
CREATE DATABASE "lp_delim_lab"
USE "lp_delim_lab"
CREATE RETENTION POLICY "lab_infinite" ON "lp_delim_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "lp_delim_lab"
```

RP `lab_infinite` có `default=true` và không giới hạn thời gian lưu; database có thể còn `autogen` do server tạo, nhưng bài chỉ ghi vào RP `lab_infinite`. `DURATION INF` là cú pháp RP của 1.x, **không** phải khai báo retention cho InfluxDB 2.x/3.x.

### 8.2. Tạo file ba dòng bằng Bash với LF chắc chắn

Trong **shell Bash**, dùng `printf` thay vì dán văn bản từ trình soạn thảo có thể tạo CRLF:

```bash
printf '%s\n' \
  'weather,device=t-01,site=hcm temperature_c=28.5,online=true,note="warm, fan=on" 1735689600000000000' \
  'weather,device=t-01,site=hcm temperature_c=29.1,online=true,note="stable now" 1735689660000000000' \
  'room\ temp,device=t-02\,east temp\ c=30.2,note="A \"hot\" day" 1735689720000000000' \
  > points.lp
```

Giải thích:

1. `printf '%s\n'` in từng tham số chuỗi kèm **một byte LF** ở cuối, nên cả ba point được phân cách đúng.
2. Dấu nháy đơn **bọc tham số Bash**, giúp giữ nguyên nháy kép bên trong field string và các dấu backslash. Dấu nháy đơn đó **không được gửi** vào line protocol; `curl --data-binary` đọc bytes trong file.
3. Dòng 1 và 2 là measurement `weather`; dòng 3 là measurement `room temp`, tag `device=t-02,east` và field `temp c`.
4. File có timestamp nanoseconds 2025 và kết thúc bằng LF nên lặp lại lab được bất kỳ lúc nào với RP vô hạn.

Xem từng byte của cuối file:

```bash
tail -c 1 points.lp | od -An -tx1
```

Kết quả mong đợi là `0a`. Để xem byte của cả payload:

```bash
od -An -tx1 -v points.lp
```

Dấu cách phân đoạn hiện `20`, dấu phẩy là `2c`, dấu bằng là `3d`, backslash là `5c`, nháy kép là `22` và LF là `0a`. Đọc bytes giúp phân biệt LF thật với hai ký tự `5c 6e` (`\` và `n`) khi debug.

### 8.3. Gửi file nguyên vẹn bằng HTTP API v1

```bash
curl -i -XPOST \
  'http://localhost:8086/write?db=lp_delim_lab&rp=lab_infinite&precision=ns' \
  --data-binary @points.lp
```

Phản hồi **thành công** của `/write` v1 thường là **HTTP 204 No Content**. `--data-binary @points.lp` là lựa chọn quan trọng: nó gửi nội dung file **không tự bỏ dấu xuống dòng**. Tránh đổi sang `curl -d @points.lp` chỉ vì thấy ngắn hơn: với một số cách dùng `--data`/`-d`, curl loại bỏ carriage return/newline từ file, khiến nhiều point có thể bị nối hỏng.

Nếu endpoint bật authentication, dùng phương thức xác thực đúng với InfluxDB 1.x đang chạy và không lưu password thật trong file bài học. Nếu server chạy trên máy khác, thay URL bằng endpoint lab đã được cấp quyền; tránh gửi token/password qua HTTP không có TLS ra mạng ngoài.

### 8.4. Đọc lại measurement, tag và field để xác minh

Trong InfluxDB CLI sau khi đã `USE "lp_delim_lab"`:

```sql
SHOW MEASUREMENTS
SHOW TAG KEYS FROM "weather"
SHOW FIELD KEYS FROM "weather"
SELECT "temperature_c", "online", "note" FROM "lab_infinite"."weather" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:03:00Z' ORDER BY time ASC
SELECT "temp c", "note" FROM "lab_infinite"."room temp" WHERE "device" = 't-02,east' AND time >= '2025-01-01T00:02:00Z' AND time < '2025-01-01T00:03:00Z'
```

Kết quả kỳ vọng:

- Hai point trong `weather`: 28.5 và 29.1 °C, `online=true`, `note` lần lượt `warm, fan=on` và `stable now`.
- Một point thuộc measurement `room temp`, device `t-02,east`, field `temp c=30.2`, `note=A "hot" day`.
- `SHOW MEASUREMENTS` thấy hai measurement `weather` và `room temp`. Trong InfluxQL, **double quote identifier** có dấu cách là `"room temp"` và field `"temp c"`; còn `WHERE "device" = 't-02,east'` dùng nháy đơn cho giá trị tag.

Vì ta dùng timestamp cố định, truy vấn `WHERE time >= now() - 1h` ở thời điểm hiện tại **không** thấy những điểm lab, dù write hoàn toàn thành công. Dùng khoảng lịch sử trong ví dụ thay vì chỉ tìm dữ liệu “gần đây”.

### 8.5. Kiểm tra trên Windows: tránh BOM và CRLF

Trong **Windows PowerShell**, có thể sinh file UTF-8 **không BOM** và dùng `\n` thật bằng mã sau:

```powershell
$lines = @(
  'weather,device=win-01,site=hcm temperature_c=27.2 1735689780000000000',
  'weather,device=win-01,site=hcm temperature_c=27.8 1735689840000000000'
)
$body = ($lines -join "`n") + "`n"
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText("points-windows.lp", $body, $utf8NoBom)
```

Trong **source code PowerShell**, chuỗi `"`n"` (backtick rồi chữ `n`) là ký tự **LF thật**; còn chuỗi `"\n"` với backslash thì **không phải** LF. Cần nhớ cú pháp escape của **ngôn ngữ tạo payload** có thể khác với escape của **line protocol**.

Kiểm tra bytes và gửi bằng `curl.exe` trên Windows (tránh alias `curl` của Windows PowerShell 5.1):

```powershell
$fileBytes = [System.IO.File]::ReadAllBytes("points-windows.lp")
$fileBytes[-1].ToString("X2")
curl.exe -i -X POST "http://localhost:8086/write?db=lp_delim_lab&rp=lab_infinite&precision=ns" --data-binary "@points-windows.lp"
```

Byte cuối mong đợi là `0A`. Không dựa vào việc `Get-Content` hiển thị đúng số dòng: công cụ đọc text có thể **che mất khác biệt CRLF và LF**, hoặc encoding BOM. Trên PowerShell 5.1, ghi text bằng lệnh mặc định có thể sinh BOM/encoding ngoài mong đợi; chọn encoding tường minh như ví dụ giúp kết quả tái lập.

Nếu nhận một file CRLF từ công cụ khác, trên Linux/macOS có thể tạo bản sao chỉ bỏ `CR` ở **cuối từng dòng**:

```bash
sed 's/\r$//' input-crlf.lp > output-lf.lp
```

Giữ file gốc để so sánh và xác minh bytes `0a` trước khi gửi. Không xóa mọi ký tự `\r` trong toàn bộ payload một cách mù quáng nếu dữ liệu thực tế cần xử lý ở mức ứng dụng.

## 9. Bảng chẩn đoán: cùng dữ liệu nhưng khác dấu

| Payload hoặc hiện tượng | Kết quả/nguồn gốc có thể | Cách sửa |
|---|---|---|
| `cpu,host=edge-01 usage=30.0` | **Đúng**: tag `host`, field `usage`, không timestamp | Có thể viết nếu server dùng thời điểm nhận |
| `cpu,host=edge-01,usage=30.0` | Thiếu **field set**; `usage` thành tag | Đổi dấu phẩy trước `usage` thành dấu cách |
| `cpu,host=edge-01 usage=30.0,status="ok"` | **Đúng**: hai field, string có quote | Giữ dấu phẩy không có space |
| `cpu,host=edge-01 usage=30.0, status="ok"` | Space sau dấu phẩy làm field set bị tách sai | Xóa space sau dấu phẩy |
| `cpu,host=edge-01 usage =30.0` | Space quanh dấu bằng làm field key/value không còn liền nhau | Dùng `usage=30.0` |
| `cpu,host="edge-01" usage=30.0` | Tag value có thể chứa dấu nháy kép **thật** | Dùng `host=edge-01` |
| `cpu,host=edge-01 message="disk, cpu=ok"` | **Đúng**: dấu phẩy/bằng nằm trong string field | Giữ quote |
| `cpu,host=edge-01 message='disk ok'` | Nháy đơn **không** quote string field | Dùng `message="disk ok"` |
| `cpu,host=edge-01 usage=30.0 "1735689600000000000"` | Quote timestamp → `bad timestamp` | Dùng số nguyên không nháy |
| `cpu,host=edge-01 usage=30.0 1735689600` | Với `precision=ns` mặc định: timestamp gần 1970 | Truyền `precision=s` nếu đơn vị giây |
| API nhận file kết thúc `0d 0a` | CRLF có thể gây `bad timestamp`/`unable to parse` | Chuẩn hóa về LF `0a` |
| File có chữ `\n` giữa các point | Chỉ là hai byte `5c 6e`, không phải ranh giới | Tạo byte LF thực |
| Event message có newline thật trong quote | LF vẫn cắt point, không phải chuỗi nhiều dòng | Encode thông điệp một dòng trước khi ghi |
| HTTP 204 nhưng query rỗng | Sai database/RP, khoảng thời gian, precision hoặc query | Kiểm tra `db/rp`, timestamp UTC, `SHOW MEASUREMENTS` |
| HTTP báo `partial write` | Có thể một số point đã ghi và một số bị từ chối | Đọc body lỗi, phân tách các dòng sai, không retry cả batch vô hạn |
| Query thấy tag `temperature_c` thay vì field | Đặt dấu phẩy thay cho SPACE #1 | Sửa encoder, kiểm tra `SHOW FIELD KEYS`/`SHOW TAG KEYS` |

Một lỗi khác **không phải do dấu phân cách** là `field type conflict`: cùng measurement/shard của InfluxDB 1.x, field `value=12.0` là float còn `value=12i` là integer. Parser đã chia cú pháp đúng, nhưng engine từ chối vì kiểu không nhất quán. Tách bạch **parse error**, **schema/type error**, **authentication error**, **retention/timestamp error** để sửa đúng lớp.

### 9.1. Trình tự điều tra lỗi cụ thể

1. Lấy **HTTP status và response body** từ write. Không chỉ nhìn vào việc client “đã gửi request”.
2. Kiểm tra payload **thô theo byte**: LF `0a`, CR `0d`, SPACE `20`, nháy `22`, backslash `5c`; kiểm tra có BOM hoặc formatter chèn khoảng trắng không.
3. Đánh dấu measurement/tag set/field set/timestamp trên **từng dòng**; xác minh field set có ít nhất một cặp đúng kiểu.
4. So sánh timestamp với `precision`, RP và thời điểm UTC. Truy vấn đúng database/RP, lọc khoảng phù hợp.
5. Dùng `SHOW TAG KEYS`, `SHOW FIELD KEYS` để bắt lỗi **vẫn parse được nhưng sai vai trò tag/field**.
6. Sau khi sửa, gửi **một point** để smoke test, đọc lại; chỉ sau đó mới gửi batch. Với batch có lỗi, xác định những point đã được ghi trước khi replay.

## 10. Trường hợp thực tế: Telegraf, ứng dụng và hệ thống cảnh báo

### 10.1. Telegraf thường tạo line protocol thay bạn

Telegraf là agent thu thập và gửi dữ liệu vào InfluxDB. Trong InfluxDB v1.x, output `outputs.influxdb` nhận metrics từ plugin và serializes thành line protocol hợp lệ khi gọi API `/write`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb]]
  urls = ["http://127.0.0.1:8086"]
  database = "lp_delim_lab"
  retention_policy = "lab_infinite"
```

Đây là cấu hình cho **lab cục bộ**. Với production, cần tài khoản/credential đúng quyền, TLS và retention có giới hạn. `telegraf --test` chỉ in mẫu ra stdout, **không tự gửi output**; để kiểm tra ghi thực sự, chạy theo chế độ có output và query readback. Hãy ưu tiên SDK/Telegraf serializer khi dữ liệu chứa tên thiết bị có dấu cách, dấu phẩy, ký tự Unicode, hoặc chuỗi log có nháy kép; tự nối chuỗi là nguyên nhân phổ biến của lỗi delimiter.

### 10.2. Tag/cardinality và timestamp sau khi parse

Dấu phân cách đúng mới là bước đầu:

- Tags như `host`, `site`, `region` giúp lọc/nhóm; các giá trị rất đa dạng như request ID/UUID có thể làm số series tăng mạnh.
- Field như `temperature_c`, `cpu_pct` là gauge; `bytes_recv` hoặc `requests_total` có thể là **counter tích lũy**, cần tính delta/rate trước khi báo tốc độ; event có `kind`, `success` và timestamp cần bảo toàn thời gian thực xảy ra.
- Với cùng measurement, tập tag và timestamp, InfluxDB 1.x có thể **hợp nhất field** của những lần ghi trùng point; field trùng key lấy giá trị ghi mới. Khi rút ngắn precision, cân nhắc khả năng nhiều event rơi vào cùng timestamp.
- RP quyết định thời gian lưu dữ liệu; line protocol không có trường “retention policy” bên trong từng point. Với HTTP API 1.x, RP đi qua query parameter `rp` hoặc dùng RP mặc định của database.

Đối với cảnh báo, một lỗi ingest do dấu phân cách có thể biến thành dữ liệu **không đến**. Dashboard thiếu point không có nghĩa nhiệt độ bằng 0 hoặc CPU rảnh. Cần theo dõi số lỗi write, độ trễ ingest, sample age và tình trạng của collector; không che missing data bằng `fill(0)` cho mọi loại metric.

### 10.3. Giống và khác giữa các thế hệ

| Chủ đề | InfluxDB OSS 1.x | InfluxDB 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Chuỗi line protocol | Measurement, tags, fields, timestamp | Cùng tư tưởng delimiter | Table, tags, fields, timestamp; delimiter tương tự |
| Kết thúc nhiều point | LF `\n` | LF `\n` | LF `\n` |
| String field và escaping | String field nháy kép, escape theo vị trí | Cùng nguyên tắc | Cùng nguyên tắc |
| API ghi | `POST /write?db=...&rp=...&precision=...` | `POST /api/v2/write` với org/bucket và token | Endpoint/API ghi theo sản phẩm, version, authentication |
| Kiểu integer | Signed integer `42i`; `42` là float | Signed/unsigned theo line protocol 2.x | Theo hỗ trợ kiểu của 3.x; schema table có ràng buộc |
| Truy vấn | InfluxQL `SELECT`, `SHOW` | Flux và/hoặc InfluxQL tương thích tùy bản | SQL và InfluxQL theo khả năng của bản 3.x |

**Không** copy URL `/write?db=...`, lệnh `CREATE RETENTION POLICY`, config auth hoặc các ví dụ `SHOW ...` của 1.x sang 2.x/3.x mà không chuyển theo phiên bản. Nguyên tắc **comma / equals / space / LF / quoting** có thể học một lần, nhưng đường ghi và khả năng xử lý lỗi kiểu/schema cần xem tài liệu chính thức của bản thực tế.

## 11. Bài tập và đáp án

### Bài 1 — Đặt dấu phân cách vào đúng chỗ

Một nhà phát triển muốn ghi measurement `air`, tag `room=lab-a`, fields `temperature_c=29.6` và `alarm=false`, timestamp `1735689600000000000`. Hãy viết một dòng đúng.

**Đáp án:**

```text
air,room=lab-a temperature_c=29.6,alarm=false 1735689600000000000
```

Giải thích: measurement nối tag bằng dấu phẩy, tag key/value bằng dấu bằng, có **một SPACE** trước field set, field nối dấu phẩy, có **một SPACE** trước timestamp.

### Bài 2 — Escaping

Measurement có tên `room temp`, tag `zone=north,west`, field key `temp c` (float 30.1). Viết line protocol không timestamp.

**Đáp án:**

```text
room\ temp,zone=north\,west temp\ c=30.1
```

Không thể chỉ bao `"room temp"` hoặc `"north,west"` bằng nháy kép trong line protocol; như vậy dấu nháy sẽ trở thành nội dung identifier/tag hoặc làm parser hiểu khác mong muốn.

### Bài 3 — Sửa payload nhiều dòng trên Windows

File chứa ba point nhưng mỗi dòng kết thúc bằng `0d 0a`. Sau khi gửi qua `curl --data-binary`, server báo `bad timestamp`. Bạn sẽ làm gì?

**Đáp án:** Kiểm tra bytes thật, tạo bản UTF-8 không BOM với ký tự kết thúc dòng LF `0a` bằng công cụ chuẩn hóa ở **cuối dòng**, giữ nguyên escaping bên trong line protocol, thử lại một point rồi mới thử cả batch. Không sửa bằng cách thay LF thành hai ký tự literal `\n`; đó không phải byte phân cách.

### Bài 4 — Nhận biết lỗi cú pháp hay ngữ nghĩa

Cho hai dòng:

```text
cpu,host=edge-01,usage_pct=20.0 cores=4i 1735689600000000000
cpu,host=edge-01 usage_pct=20.0,cores=4i 1735689600000000000
```

**Đáp án:** Dòng thứ hai mới thể hiện ý định **hai fields** `usage_pct` và `cores`. Dòng đầu có `usage_pct=20.0` thuộc tag set (giá trị chuỗi `20.0`) và chỉ `cores` thuộc field set, nên **có thể vẫn ghi được nhưng sai schema**. Kiểm tra bằng `SHOW TAG KEYS` và `SHOW FIELD KEYS`; không chỉ kiểm tra HTTP 204.

### Bài 5 — Ghi message có dấu phẩy, dấu bằng và nháy kép

Event có tag `service=checkout`, field message có nội dung văn bản **retry="soon", limit=3**. Viết một dòng không timestamp.

**Đáp án:**

```text
operation_event,service=checkout message="retry=\"soon\", limit=3"
```

Dấu phẩy và bằng nằm bên trong string đã quote; nháy kép của chữ `soon` được escape bằng `\"`.

### Bài 6 — Không nhầm ký tự kết thúc dòng với dấu cách

Một ứng dụng tạo chuỗi:

```text
temperature,device=a value=29.0\n temperature,device=b value=30.0
```

Ở đây `\n` có nghĩa **hai ký tự backslash + n**, sau đó là một dấu cách. Hỏi payload có hai point hợp lệ không?

**Đáp án:** Không. Chưa có byte LF thật, nên parser vẫn đang đọc một dòng; ký tự dư gây lỗi. Ứng dụng phải tạo byte `0x0A` giữa hai point và không chèn dấu cách ở đầu point thứ hai:

```text
temperature,device=a value=29.0
temperature,device=b value=30.0
```

## 12. Checklist trước khi triển khai ingest

- [ ] Mỗi point có measurement và **ít nhất một field**; tag set và timestamp chỉ là tùy chọn.
- [ ] Có **một dấu cách ASCII** giữa measurement+tags và fields; thêm một dấu cách trước timestamp nếu có.
- [ ] Các cặp tag/field ngăn bởi dấu phẩy **không có dấu cách thừa**; key nối value bằng dấu bằng.
- [ ] Chỉ escape dấu cách, dấu phẩy, dấu bằng **khi chúng là nội dung** của measurement/key/tag; string field bao nháy kép và escape quote/backslash đúng cách.
- [ ] Không gửi LF thật bên trong tag/field; nhiều point ngăn bằng **LF `0x0A`**; payload Windows được chuẩn hóa CRLF nếu cần.
- [ ] File/payload thực gửi có encoding phù hợp, không BOM, không bị HTTP client biến đổi line ending; dùng `--data-binary` khi gửi file.
- [ ] Timestamp là số nguyên, không quote, precision khớp đơn vị; server/producer đồng bộ thời gian, RP cho phép lưu khoảng timestamp đó.
- [ ] Phân biệt quote của **line protocol** với quote của **InfluxQL/Flux/SQL**; kiểm tra version của endpoint ghi.
- [ ] Đã kiểm tra HTTP status/body, `SHOW MEASUREMENTS`, `SHOW TAG KEYS`, `SHOW FIELD KEYS` và query readback đúng database/RP.
- [ ] Monitor ingest errors, missing data, tag cardinality, retention và chất lượng cảnh báo sau khi đưa vào hệ thống thật.

## 13. Tài liệu tham khảo chính thức

1. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — cú pháp, kiểu dữ liệu, dấu cách, escape và timestamp.
2. [InfluxDB OSS 1.x — Line protocol tutorial](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_tutorial/) — tách tag/field, ví dụ quote và các ký tự đặc biệt.
3. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — FAQ về **LF `0x0A`**, CRLF, duplicate points và precision.
4. [InfluxDB OSS 1.x — Write data](https://docs.influxdata.com/influxdb/v1/guides/write_data/) và [HTTP `/write` API](https://docs.influxdata.com/influxdb/v1/api/#tag/Write) — gửi payload qua HTTP, `db`, `rp`, `precision` và xử lý response.
5. [InfluxDB OSS 2.x — Line protocol syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — so sánh delimiter, comment, escape và kiểu dữ liệu.
6. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — table/tag/field/timestamp, dấu phân cách theo thế hệ 3.
7. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — cách Telegraf gửi dữ liệu tới từng thế hệ InfluxDB.
