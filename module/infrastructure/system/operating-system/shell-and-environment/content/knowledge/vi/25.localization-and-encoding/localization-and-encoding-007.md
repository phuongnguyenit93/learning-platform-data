# TZ và lựa chọn múi giờ của chương trình

## 1. Tình huống: cùng một máy, hai lệnh hiển thị hai giờ khác nhau

Trên nhiều hệ Unix có dữ liệu múi giờ phù hợp, hãy so sánh:

```bash
TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z %Z'
TZ=Asia/Ho_Chi_Minh date '+%Y-%m-%d %H:%M:%S %z %Z'
```

Hai lệnh được chạy gần nhau, nên chúng nói về **cùng thời điểm thực tế** (sai khác vài giây do thời điểm gọi), nhưng cách thể hiện giờ địa phương có thể khác **7 giờ** ở thời điểm hiện nay. Không cần thay đồng hồ phần cứng hay múi giờ của cả hệ điều hành để tạo ra khác biệt này.

Đây là trọng tâm bài **“TZ và lựa chọn múi giờ của chương trình”** trong chương **Ngôn ngữ và mã hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ môi trường dòng lệnh, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, cấu hình `PATH` và phân biệt Bash với PowerShell để tự động hóa có thể kiểm chứng.

Sau bài học, bạn có thể:

1. Phân biệt thời điểm UTC, thời gian địa phương, UTC offset, time zone và ngôn ngữ/locale.
2. Sử dụng biến môi trường `TZ` trên các hệ/runtime **có hỗ trợ**, không lẫn với cấu hình múi giờ của OS.
3. Hiểu identifier IANA, ký hiệu POSIX `TZ` và sự khác nhau giữa một offset cố định với quy tắc DST/lịch sử.
4. Đọc output của `date`, so sánh UTC và local time, và kiểm tra nơi process lấy quy tắc múi giờ.
5. Dùng PowerShell/.NET chọn múi giờ cụ thể bằng API, nhận diện giới hạn của `$env:TZ` trên Windows và sự khác biệt ID Windows/IANA.
6. Thiết kế script, scheduler, container, CI và log không phụ thuộc một múi giờ ngầm định.
7. Tránh các lỗi chuyển ngày, DST gap/fold và xử lý thời gian từ dữ liệu không đáng tin.

## 2. Năm khái niệm phải tách riêng

| Khái niệm | Ví dụ | Bản chất |
|---|---|---|
| **Instant** (thời điểm) | Một sự kiện xảy ra tại mốc UTC nhất định | Không thay khi người xem đổi múi giờ |
| **UTC** | `2024-11-03T06:30:00Z` | Hệ quy chiếu thời gian phổ biến cho trao đổi dữ liệu |
| **UTC offset** | `+07:00`, `-05:00` | Độ lệch *ở một thời điểm cụ thể* so với UTC |
| **Time zone** | `Asia/Ho_Chi_Minh`, `America/New_York` | Tập quy tắc xác định offset theo thời gian |
| **Locale** | `vi_VN`, `en_US`, `C` | Cách trình bày ngôn ngữ, tên tháng, số, phân loại văn bản |

Một time zone có thể dùng nhiều offset theo năm, theo mùa hoặc theo quy định lịch sử. **Múi giờ không đồng nghĩa một con số offset cố định**.

Ví dụ, ngày hiện nay `Asia/Ho_Chi_Minh` thường là UTC+07:00 và không áp dụng DST hiện hành; điều ấy **không chứng minh mọi thời điểm lịch sử hoặc tương lai vĩnh viễn đều theo cùng một quy tắc**.

## 3. Sơ đồ: instant không đổi, cách hiển thị thay đổi

```mermaid
flowchart TD
    I["Instant: 2024-11-03T06:30:00Z"] --> U["Render UTC: 06:30 +00:00"]
    I --> H["Render Asia/Ho_Chi_Minh: 13:30 +07:00"]
    I --> N["Render America/New_York: 01:30 -05:00"]
    T["TZ / cấu hình runtime / OS zone"] -. "Chọn quy tắc render" .-> H
    T -. "Chọn quy tắc render" .-> N
    L["LC_TIME / locale"] -. "Chọn định dạng chữ/ngôn ngữ" .-> U
```

Các giá trị minh họa cùng một instant. Offset ở `America/New_York` là `-05:00` tại thời điểm 06:30 UTC ngày 03/11/2024 vì quá trình chuyển giờ mùa thu đã hoàn thành cho instant đó.

Phần mềm nên lưu **instant có time-zone/offset semantics rõ** hoặc một mốc UTC chuẩn cho sự kiện đã xảy ra, rồi render tại time zone mà người dùng yêu cầu. Không “đổi giờ” bằng cách cộng 7 hoặc trừ 5 giờ cố định nếu yêu cầu có DST.

## 4. Time zone được chọn ở tầng nào?

Một chương trình có thể lấy múi giờ theo **nhiều cơ chế, tùy runtime**:

```mermaid
flowchart TD
    A["Ứng dụng cần diễn giải hoặc render thời gian"] --> B{"Có zone được chọn tường minh?"}
    B -->|"Có"| C["Dùng zone ID/TimeZone object của ứng dụng"]
    B -->|"Không"| D{"Runtime có xem TZ không?"}
    D -->|"Có và hợp lệ"| E["Quy tắc từ TZ + timezone data"]
    D -->|"Không / không được hỗ trợ"| F["Default local zone do OS/runtime chọn"]
    C --> G["Chuyển instant thành civil time"]
    E --> G
    F --> G
    G --> H["Định dạng dựa trên locale/format của app"]
```

Đây là **mô hình lựa chọn thường gặp**, không phải một bảng precedence áp dụng cho mọi thư viện. Một ứng dụng có thể bỏ qua `TZ` hoàn toàn, dùng một zone trong cấu hình riêng, mặc định UTC, hoặc cache cấu hình lúc khởi động.

**Câu hỏi quan trọng không chỉ là “giá trị `TZ` là gì?” mà là “API/runtime nào đang giải thích `TZ`?”**

## 5. Đồng hồ hệ thống khác múi giờ

Đồng hồ hệ thống thường theo dõi thời gian trôi qua và mốc hiện tại; cơ chế chọn time zone chủ yếu ảnh hưởng **phép chuyển sang lịch/đồng hồ địa phương**.

- Sửa `TZ` cho một command **không chỉnh** đồng hồ hệ thống.
- Sửa time zone OS **không tương đương** thay instant hiện tại hay làm NTP chạy nhanh/chậm.
- Một file timestamp hoặc epoch count có thể có cùng giá trị trong hai múi giờ, nhưng ngày/giờ hiển thị khác nhau.
- Sửa giờ hệ thống để “khớp log” là giải pháp sai và có thể phá TLS, token expiration, scheduler hoặc audit.

Cũng phải tách **RTC/hardware clock**, NTP/time synchronization và **time zone database**. Chúng giải quyết những vấn đề khác nhau, dù đôi khi được hiển thị chung trong công cụ quản trị.

## 6. UTC offset: dấu `+` và `-` có ý nghĩa gì?

Trong chuẩn ghi offset như ISO 8601/RFC 3339:

- `2024-06-01T12:00:00+07:00` có local time ở phía **trước UTC 7 giờ**.
- `2024-06-01T12:00:00-04:00` có local time ở phía **sau UTC 4 giờ**.
- `2024-06-01T05:00:00Z` là 05:00 UTC và cùng instant với 12:00 ở offset +07:00.

Công thức tư duy:

```text
local civil time = UTC instant + applicable UTC offset
UTC instant      = local civil time - applicable UTC offset
```

Công thức chỉ an toàn nếu offset **đã xác định cho instant đó**. Muốn đổi “01:30 ngày nào đó ở New York” thành UTC, phải có ngày, zone và cách xử lý lúc DST chuyển đổi.

## 7. IANA time zone identifiers là gì?

Tên như `Asia/Ho_Chi_Minh`, `Europe/Berlin` và `America/New_York` là các **zone IDs** thuộc hệ dữ liệu IANA Time Zone Database (*tzdb*, còn gọi *zoneinfo*). Chúng tham chiếu các quy tắc lịch sử và hiện hành về thời gian dân sự tại vùng đó.

| ID | Ví dụ mục đích |
|---|---|
| `Etc/UTC` hoặc `UTC` khi được hệ thống hỗ trợ | Quy tắc UTC |
| `Asia/Ho_Chi_Minh` | Thời gian dân sự của khu vực TP.HCM theo tzdb |
| `Asia/Tokyo` | Thời gian Nhật Bản |
| `Europe/London` | London, có thay đổi DST theo quy tắc |
| `America/New_York` | New York, có DST hiện hành |
| `Australia/Sydney` | Sydney, lịch DST khác Bắc bán cầu |

Không suy time zone từ **quốc gia** khi một nước có nhiều vùng (ví dụ Hoa Kỳ, Úc), và không dùng viết tắt `CST`/`IST` làm zone ID chung: các chữ viết tắt đó có thể mơ hồ.

**Một IANA ID không phải địa chỉ mạng.** Nó là khóa tra quy tắc; chương trình cần **tzdb phù hợp**. Nếu thiếu dữ liệu, ID có thể không được nhận diện hoặc kết quả phụ thuộc cách runtime fallback.

## 8. Vì sao offset cố định không thay thế time zone?

Giả sử ứng dụng tạo một buổi hẹn `09:00` **mỗi thứ Hai theo giờ New York**. Nếu ghi cố định `-05:00`, vào giai đoạn DST có hiệu lực (thường `-04:00`) buổi hẹn sẽ lệch một giờ so với lịch địa phương.

Có hai nhu cầu phải biểu diễn khác nhau:

1. **Sự kiện đã xảy ra:** lưu instant, ví dụ UTC timestamp, có thể kèm zone/offset đã dùng để hiển thị.
2. **Lịch hẹn theo thời gian dân sự tương lai:** lưu ngày/giờ địa phương **và zone ID** cùng quy tắc chọn khi DST gap/fold; tính instant theo lịch tzdb lúc thực hiện.

Khi chính sách chính quyền thay đổi DST, tzdb được cập nhật. Lịch trong tương lai cần tính lại theo quy tắc cập nhật, không nên tạo vô hạn epoch timestamps từ một offset cũ mà không có chiến lược điều chỉnh.

## 9. `TZ` là biến môi trường, không phải thuộc tính toàn cầu của mọi process

Trên nhiều hệ POSIX/Unix, thư viện chuyển đổi thời gian địa phương đọc biến môi trường `TZ` hoặc dùng cấu hình local time của OS khi biến không được đặt.

```bash
# Mẫu trên Unix có implementation hỗ trợ TZ=UTC0:
TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z'
```

Lệnh này chỉ gán `TZ` trong **environment của command `date` được gọi** (và tiến trình con của nó nếu có). Nó **không đổi** `TZ` trong terminal cha khi bạn chạy dạng assignment-prefix đơn giản.

`TZ` không có cơ chế tự làm mọi ứng dụng đổi time zone: chương trình có thể không dùng C/POSIX timezone API, có lựa chọn riêng, hoặc cache dữ liệu. Trên Windows, cách diễn giải `TZ` còn khác theo thư viện/runtime.

## 10. IANA format và POSIX format của `TZ` là hai điều khác nhau

Biến `TZ` có các giá trị thường thấy:

| Ví dụ `TZ` | Ý tưởng | Cần lưu ý |
|---|---|---|
| `UTC0` | Quy tắc POSIX UTC offset bằng 0 | Portable trong nhiều môi trường POSIX |
| `Asia/Ho_Chi_Minh` | Tra zoneinfo của IANA ở hệ hỗ trợ | Cần tzdb và quy ước triển khai |
| `America/New_York` | Tra quy tắc New York ở hệ hỗ trợ | DST/lịch sử phụ thuộc tzdb |
| `EST5EDT,M3.2.0/2,M11.1.0/2` | POSIX rule string cho standard/daylight | Không chứa toàn bộ lịch sử tzdb |
| `UTC-7` | Theo POSIX: offset phía tây **âm 7**, tương đương UTC+7 | Dễ nhầm dấu; không khuyến nghị cho người mới |
| `Etc/GMT-7` | Tên zone trong tzdb với quy ước dấu đảo | Phụ thuộc tzdb, tên dễ gây nhầm |

**Không viết `TZ=UTC+7` rồi mặc định nó tương đương `Asia/Ho_Chi_Minh`.** Trong cú pháp POSIX, phần offset dùng quy ước dấu **ngược chiều ISO 8601**: `UTC-7` mới biểu thị local time đi trước UTC 7 giờ theo định nghĩa đó.

Lựa chọn tốt hơn cho thời gian dân sự là **IANA ID cụ thể**. Chỉ dùng POSIX rule string khi thật sự hiểu semantics và deployment đích.

## 11. Quy ước dấu đảo trong POSIX TZ

Một POSIX TZ string thường có cấu trúc khái quát:

```text
std offset [dst [offset] [,start[/time],end[/time]]]
```

Trong đó, `offset` về mặt POSIX là giá trị cần **cộng vào local time để ra UTC**. Vì vậy:

```text
ISO 8601: local = UTC + 07:00
POSIX TZ:  UTC  = local - 07:00  → TZ=UTC-7

ISO 8601: local = UTC - 05:00
POSIX TZ:  UTC  = local + 05:00  → TZ=EST5
```

Đặc tính khác:

- `std` và `dst` là nhãn viết tắt theo syntax POSIX, không tự chọn đúng quy tắc lịch sử.
- Khi có DST, cần quy tắc bắt đầu/kết thúc hoặc hành vi default theo implementation.
- Dữ liệu tzdb thường chứa nhiều giai đoạn lịch sử hơn một POSIX rule string giản lược.

**Bẫy học thuật:** tên `UTC-7` ở ví dụ là một cách dùng POSIX string, không phải cách viết offset chuẩn ISO. Đừng trộn hai ký pháp trong một API.

## 12. `TZ=... command` khác `export TZ=...`

Trong Bash và các shell POSIX-like, **assignment-prefix** có phạm vi gắn với lệnh:

```bash
printf 'Shell TZ before: <%s>\n' "${TZ-}"

TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z %Z'
TZ=Asia/Ho_Chi_Minh date '+%Y-%m-%d %H:%M:%S %z %Z'

printf 'Shell TZ after: <%s>\n' "${TZ-}"
```

Còn:

```bash
# Chỉ minh họa ý nghĩa của export, KHÔNG nên gõ để đổi
# môi trường của cả phiên đang làm việc mà không chuẩn bị khôi phục.
# export TZ=Asia/Ho_Chi_Minh
# date
```

`export TZ=...` thay environment mà **các child processes sau đó** kế thừa từ shell, trong khi biến gán trước một command không persist như vậy.

Một process đã khởi chạy trước khi bạn đổi `TZ` **không tự nhận môi trường mới** từ shell cha.

## 13. Đổi `TZ` tạm thời trong subshell để không làm bẩn phiên hiện tại

Nếu cần chạy nhiều lệnh với cùng một cấu hình time zone, hãy dùng subshell `(...)`:

```bash
printf 'Parent TZ before: <%s>\n' "${TZ-}"

(
  export TZ=UTC0
  printf 'Subshell TZ: <%s>\n' "$TZ"
  date '+%Y-%m-%d %H:%M:%S %z'
)

printf 'Parent TZ after: <%s>\n' "${TZ-}"
```

Sau khi subshell thoát, biến `TZ` của shell cha **không bị sửa** bởi phép `export` bên trong. Điều này khác `{ ...; }` trong Bash: nhóm lệnh dùng ngoặc nhọn thường chạy ở shell hiện tại và có thể thay đổi biến của caller.

Nếu script thực sự phải thay `TZ` ngay trong một process đang chạy, phải hiểu thư viện thời gian của process đó có cache hay không. **Đừng tự khẳng định chỉ cần đặt lại environment là mọi đối tượng thời gian đã tạo sẽ tự đổi**.

## 14. `unset TZ` có nghĩa gì?

Trong nhiều runtime Unix, nếu `TZ` không được định nghĩa, thư viện thời gian địa phương sẽ dùng quy tắc **mặc định của hệ thống** (thường dựa trên dữ liệu localtime). Điều đó không có nghĩa “không có TZ thì luôn UTC”.

Một phép thử không tác động shell cha:

```bash
(
  unset TZ
  printf 'TZ is <unset> in subshell\n'
  date '+%Y-%m-%d %H:%M:%S %z %Z'
)
```

Mặt khác, `TZ` có giá trị rỗng `TZ=''` không phải luôn được mọi implementation giải thích giống “không tồn tại”; một số môi trường coi rỗng như UTC hoặc có quy tắc fallback riêng. **Không dựa vào `TZ=` để chọn default system time zone một cách portable**; nếu muốn đúng default, hãy bỏ định nghĩa biến hoặc dùng API local zone phù hợp.

## 15. Đọc output `date` mà không đoán múi giờ

Trên nhiều Unix-like environments, `date` cung cấp các format codes:

```bash
date '+%Y-%m-%d %H:%M:%S %z (%Z)'
date -u '+%Y-%m-%d %H:%M:%S UTC'
```

| Format | Thường thể hiện | Lưu ý |
|---|---|---|
| `%Y`, `%m`, `%d` | Năm, tháng, ngày | Dạng chữ số theo utility/locale |
| `%H`, `%M`, `%S` | Giờ 24h, phút, giây | Giờ local trừ khi chọn UTC |
| `%z` | Numeric UTC offset như `+0700` | Không có dấu `:` theo dạng truyền thống |
| `%Z` | Tên/viết tắt zone như `+07`, `ICT`, `EST` | Không phải IANA ID đáng tin |
| `-u` | Chọn UTC cho output của `date` | Có trên nhiều Unix/GNU/BSD |
| `%s` | Seconds from Unix epoch | Rộng rãi nhưng không là một phần của mọi môi trường tối giản |

**`%Z` không thay thế zone ID.** Viết tắt có thể mơ hồ, thay đổi theo locale và implementation; không lưu `%Z` thay cho `Asia/Ho_Chi_Minh` trong lịch làm việc.

`date -u` chỉ ảnh hưởng cách `date` định dạng/diễn giải theo UTC cho invocation đó; nó **không bật NTP và không sửa đồng hồ hệ thống**.

## 16. UTC ISO-like output cho log shell

Một cách phổ biến tạo timestamp **UTC** có dạng rõ ràng cho log:

```bash
timestamp="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
printf 'timestamp=%s event=%s\n' "$timestamp" 'job-start'
```

Ký tự `Z` đánh dấu UTC; ở đây nó là text literal trong format và an toàn vì lệnh có `-u`. Đây là cách biểu diễn gần ISO 8601/RFC 3339 cho thời gian tới giây. Nếu cần độ chính xác mili/micro/nano giây, hỗ trợ format khác nhau giữa GNU `date` và BSD `date`; **không mặc định `%N` portable**.

Không cố ghép `Z` vào một timestamp local time chưa chuyển thành UTC. Làm vậy tạo dữ liệu sai ngữ nghĩa dù string nhìn hợp lệ.

Với log sản xuất, thêm ID request/job, mốc UTC, mã lỗi và ngữ cảnh phù hợp; không chỉ dùng giờ địa phương có thể lặp lại khi DST.

## 17. Epoch và vì sao đổi `TZ` không làm đổi instant

Unix timestamp là cách biểu diễn một mốc thời gian theo số giây từ epoch `1970-01-01T00:00:00Z` theo quy ước thời gian Unix, không gắn múi giờ hiển thị.

```bash
date +%s
TZ=UTC0 date +%s
TZ=Asia/Ho_Chi_Minh date +%s
```

Các kết quả có thể chênh 1–2 giây vì ba invocation diễn ra lần lượt; nhưng **sự khác nhau không phải 7 giờ**, vì `TZ` chỉ điều khiển local time conversion. Khi so sánh **cùng một instant** trong các zone, epoch value phải tương đương theo mô hình Unix time.

**Cẩn thận với leap seconds:** Unix time và các time scale khác như TAI có quy ước khác nhau; trong vận hành thông thường, `date +%s` là công cụ kiểm tra epoch, không là bộ giải thích mọi vấn đề leap second.

## 18. `TZ` có phải “dạng portable” của mọi Unix không?

**Không hoàn toàn.** POSIX có ngữ nghĩa của biến `TZ` cho các hàm thời gian phù hợp, nhưng:

- Một tên `Asia/Ho_Chi_Minh` thường dựa trên **phần mở rộng dùng zoneinfo/tzdb**, không phải toàn bộ syntax POSIX đơn giản.
- Cách chỉ định file zoneinfo, tiền tố `:`, đường dẫn tuyệt đối và fallback khác nhau theo libc/runtime.
- Một số chương trình tự quản lý time zone mà không đọc `TZ`.
- Một số container tối giản không cài zoneinfo hoặc dùng một libc có hỗ trợ khác.
- Môi trường có hạn chế quyền có thể bỏ qua hoặc lọc một số biến environment.

`TZ=UTC0` thường là lựa chọn thuận tiện khi chỉ muốn test UTC trên hệ POSIX-like; còn khi nghiệp vụ cần một time zone địa phương, hãy xác định **ID + tzdb version/deployment** của ứng dụng.

## 19. `tzdb`/`zoneinfo`: dữ liệu quy tắc thời gian thay đổi

Các ID IANA cần bản dữ liệu quy tắc time zone thích hợp. Trên Unix, hệ thống có thể lưu các file zoneinfo trong một vị trí như `/usr/share/zoneinfo`. Tuy nhiên đường dẫn và cách package quản lý khác nhau theo OS/distribution.

Bài toán triển khai:

- Một VM đã cài `tzdata` mới có thể chuyển đổi đúng các quy định địa phương mới.
- Một container image cũ có thể giữ tzdb cũ dù host đã cập nhật.
- Một runtime có tzdb bundled bên trong (Java, ứng dụng đóng gói, thư viện riêng) có thể **khác** libc của hệ thống.
- Một process chạy lâu có thể cache time-zone rules tới khi reload/restart theo runtime.
- Time zone ID có thể là alias hoặc được đổi tên theo bản dữ liệu; đừng hardcode việc một danh sách ID không bao giờ thay đổi.

**Không sửa timezone data bằng tay** để vá một trường hợp; theo dõi package/runtime update, test các mốc lịch quan trọng và ghi nhận phiên bản môi trường trong quy trình triển khai.

## 20. Cách kiểm tra thông tin múi giờ hệ thống mà không thay đổi nó

Trên Linux có `systemd` và tiện ích `timedatectl`:

```bash
# Chỉ đọc, không chỉnh timezone:
timedatectl status

# Chỉ in thuộc tính timezone nếu utility/systemd hỗ trợ:
timedatectl show -p Timezone
```

Các lệnh này không portable tới mọi Linux distro, container hoặc macOS. Trên một số hệ khác, có thể xem file cấu hình `/etc/localtime`:

```bash
# Đọc metadata, KHÔNG viết file:
ls -l /etc/localtime
```

Không mặc định `/etc/localtime` **luôn là symbolic link**: có hệ lưu bản sao binary zoneinfo. Một số distro còn có `/etc/timezone` là text, nhưng file ấy không là quy tắc POSIX bắt buộc.

**Không chỉnh `/etc/localtime` hoặc dùng `timedatectl set-timezone` chỉ để chạy một lệnh ở múi giờ khác.** Chọn `TZ` cho process hoặc API time zone của app khi phù hợp.

## 21. Chọn múi giờ của hệ điều hành cần quyền và quy trình riêng

Một time zone của OS là **cấu hình máy/session**, không phải setting tạm của một command. Đổi nó có thể ảnh hưởng:

- Những ứng dụng dùng default local time của OS.
- Cách log được hiển thị và lịch chạy của scheduler.
- Thời gian hiển thị trong giao diện.
- Các job/daemon mới khởi chạy, tùy launcher/runtime.

Nó **không bảo đảm** process đã chạy tự refresh cache time zone hoặc các scheduled instants đã được tính trước. Một số chương trình cần restart hoặc reload.

Vì vậy không đề xuất chạy lệnh đổi system timezone trong bài lab. Với hệ thống sản xuất, thay đổi OS zone thuộc hoạt động quản trị: kiểm tra phạm vi, quyền, dependency, lịch bảo trì và rollback.

## 22. C runtime, `tzset()` và các giá trị local time

Các thư viện C/POSIX có thể cung cấp hàm như `localtime`, `gmtime`, `strftime` và `tzset`. Khi `TZ` thay đổi trong environment của **process đang chạy**, chương trình có thể cần cơ chế reload/call `tzset` phù hợp để cập nhật local time rules theo API/runtime.

Không có một cam kết “mọi thư viện thời gian của mọi ngôn ngữ sẽ thấy `TZ` mới ngay”. Những yếu tố tạo khác biệt:

1. Process đã đọc hoặc cache local time zone trước khi sửa environment.
2. Runtime có một time-zone database riêng.
3. API dùng `UTC` hoặc zone ID được truyền **tường minh**, nên không đọc default local zone.
4. Khả năng reload và thread-safety của thư viện.
5. Cơ chế bảo mật/hạn chế environment của launcher.

**Thiết kế dễ kiểm chứng:** chọn zone trước khi process bắt đầu; hoặc truyền zone object tường minh vào chức năng chuyển đổi thay vì sửa environment toàn process giữa chừng.

## 23. Child process kế thừa `TZ`, process cha thì không

Trong một Bash script:

```bash
(
  export TZ=Asia/Ho_Chi_Minh
  printf 'Subshell TZ=%s\n' "$TZ"
  date '+%Y-%m-%d %H:%M:%S %z'
)

printf 'Original shell TZ=<%s>\n' "${TZ-}"
```

Lệnh `date` được gọi **sau** `export TZ` trong subshell sẽ nhận biến ấy nếu launcher truyền environment thông thường. Shell cha bên ngoài vẫn không bị thay biến.

Ngược lại, một daemon đang chạy không được tự cập nhật khi bạn mở terminal mới và `export TZ=UTC0`. Cần cấu hình launcher/service của daemon hoặc dùng cơ chế ứng dụng hỗ trợ, sau đó restart/reload theo hợp đồng.

## 24. Tại sao `date` và ứng dụng có thể không đồng ý?

Giả sử trên một container:

```bash
TZ=America/New_York date '+%z %Z'
```

trả `-0400 EDT` ở một ngày mùa hè, nhưng ứng dụng khác vẫn in giờ UTC. Một số nguyên nhân có thể là:

- Ứng dụng được cài đặt mặc định UTC hoặc dùng time zone riêng.
- Runtime cache local zone trước khi environment thay đổi.
- Ứng dụng nằm trong container/process khác, không nhận `TZ` giống nhau.
- Chương trình tự đọc config, không dùng `TZ`.
- Runtime và `date` dùng hai nguồn tzdb/phiên bản khác nhau.
- Output được render theo locale/format khác gây hiểu sai zone.

**Đừng đặt thêm một lần `export TZ` rồi suy ứng dụng bắt buộc đổi.** Quan sát **process nào** được khởi chạy với environment nào và **API nào** thật sự tạo timestamp.

## 25. Windows dùng một hệ nhận diện múi giờ riêng

Windows có kho dữ liệu múi giờ và **Windows IDs** riêng; chúng không luôn trùng với tên IANA:

| Khu vực | IANA ID thường dùng | Windows time zone ID |
|---|---|---|
| Việt Nam | `Asia/Ho_Chi_Minh` | `SE Asia Standard Time` |
| New York | `America/New_York` | `Eastern Standard Time` |
| London | `Europe/London` | `GMT Standard Time` |
| Tokyo | `Asia/Tokyo` | `Tokyo Standard Time` |
| UTC | `Etc/UTC` hoặc `UTC` | `UTC` |

Tên Windows như `Eastern Standard Time` có chữ *Standard* nhưng vẫn có thể chứa quy tắc **daylight saving** cho những thời điểm phù hợp. Đừng hiểu nó là “một offset cố định -05:00 suốt năm”.

Một số bản .NET mới có khả năng ánh xạ ID Windows/IANA tùy OS, phiên bản và globalization support; **không giả định mọi PowerShell 5.1 và PowerShell 7+ đều chấp nhận được cả hai kiểu ID**.

## 26. Windows: xem time zone mà không sửa system settings

Trong **CMD hoặc PowerShell chạy trên Windows**, tiện ích có thể dùng để kiểm tra:

```cmd
tzutil /g
tzutil /l
```

`/g` cho biết current time zone ID, còn `/l` liệt kê các zone mà Windows nhận diện (output có thể dài). `tzutil` không phải tiện ích mặc định trên Unix.

**Không chạy `tzutil /s ...` trong lab này:** lệnh đó thay time zone của OS, là thay đổi quản trị cần kiểm soát quyền, lịch chạy job và tác động tới ứng dụng đang hoạt động.

## 27. PowerShell: local zone của .NET không phải lúc nào cũng do `TZ` quyết định

```powershell
$localZone = [TimeZoneInfo]::Local

Write-Output "Local ID: $($localZone.Id)"
Write-Output "Display name: $($localZone.DisplayName)"
Write-Output "Supports DST: $($localZone.SupportsDaylightSavingTime)"
```

`TimeZoneInfo.Local` biểu thị **local zone mà runtime đang sử dụng**. `Id` trên Windows thường là Windows time zone ID, còn trên Unix có thể là IANA ID. `DisplayName` dùng cho giao diện và có thể thay đổi theo OS/locale, không nên coi là khóa định danh dữ liệu.

Một ứng dụng có thể dùng UTC hoặc time zone explicit nên vẫn hiển thị khác `[TimeZoneInfo]::Local`. Và runtime có thể cache time-zone information.

## 28. Lấy timestamp UTC trong PowerShell 5.1 và 7+

```powershell
$utcNow = [DateTimeOffset]::UtcNow
Write-Output $utcNow.ToString('o')
```

`DateTimeOffset` chứa mốc thời gian với offset; format `'o'` là dạng round-trip ISO-like, kèm offset `+00:00` khi dùng `UtcNow`. Không cần đặt `$env:TZ`.

So sánh:

```powershell
[DateTimeOffset]::UtcNow.ToString('o')
[DateTimeOffset]::Now.ToString('o')
```

Câu thứ hai lấy local time theo runtime, kèm offset cho thời điểm gọi. Hai câu lệnh chạy lần lượt có thể khác nhau vài mili giây; không nên so từng chữ số như hai timestamp đã được chụp cùng lúc.

`[datetime]` .NET còn có `Kind` bằng `Utc`, `Local` hoặc `Unspecified`. Đừng tự giả định một `DateTime` có `Kind=Unspecified` đã là UTC.

## 29. Chuyển cùng một instant bằng `TimeZoneInfo` tường minh

```powershell
$instant = [DateTimeOffset]::Parse(
    '2024-11-03T06:30:00+00:00',
    [Globalization.CultureInfo]::InvariantCulture
)

$zone = [TimeZoneInfo]::FindSystemTimeZoneById('UTC')
$result = [TimeZoneInfo]::ConvertTime($instant, $zone)

Write-Output $result.ToString('o')
```

Ví dụ chọn `UTC` nên sử dụng được trên những nền tảng .NET thông dụng. Muốn chọn múi giờ địa phương khác, thay ID bằng zone mà **runtime đích nhận diện**:

```powershell
# Linux/macOS với IANA/tzdb:
# $zone = [TimeZoneInfo]::FindSystemTimeZoneById('America/New_York')

# Windows với Windows time-zone data:
# $zone = [TimeZoneInfo]::FindSystemTimeZoneById('Eastern Standard Time')

# $result = [TimeZoneInfo]::ConvertTime($instant, $zone)
# Write-Output $result.ToString('o')
```

**Không lấy một offset cố định rồi trừ/cộng giờ thủ công** nếu yêu cầu bao gồm DST/lịch sử. `ConvertTime` dùng quy tắc của zone tại instant được chuyển.

## 30. Xử lý zone ID không được hỗ trợ một cách rõ ràng

`FindSystemTimeZoneById` có thể ném exception khi zone ID không tồn tại hoặc dữ liệu bị lỗi:

```powershell
$requestedId = 'UTC'

try {
    $zone = [TimeZoneInfo]::FindSystemTimeZoneById($requestedId)
    Write-Output "Resolved: $($zone.Id)"
}
catch [TimeZoneNotFoundException] {
    throw "Unknown time zone: $requestedId"
}
catch [InvalidTimeZoneException] {
    throw "Invalid time zone data: $requestedId"
}
```

Với ứng dụng production, validate giá trị cấu hình, xác định OS/runtime/tzdb và báo lỗi thay vì **âm thầm fallback sang local time**, bởi fallback có thể làm sai thời hạn hoặc lịch kinh doanh.

## 31. `$env:TZ` trên PowerShell có buộc `Get-Date` đổi zone không?

**Không có cam kết portable** cho mọi PowerShell/.NET/Windows:

```powershell
Write-Output "TZ environment: <$env:TZ>"
Write-Output "Local runtime ID: $([TimeZoneInfo]::Local.Id)"
```

Trên một số runtime Unix, `TZ` có thể ảnh hưởng cách xác định local zone; trên Windows, thay `$env:TZ` không phải API chuẩn để thay múi giờ Windows. Runtime còn có thể cache kết quả.

```powershell
# Không phải giải pháp portable để chọn giờ Việt Nam:
# $env:TZ = 'Asia/Ho_Chi_Minh'
# Get-Date
```

Nếu cần convert một instant sang zone cụ thể, dùng `TimeZoneInfo` như mục trước. `TimeZoneInfo.ClearCachedData`, nếu được runtime hỗ trợ, quản lý thông tin đã cache **chứ không thay system time zone**; không gọi bừa để “sửa” config của toàn app.

## 32. `Get-Date`, `DateTimeOffset` và định dạng không chứa offset

```powershell
Get-Date
Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
[DateTimeOffset]::UtcNow.ToString('o')
```

`Get-Date` thường dựa vào local time của runtime. Dòng có `-Format` trả chuỗi đẹp nhưng **không có offset hoặc zone ID**, nên người nhận không biết đây là UTC hay local time.

Trong Windows PowerShell 5.1, không dựa vào `Get-Date -AsUTC` vốn là tham số xuất hiện ở các phiên PowerShell hiện đại hơn. Cách ổn định để tạo UTC timestamp có offset tường minh trên cả 5.1 và 7+ là `[DateTimeOffset]::UtcNow.ToString('o')`.

**Coi định dạng hiển thị và thời điểm nghiệp vụ là hai tầng riêng.** Đừng parse lại một chuỗi thời gian mất offset rồi đoán đó là UTC trên máy khác.

## 33. Python, Java và runtime ứng dụng có cơ chế riêng

| Công cụ/runtime | Cách chọn zone tường minh | Điều không nên mặc định |
|---|---|---|
| Unix `date` | `TZ=zone date` trên hệ hỗ trợ | Mọi executable đều đọc `TZ` |
| Python 3.9+ | `zoneinfo.ZoneInfo` | Máy nào cũng đã có tzdb |
| Java | `ZoneId`/`ZonedDateTime` | JVM và libc luôn chung tzdb |
| JavaScript có Intl | `Intl.DateTimeFormat` với `timeZone` | `TZ` là API portable cho mọi môi trường JS |
| .NET/PowerShell | `TimeZoneInfo`/`DateTimeOffset` | Windows và Unix luôn chung zone ID |
| Database server | Cài đặt time-zone của DB/session và kiểu timestamp | DB session giống time zone của shell client |

Ví dụ **Python 3.9+**, cần IANA data cho `America/New_York`:

```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

instant = datetime(2024, 11, 3, 6, 30, tzinfo=timezone.utc)
new_york = instant.astimezone(ZoneInfo("America/New_York"))
print(new_york.isoformat())  # 2024-11-03T01:30:00-05:00
```

Chương trình chọn zone bằng đối tượng rõ ràng, không cần sửa `TZ` global. Ở môi trường không có zoneinfo data (bao gồm một số Windows setup/container tối giản), có thể cần package dữ liệu `tzdata` tương ứng.

## 34. GNU `date` và BSD/macOS `date` không giống mọi tham số

```bash
# Phổ biến trên Unix:
date -u '+%Y-%m-%dT%H:%M:%SZ'

# GNU date hỗ trợ -d để parse một mốc thời gian:
# TZ=America/New_York date -d '2024-11-03T06:30:00Z' '+%Y-%m-%d %H:%M:%S %z'
```

`-d` là option của GNU `date`, **không phải cú pháp BSD/macOS date tương đương**. Trên macOS, `date` có những tùy chọn như `-j`, `-f`, `-r` tùy mục đích; phải kiểm tra manual của nền tảng đích.

Nếu cần parse ISO timestamp, chuyển nhiều time zones và xử lý DST trên Linux, macOS và Windows, một thư viện datetime có IANA/Windows-zone mapping rõ thường **dễ kiểm thử hơn** tập lệnh shell phụ thuộc nhiều option của `date`.

## 35. `LC_TIME` điều khiển cách viết; `TZ` điều khiển zone ở hệ hỗ trợ

`LC_TIME` liên quan ngôn ngữ/format ngày giờ, còn `TZ` liên quan time-zone conversion khi chương trình hỗ trợ:

```bash
LC_TIME=C TZ=UTC0 date '+%a %b %d %Y %H:%M:%S %z'
LC_TIME=C TZ=Asia/Ho_Chi_Minh date '+%a %b %d %Y %H:%M:%S %z'
```

Cùng locale `C` làm tên ngày/tháng dễ dự đoán, nhưng offset và giờ địa phương khác nhau. Ngược lại, đổi `LC_TIME` khi giữ `TZ` cố định có thể thay chữ hiển thị mà **không thay instant**.

`LANG`, `LC_ALL` và `LC_TIME` có precedence riêng của locale; không coi chúng là tên khác của `TZ`. Đặt `LANG=vi_VN.UTF-8` **không phải** cách chọn time zone Việt Nam.

## 36. Encoding và Unicode cũng không quyết định múi giờ

Một timestamp và giao diện có ít nhất bốn lựa chọn khác nhau:

1. **Instant và time zone:** mốc UTC, zone ID, offset đúng lịch.
2. **Định dạng:** `yyyy-MM-dd` hay `dd/MM/yyyy`.
3. **Ngôn ngữ:** tháng bằng tiếng Việt, Anh hoặc Nhật.
4. **Encoding:** UTF-8, UTF-16 hoặc legacy code page.

Sửa code page không tự làm `%z` thay đổi; sửa `TZ` không khôi phục file UTF-8 bị đọc sai. Trong dữ liệu có schema, dùng timestamp UTC/offset tường minh; tên tháng và thứ theo locale dành cho layer presentation.

Trên hệ có ký tự đa byte, đừng cắt chuỗi timestamp/localized date theo byte offset nếu dữ liệu có chữ Unicode. Muốn xử lý ngày giờ, hãy parse thành đối tượng thời gian trước khi format lại.

## 37. Container: múi giờ host và múi giờ trong image có thể khác

Một container có thể:

- Nhận environment `TZ` từ orchestrator.
- Có localtime mặc định UTC hoặc một zone được cấu hình.
- Thiếu `tzdata` nên một số IANA IDs không được chuyển đúng.
- Có `/etc/localtime` của image hoặc được mount theo policy.
- Chạy app dùng tzdb bundled riêng, không theo file OS.

Bởi vậy **host ở một time zone không chứng minh app trong container dùng cùng zone**. Và mount `/etc/localtime` hoặc cài tzdata cần cân nhắc tính portable, độ tin cậy, version và quyền truy cập.

Mẫu cấu hình minh họa, **không chạy Docker hay sửa máy**:

```text
Container job concept:
  TZ=UTC0                    # Environment của process, nếu runtime đọc
  application.timezone=UTC  # Cấu hình riêng nếu ứng dụng hỗ trợ
  log_timestamp=UTC         # Yêu cầu output có mốc rõ
```

Nếu app cần một IANA zone, hãy **đóng gói tzdb phù hợp và kiểm thử**. Đừng biến việc chọn zone trong container thành thay đổi time zone của host.

## 38. CI runners và reproducibility: đừng phụ thuộc local zone ngầm định

Một CI runner có thể chạy ở UTC dù laptop dev ở UTC+7. Một test so sánh string ngày/giờ local có thể pass trên máy dev và fail trên runner.

Ví dụ test định dạng UTC có scope hẹp:

```bash
LC_TIME=C TZ=UTC0 date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Khi test cần dữ liệu cố định, **đừng dùng “now” làm expected value tuyệt đối**. Hãy sử dụng một instant cho trước, một zone ID xác định và một runtime có tzdb được kiểm soát. Ghi rõ bản time-zone data khi test nhạy với các thay đổi luật DST.

Nếu job chạy trên PowerShell, dùng `DateTimeOffset` với UTC và zone conversion explicit. Đừng tin rằng `$env:TZ` có semantics tương tự Bash trên Windows CI runner.

## 39. SSH: máy local và máy remote không mặc nhiên dùng cùng zone

Khi bạn chạy:

```bash
# Ví dụ minh họa một lệnh SSH, không chạy nếu chưa có host được phép:
# ssh example-host 'date "+%Y-%m-%d %H:%M:%S %z"'
```

`date` được thực thi **ở remote host**, nên nó có thể dùng time zone và tzdb của **remote process**, không phải của terminal local. Việc local shell có `TZ=Asia/Ho_Chi_Minh` không bảo đảm biến ấy được SSH forward tới remote session.

SSH có cấu hình cho phép/không cho phép forward biến môi trường như `SendEnv`/`AcceptEnv`, nhưng hành vi cụ thể thuộc chính sách client/server. **Đừng tự giả định `TZ` đã được chuyển**; tốt hơn là chọn zone trong command đích hoặc yêu cầu output UTC rõ ràng.

Cho log hệ thống phân tán, so sánh timestamps **UTC cùng định dạng**, không so hai chuỗi `date` local chưa kèm offset.

## 40. Cron và scheduled jobs có hai câu hỏi múi giờ khác nhau

Với một scheduled job kiểu cron, cần hỏi:

1. **Scheduler tính lịch kích hoạt theo zone nào?**
2. **Process job sau khi được kích hoạt hiển thị/chuyển thời gian theo zone nào?**

Hai câu trả lời có thể khác nhau. Việc đặt `TZ=UTC0` trong command **được chạy** có thể làm output của `date` là UTC, nhưng **không nhất thiết làm giờ cron kích hoạt được tính theo UTC**.

Một số triển khai cron có hỗ trợ biến `CRON_TZ` để chọn time zone cho biểu thức lịch; nhiều implementation khác có quy tắc riêng hoặc không hỗ trợ. **Không coi `CRON_TZ` là chuẩn universal** khi viết crontab.

Đối với job thực tế, cần ghi cả **scheduler implementation/version** và vùng thời gian của lịch, rồi test hành vi qua thời điểm chuyển DST.

## 41. Systemd timers và services: chọn đúng tầng cấu hình

Trên hệ dùng systemd, service unit và timer unit phục vụ các mục đích riêng:

- **Service:** môi trường và command process thực sự chạy.
- **Timer:** lịch kích hoạt, kể cả các biểu thức calendar.
- **System local zone/clock:** có thể ảnh hưởng cách timer calendar được diễn giải khi không khai báo zone.
- **Application:** có thể dùng zone được cấu hình explicit, khác zone của timer.

Ví dụ service cấu hình biến environment (minh họa, không deploy):

```ini
[Service]
Environment="TZ=UTC0"
ExecStart=/usr/local/bin/example-worker
```

Điều này chỉ cho process service một environment variable, **không phải bảo đảm timer của systemd kích hoạt lúc UTC như mong muốn**, và không chứng minh app dùng `TZ` nếu runtime của nó không hỗ trợ.

Systemd có cú pháp calendar và khả năng định nghĩa time zone theo phiên bản; phải kiểm tra đúng manual của systemd được triển khai, nhất là lúc DST thay đổi. Không sửa system-wide timer/timezone trong bài thực hành.

## 42. Windows Task Scheduler: không phải PowerShell profile

Windows Task Scheduler có logic lịch và vùng giờ liên quan OS/schedule configuration. Một PowerShell script chạy trong task có thể tạo timestamp UTC bằng `DateTimeOffset` hoặc convert bằng `TimeZoneInfo`, nhưng các lời gọi ấy **không thay đổi** thời điểm task được scheduler kích hoạt.

Điều quan trọng:

- Xác định task trigger được lưu/diễn giải với time zone và DST semantics nào.
- Xác định user account/host chạy task, vì môi trường khác terminal cá nhân.
- Đừng dựa vào profile PowerShell hoặc `$env:TZ` của tab đang mở để suy lịch task.
- Kiểm tra hành vi khi máy sleep/wake hoặc bỏ lỡ trigger (theo cấu hình scheduler).
- Bản ghi sự kiện và log nên chứa UTC instant, kể cả khi UI scheduler hiển thị local time.

**Hai bài toán phải kiểm thử riêng:** “task chạy lúc nào” và “task ghi thời gian theo zone nào”.

## 43. DST gap: một giờ địa phương không hề tồn tại

Ví dụ `America/New_York` bắt đầu DST vào **ngày 10/03/2024**. Khi đồng hồ chuyển từ khoảng `01:59:59` lên `03:00:00`, thời gian địa phương như `2024-03-10 02:30` **không tồn tại** theo quy tắc zone ngày đó.

```text
America/New_York, 2024-03-10:
01:59:59 -05:00
03:00:00 -04:00

Không có local time 02:30 trong khoảng chuyển này.
```

Nếu ứng dụng nhận input “02:30 giờ New York ngày đó”, nó phải có chính sách:

- Từ chối local time không hợp lệ và yêu cầu người dùng chọn lại.
- Dịch tới instant hợp lệ kế tiếp theo hợp đồng đã tài liệu hóa.
- Chọn quy tắc domain-specific có căn cứ (lịch hẹn, giao dịch, vận hành).

Không tự **bù một giờ** mà không nói cho người dùng biết, vì thao tác ấy làm thay đổi ý nghĩa thời gian mà họ chọn.

## 44. DST fold: một giờ địa phương xuất hiện hai lần

Vào **ngày 03/11/2024** tại New York, đồng hồ trở lại từ DST về standard time, nên local time `01:30` xuất hiện hai lần:

```text
2024-11-03 01:30 -04:00 = 2024-11-03T05:30:00Z
2024-11-03 01:30 -05:00 = 2024-11-03T06:30:00Z
```

Hai giá trị local date/time trông **giống hệt nếu bỏ offset**, nhưng là **hai instants cách nhau một giờ**.

Khi lưu một lần check-in, sự kiện giao dịch hoặc log, chỉ ghi `2024-11-03 01:30` và `America/New_York` **chưa đủ** để nhận diện instant: cần offset, phân biệt fold hoặc quy tắc lựa chọn rõ ràng.

Đây là lý do một database dùng timestamp UTC/offset + zone metadata phù hợp an toàn hơn việc lưu local string không ngữ cảnh.

## 45. Không cộng `24 giờ` để luôn có “cùng giờ ngày mai”

Hai phép toán khác nhau:

- “Sau **24 giờ thực**”: tăng một khoảng thời gian cố định.
- “**09:00 sáng ngày mai** ở một time zone”: tăng một ngày dân sự, sau đó xác định offset tại ngày mới.

Khi DST thay đổi, một ngày lịch có thể tương ứng **23 hoặc 25 giờ** trong local time. Không dùng `+ 86400 seconds` nếu nghiệp vụ là “ngày kế tiếp lúc 09:00 địa phương”.

Ví dụ reminder hàng ngày lúc 09:00 New York nên lưu **zone ID + local scheduled time**, không chỉ một offset cố định từ lần chạy đầu tiên. Lịch cần tính theo time-zone rules ở các ngày tương lai.

## 46. Mỗi thời điểm cần một ngữ nghĩa rõ: instant, local deadline hay duration?

| Nhu cầu | Dạng dữ liệu phù hợp | Điều phải tránh |
|---|---|---|
| Timestamp sự kiện đã xảy ra | UTC instant/offset-aware timestamp | Local text không offset |
| Cuộc họp vào giờ địa phương | Local date/time + zone ID + DST policy | Chỉ lưu `+07:00` nếu zone có thể đổi |
| Hết hạn token sau 30 phút | Instant + duration, dùng clock đúng | Local DST arithmetic |
| Báo cáo “ngày kinh doanh” | Business zone + date boundary | Cắt UTC day theo nửa đêm một cách mù quáng |
| Cron mỗi ngày lúc 02:30 | Scheduler zone + gap/fold policy | Giả định ngày nào cũng có 02:30 |
| Lịch sử giao dịch theo pháp lý | UTC instant + zone context, nguồn tzdb | Viết tắt `CST`/`EST` mơ hồ |
| Timeout process | Monotonic clock theo runtime khi có | Đo timeout chỉ bằng local wall clock |

**Một time zone không phải timer.** Để đo duration hoặc timeout, ưu tiên nguồn clock monotonic khi API hỗ trợ, vì đồng hồ wall time có thể bị hiệu chỉnh bởi NTP hoặc thay đổi quản trị.

## 47. Không dùng viết tắt múi giờ làm dữ liệu định danh

Các viết tắt như `CST` có thể là Central Standard Time, China Standard Time hoặc cách dùng khác; `IST` cũng mơ hồ. `EST` trong tên Windows còn có thể không mô tả offset đang hiệu lực khi DST.

Trong dữ liệu trao đổi:

- Dùng **UTC offset dạng số** để mô tả instant cụ thể, như `+07:00`.
- Dùng **IANA ID** (hoặc Windows ID cùng mapping document rõ) nếu cần quy tắc địa phương.
- Dùng **UTC instant** để ghép log phân tán và xử lý thứ tự thời gian.
- Không dùng text do `date +%Z` in ra làm khóa duy nhất để convert lại.

Một label thân thiện như “Giờ Việt Nam” có thể xuất hiện ở giao diện, nhưng dữ liệu vẫn cần **zone ID** để có thể diễn giải lại.

## 48. `TZ` là input cấu hình: phải kiểm soát độ tin cậy

Nếu cho phép người dùng chọn múi giờ, hãy giới hạn vào **tập zone IDs được phép** và xác minh zone có trong dữ liệu của runtime. Đừng ghép trực tiếp một giá trị `TZ` không tin cậy vào đường dẫn file, shell source text hoặc lệnh thay cấu hình OS.

Trên một số Unix libraries, `TZ` còn có dạng tra một file timezone data hoặc dùng tiền tố `:` với semantics implementation-specific. **Dấu `/` tự nó không sai** vì các IANA IDs hợp lệ như `Asia/Ho_Chi_Minh` có dùng dấu này; vấn đề là để input tùy ý chọn **đường dẫn file, tiền tố đặc biệt hoặc command source** ngoài danh sách được duyệt. Hãy dùng allowlist ID cụ thể và không tự ghép dữ liệu thành code.

Trong script:

```bash
# Giữ lựa chọn ở dạng danh sách cố định, không chạy eval:
(
show_time_in_zone() {
  local requested_zone=${1-} tz_value
  case $requested_zone in
    UTC)                tz_value=UTC0 ;;
    Asia/Ho_Chi_Minh)   tz_value=Asia/Ho_Chi_Minh ;;
    America/New_York)   tz_value=America/New_York ;;
    *) printf 'Zone khong duoc phep\n' >&2; return 2 ;;
  esac

  TZ="$tz_value" date '+%Y-%m-%d %H:%M:%S %z'
}

show_time_in_zone UTC
)
```

Đây là allowlist mang tính hướng dẫn. Nếu runtime không có dữ liệu zone ID, vẫn cần kiểm tra/cài tzdb theo deployment. **Allowlist làm giảm bề mặt đầu vào, không tự xác minh toàn bộ hệ thống**.

## 49. Cẩn thận với input local time thiếu zone hoặc offset

Đoạn text `2024-11-03 01:30` **không tự chứa instant**. Muốn diễn giải, cần hỏi:

- Giờ này được ghi theo UTC, local zone người dùng hay business zone?
- Nếu là local time, zone ID nào đã được sử dụng?
- Nếu vào khoảng DST fold, đây là lần đầu hay lần thứ hai của 01:30?
- Nếu vào DST gap, có chính sách reject/shift nào?
- Nếu dữ liệu đến từ máy khác, có offset/zone metadata và tzdb/version đáng tin không?

**Đừng gán `Z` vào một timestamp local chỉ để parser chấp nhận.** Điều đó âm thầm đổi thời điểm được ghi nhận.

Nếu hệ thống nhận nhiều nguồn, chuẩn hóa instant tại **ranh giới nhập liệu** và lưu riêng local zone nghiệp vụ khi cần tính lịch tương lai.

## 50. Thực hành A — so sánh UTC và Việt Nam mà không thay đổi OS

Trên Unix có `date` và zoneinfo cho Việt Nam:

```bash
printf '%s\n' 'UTC:'
TZ=UTC0 date '+%Y-%m-%d %H:%M:%S %z (%Z)'

printf '%s\n' 'Asia/Ho_Chi_Minh:'
TZ=Asia/Ho_Chi_Minh date '+%Y-%m-%d %H:%M:%S %z (%Z)'
```

Quan sát giờ địa phương và `%z`. Tại các thời điểm hiện hành, zona Việt Nam thường cho `+0700`, còn UTC cho `+0000`. Dòng `%Z` có thể khác giữa runtime, vì vậy **không yêu cầu output chính xác của chữ viết tắt**.

**Hỏi:** `TZ=...` đã đổi cấu hình time zone của host chưa? **Chưa**; chỉ có environment của mỗi invocation `date` được thiết lập.

## 51. Thực hành B — thử `export TZ` nhưng không làm bẩn shell cha

```bash
printf 'Parent before: <%s>\n' "${TZ-}"

(
  export TZ=UTC0
  date '+Subshell time: %Y-%m-%d %H:%M %z'
)

printf 'Parent after: <%s>\n' "${TZ-}"
```

**Kỳ vọng:** giá trị `TZ` của parent trước và sau là cùng một string (hoặc cùng trạng thái không đặt), mặc dù `date` bên trong subshell dùng UTC.

Nhiệm vụ: thay `UTC0` thành `Asia/Ho_Chi_Minh` trong **subshell**, dự đoán output sẽ thay ở đâu. Không cần chạm `/etc/localtime`.

## 52. Thực hành C — quan sát kiểu format và offset

```bash
TZ=UTC0 date '+Y=%Y M=%m D=%d h=%H m=%M s=%S z=%z Z=%Z'
TZ=Asia/Ho_Chi_Minh date '+Y=%Y M=%m D=%d h=%H m=%M s=%S z=%z Z=%Z'
```

Các format codes `%Y`, `%m`, `%d`, `%H`, `%M`, `%S` là thành phần lịch và giờ địa phương; `%z` là numeric offset, `%Z` là nhãn zone/viết tắt.

**Nhiệm vụ:** xác định trường nào có thể cho thấy time zone khác nhau khi người xem ở cùng một instant. Vì sao tên `Z` không nên dùng làm IANA ID để tra lịch DST?

## 53. Thực hành D — quan sát dấu ngược trong POSIX TZ

Trên một implementation Unix hiểu POSIX `TZ`:

```bash
TZ=UTC0  date '+%z'
TZ=UTC-7 date '+%z'
TZ=UTC+7 date '+%z'
```

**Kỳ vọng điển hình:** `+0000`, `+0700` và `-0700`. Nhớ rằng đây là **quy tắc dấu POSIX**, không phải ký pháp ISO 8601 `UTC+07:00`.

Bài chỉ nhằm chỉ ra **dấu ngược rất dễ gây lỗi**; khi cần time zone Việt Nam, dùng IANA ID ở hệ có tzdb thích hợp thay vì chọn `UTC-7` làm mã định danh nghiệp vụ.

## 54. Thực hành E — cố định instant bằng GNU `date`

Bài này yêu cầu **GNU date** và tzdb có New York:

```bash
TZ=UTC0 date -d '2024-11-03T06:30:00Z' '+%Y-%m-%d %H:%M:%S %z'
TZ=America/New_York date -d '2024-11-03T06:30:00Z' '+%Y-%m-%d %H:%M:%S %z'
```

**Kỳ vọng:**

```text
2024-11-03 06:30:00 +0000
2024-11-03 01:30:00 -0500
```

Lệnh `-d` không có cùng nghĩa trên BSD/macOS `date`. Với máy không có GNU date, hãy dùng thư viện timezone của runtime hoặc chỉ đọc phân tích; đừng cài phần mềm trên máy thật chỉ để vượt qua bài thực hành.

**Hỏi:** hai dòng có đang biểu diễn hai instants khác nhau không? **Không**; cùng một instant với hai cách render.

## 55. Thực hành F — PowerShell tạo UTC timestamp ổn định

Chạy trong Windows PowerShell 5.1 hoặc PowerShell 7+:

```powershell
$instant = [DateTimeOffset]::UtcNow
Write-Output "UTC timestamp: $($instant.ToString('o'))"

$localZone = [TimeZoneInfo]::Local
Write-Output "Runtime local zone: $($localZone.Id)"
```

Không có thao tác ghi registry, thay timezone Windows hoặc sửa `$env:TZ`. Thử lệnh ở PowerShell trên Windows và Linux, ghi nhận **ID có thể khác kiểu**.

**Hỏi:** một runtime có local zone ID `UTC` thì kết quả `UtcNow` có trở nên “UTC hơn” không? Không; `UtcNow` vốn được định nghĩa theo UTC bất kể local zone.

## 56. Thực hành G — PowerShell chuyển một instant sang zone đã chọn

```powershell
$instant = [DateTimeOffset]::Parse(
    '2024-11-03T06:30:00+00:00',
    [Globalization.CultureInfo]::InvariantCulture
)
$utcZone = [TimeZoneInfo]::FindSystemTimeZoneById('UTC')

$converted = [TimeZoneInfo]::ConvertTime($instant, $utcZone)
Write-Output "UTC: $($converted.ToString('o'))"
```

Bài cơ bản chọn UTC để portable hơn. Khi môi trường có IANA tzdb hoặc Windows zone data, người học có thể **chọn từ danh sách ID thực sự được hỗ trợ** để thử `America/New_York` hoặc `Eastern Standard Time`.

Không thử `FindSystemTimeZoneById` với một giá trị random rồi tự cho rằng kết quả fallback local là đúng. Nếu ID không có, xử lý exception rõ, không thay thế bằng một offset do đoán.

## 57. Thực hành H — chọn DST fold tường minh bằng Python (tùy chọn)

Bài này dùng Python 3.9+ và `zoneinfo`; chỉ thực hiện tính toán trong bộ nhớ:

```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ny = ZoneInfo("America/New_York")
first = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=0)
second = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=1)

print(first.astimezone(timezone.utc).isoformat())
print(second.astimezone(timezone.utc).isoformat())
```

Kỳ vọng:

```text
2024-11-03T05:30:00+00:00
2024-11-03T06:30:00+00:00
```

**Điểm học:** hai local times cùng chuỗi `2024-11-03 01:30` có thể được ánh xạ sang hai UTC instants khác nhau. Trong Python, `fold` giúp phân biệt hai lần xuất hiện ở thời điểm DST quay lại; không tự suy ra lựa chọn này từ chuỗi ngày giờ không offset.

## 58. Bảng chẩn đoán lỗi `TZ` và múi giờ chương trình

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `TZ=Asia/Ho_Chi_Minh date` vẫn ra UTC | Thiếu tzdb, ID không được hỗ trợ hoặc libc fallback | Kiểm tra tzdata/runtime, môi trường và zone availability |
| `TZ=UTC+7` ra giờ trái kỳ vọng | POSIX TZ có dấu ngược ISO offset | Dùng IANA ID hoặc hiểu `UTC-7` đúng ngữ nghĩa POSIX |
| `date -u` khác `date` 7 giờ | Một lệnh render UTC, lệnh kia local zone | So `%z`, không sửa đồng hồ hệ thống |
| `date +%Z` trả tên lạ | Zone abbreviation/locale implementation-specific | Không coi `%Z` là IANA ID |
| Shell mới thấy `TZ`, daemon cũ không thấy | Process đã chạy có environment riêng | Cấu hình đúng launcher, reload/restart theo hợp đồng |
| App không đổi giờ sau `export TZ` | App không đọc TZ hoặc cache local zone | Chọn explicit zone API, xem runtime cache |
| `unset TZ` vẫn là UTC | Default OS local zone hiện là UTC | Kiểm tra OS zone; không coi unset nghĩa giờ máy cá nhân |
| `TZ=''` khác unset | Cách triển khai đối xử với giá trị rỗng khác nhau | Dùng unset hoặc API rõ ràng |
| Cùng IANA ID nhưng hai máy khác offset | tzdb versions khác, fallback hoặc sai instant | Kiểm tra tzdata và instant cụ thể |
| Container thiếu `America/New_York` | Image không có zoneinfo package | Bổ sung tzdb đúng image và test |
| Host dùng UTC+7 nhưng container UTC | Process/container config độc lập | Query bên trong container, không đoán từ host |
| SSH output khác terminal local | Lệnh chạy ở remote host, env không được forward | Chọn TZ ở remote process hoặc output UTC |
| CI pass/fail theo múi giờ | Test dùng local wall time hoặc “now” | Dùng instant cố định, explicit zone |
| Crontab kích hoạt theo giờ sai | Scheduler zone khác job environment | Kiểm tra cron implementation/`CRON_TZ` và lịch DST |
| App log UTC nhưng scheduler chạy local | Hai tầng chọn time zone riêng | Tách lịch kích hoạt và format log |
| Cron 02:30 bị bỏ qua ngày DST | Local time đó không tồn tại | Định nghĩa gap policy hoặc giờ ít nhạy |
| Event 01:30 có hai records | DST fold tạo hai instants | Lưu UTC instant/offset/fold metadata |
| “Ngày mai 09:00” bị lệch giờ | Cộng 86400 s qua DST | Tính lịch civil date + zone rules |
| `Get-Date` PowerShell không theo `$env:TZ` | .NET/Windows không bảo đảm semantics TZ | Dùng `TimeZoneInfo` explicit |
| `FindSystemTimeZoneById` báo không tìm được | Dùng IANA ID nơi chỉ hỗ trợ Windows ID hoặc thiếu data | Query IDs được runtime nhận diện |
| Windows ID có chữ Standard vẫn áp dụng DST | Tên ID không mô tả offset mọi thời điểm | Dùng `ConvertTime`, không tự áp offset |
| `tzutil` không tồn tại trên Linux | Windows-only utility | Dùng API/utility của OS đích |
| `timedatectl` lỗi trong container | Không có systemd hoặc D-Bus service | Kiểm tra local zone bằng API/OS phù hợp |
| `date -d` báo invalid option trên macOS | GNU date syntax không portable sang BSD | Dùng BSD options hoặc datetime library |
| `%N` trả ký tự lạ trên BSD | Format fractional seconds không portable | Không phụ thuộc `%N` cho script cross-platform |
| Giờ đúng nhưng tên tháng sai ngôn ngữ | Locale/`LC_TIME` khác | Sửa locale/format, không đổi TZ |
| File log hiển thị chữ lỗi Unicode | Encoding/code page khác | Chọn UTF-8/schema, không sửa timezone |
| Timestamp `...Z` nhưng thực là local | Gắn `Z` vào chuỗi không convert UTC | Convert UTC thật trước khi format |
| Timeout kéo dài/bị ngắn khi chỉnh clock | Đo duration bằng wall clock | Dùng monotonic timing API |
| Lịch định kỳ lệch sau chính sách mới | tzdb cũ hoặc future rules thay đổi | Update tzdb/runtime và recalculation plan |
| Trích `TZ` từ input làm đọc file lạ | Input không được giới hạn, implementation cho file-based TZ | Allowlist zone ID, không truyền raw path |
| Hai dòng `date +%s` khác 1 giây | Hai lệnh chạy ở hai thời điểm khác | Capture một instant nếu cần so tuyệt đối |

**Thứ tự chẩn đoán hữu ích:** xác định **instant** → xác định **process/runtime nào** thực thi phép chuyển → xem **zone ID/`TZ`/OS default** mà nó thật dùng → xác minh **tzdb version** → kiểm tra **offset tại instant đó** → cuối cùng kiểm tra **locale/encoding/formatter**.

## 59. Checklist thiết kế chương trình và script xử lý thời gian

1. **Định nghĩa dữ liệu cần biểu diễn:** instant, local civil time, offset, zone ID hay duration.
2. **Không lấy `+07:00` làm thay thế IANA zone ID** nếu cần quy tắc lịch sử/tương lai.
3. **Dùng tên IANA rõ ràng** trên runtime hỗ trợ; trên Windows kiểm tra Windows ID/mapping.
4. **Không dùng viết tắt như `CST` làm định danh duy nhất**.
5. **Phân biệt POSIX `TZ` với ISO 8601 offset**: dấu có thể ngược.
6. **Không đổi system time zone chỉ để render một command**; dùng scope process hoặc API explicit.
7. **Không coi `TZ` là tiêu chuẩn universal cho mọi chương trình**; kiểm tra runtime thực tế.
8. **Nhớ process mới mới kế thừa environment mới**, process cũ có thể cache.
9. **Dùng subshell/assignment-prefix** để giới hạn thử nghiệm Bash.
10. **Khi dùng PowerShell, ưu tiên `DateTimeOffset` và `TimeZoneInfo`** cho chuyển đổi tường minh.
11. **Không giả định Windows PowerShell 5.1 và PowerShell 7+ có cùng timezone API/ID mapping**.
12. **Xử lý time zone ID không tồn tại bằng lỗi rõ ràng**, không fallback local âm thầm.
13. **Đóng gói/định phiên bản tzdb** cho container và môi trường tái lập.
14. **Phân biệt time zone OS với time zone của container, SSH và CI**.
15. **Phân biệt time zone scheduler với environment của job**.
16. **Không coi `TZ` trong process job là lệnh sửa múi giờ cron trigger**.
17. **Test các ngày DST gap và DST fold** cho lịch ở vùng có DST.
18. **Có chính sách cho giờ local không tồn tại hoặc mơ hồ** trước khi nhận lịch.
19. **Không dùng cộng cố định 86400 giây thay cho một ngày lịch** khi yêu cầu “cùng giờ địa phương ngày sau”.
20. **Dùng monotonic clock cho timeout/duration** nếu runtime có hỗ trợ.
21. **Lưu timestamp của event theo UTC/offset-aware**, giữ business zone metadata khi cần.
22. **Ghi UTC instant rõ trong log**, không chỉ ghi `%Z` hoặc local time string.
23. **Không gắn `Z` cho local time chưa chuyển UTC**.
24. **Không dùng `%DATE%`, locale month name hoặc timestamp thiếu offset làm format giao tiếp máy**.
25. **Tách `LC_TIME`/`LANG` với `TZ`**, và tách encoding khỏi time-zone selection.
26. **Tránh sử dụng option GNU `date -d` trong script tuyên bố portable BSD/macOS**.
27. **Xác minh `date +%s` chỉ là epoch**, không thay đổi do offset cho cùng instant.
28. **Không để `TZ` lấy arbitrary file path từ input**, giới hạn allowlist nếu ứng dụng hỗ trợ cấu hình zone.
29. **Không log environment đầy đủ nếu có secret**, kể cả khi chỉ đang tìm `TZ`.
30. **Khi DST law/tzdb thay đổi**, có kế hoạch cập nhật lịch tương lai và regression tests.
31. **Dùng ví dụ kiểm thử với instant cố định**, không assert giờ hiện tại trong unit test.
32. **Kiểm tra output trên các OS/runtime thực tế** và ghi rõ giới hạn.
33. **Không sửa OS clock/NTP để điều chỉnh timezone hiển thị**.
34. **Mọi thay đổi quản trị zone phải có scope, quyền, kiểm thử và rollback**.
35. **Tài liệu hóa câu hỏi “chương trình đang dùng múi giờ nào”** dựa trên bằng chứng process và API, không chỉ tên máy.

## 60. Câu hỏi tự kiểm tra

1. `UTC`, `UTC offset` và `time zone` khác nhau thế nào?
2. Thay `TZ` cho một lệnh có làm đồng hồ hệ thống chạy nhanh hơn không?
3. Vì sao `Asia/Ho_Chi_Minh` khác khái niệm offset `+07:00`?
4. Múi giờ nào có thể chứa các quy tắc đổi offset theo mùa?
5. `%Z` từ `date` có phải IANA zone ID không?
6. `TZ=UTC0` thường có nghĩa gì trong POSIX environments?
7. `TZ=UTC+7` theo POSIX giống hay ngược `+07:00` ISO?
8. Tại sao `TZ=UTC-7` trong POSIX thường ứng với UTC+7?
9. `TZ=America/New_York` có cần file dữ liệu zone không?
10. Vì sao `TZ=... command` không đổi biến shell cha?
11. `export TZ=...` có làm process đã chạy tự cập nhật không?
12. Khi `TZ` unset, chương trình có luôn dùng UTC không?
13. `TZ=''` có được bảo đảm giống unset trên mọi implementation không?
14. `date -u` đổi system clock hay chỉ chọn cách hiển thị?
15. `date +%s` có đổi thêm 7 giờ vì `TZ=Asia/Ho_Chi_Minh` không?
16. `%z` và `%Z` từ `date` khác nhau thế nào?
17. Tại sao không gắn chữ `Z` vào một timestamp local không qua UTC conversion?
18. Vì sao cùng IANA ID có thể có kết quả khác giữa hai container?
19. `/etc/localtime` có luôn là symlink không?
20. `timedatectl` có chạy được trong mọi Linux container không?
21. `tzutil /g` đọc thông tin gì, dùng trên OS nào?
22. Windows ID nào thường dùng cho vùng Việt Nam?
23. `Eastern Standard Time` của Windows có loại bỏ DST không?
24. Trên PowerShell, `[TimeZoneInfo]::Local` biểu thị điều gì?
25. Vì sao `$env:TZ` không bảo đảm `Get-Date` trên Windows dùng giờ Việt Nam?
26. API .NET nào giúp convert một `DateTimeOffset` sang một zone rõ?
27. Vì sao `FindSystemTimeZoneById` có thể không nhận IANA ID trên runtime đích?
28. `[DateTimeOffset]::UtcNow.ToString('o')` có phụ thuộc local zone không?
29. `DateTimeKind.Unspecified` có được tự coi là UTC không?
30. `LANG=vi_VN.UTF-8` có phải cách chọn múi giờ Việt Nam không?
31. `LC_TIME` làm gì so với `TZ`?
32. Vì sao GNU `date -d` không nên xuất hiện trong script tuyên bố chạy portable trên macOS?
33. Vì sao SSH remote command có thể in giờ khác local terminal?
34. Đặt `TZ=UTC0` trong cron job có chắc làm cron trigger theo UTC không?
35. `CRON_TZ` có được mọi cron implementation hỗ trợ không?
36. Timer calendar và environment của systemd service giải quyết những vấn đề gì khác nhau?
37. DST gap là gì? Cho ví dụ local time không tồn tại.
38. DST fold là gì? Cho ví dụ hai local times giống nhau nhưng khác UTC.
39. Vì sao “ngày mai 09:00” khác “sau 24 giờ” qua một lần đổi DST?
40. Khi nào nên dùng monotonic clock thay vì local wall-clock time?
41. Nếu API nhận `2024-11-03 01:30` ở New York, còn thiếu thông tin gì?
42. Vì sao viết tắt `CST` là một zone identifier tồi?
43. Vì sao container có `TZ` nhưng thiếu tzdb có thể cho kết quả sai?
44. Khi lịch địa phương tương lai bị đổi luật DST, dữ liệu cần cập nhật thế nào?
45. Vì sao unit test không nên assert một string “giờ hiện tại” local time?
46. Múi giờ trong một process và múi giờ OS có phải cùng phạm vi cấu hình không?
47. Nếu app tự dùng UTC, chỉnh `TZ` của container có bắt buộc đổi log của app không?
48. Vì sao không nên lấy `TZ` trực tiếp từ input làm arbitrary file/path?
49. Cần phân biệt những lớp nào khi lỗi hiển thị vừa sai giờ vừa sai tiếng Việt có dấu?
50. Nêu quy trình xác minh zone thực sự được một process dùng.

**Đáp án định hướng:** (1) hệ quy chiếu, độ lệch tại instant, tập quy tắc vùng; (2) không; (3) ID chứa quy tắc lịch sử/tương lai; (4) vùng có DST; (5) không; (6) UTC không DST theo rule POSIX; (7) dấu ngược; (8) POSIX offset là số cộng vào local để ra UTC; (9) trên hệ IANA thường cần tzdb; (10) environment assignment có scope command; (11) không; (12) không, dùng default runtime/OS; (13) không; (14) chỉ cách date biểu diễn/đọc UTC; (15) không, chỉ có chênh lệch thời gian gọi; (16) số offset so với tên/viết tắt; (17) tạo timestamp sai nghĩa; (18) tzdb/runtime khác; (19) không; (20) không; (21) system zone ID trên Windows; (22) `SE Asia Standard Time`; (23) không; (24) local zone theo .NET runtime; (25) runtime/Windows không có contract chung; (26) `TimeZoneInfo.ConvertTime`; (27) mapping/OS/tzdb khác; (28) không; (29) không; (30) không; (31) định dạng/ngôn ngữ so với conversion rules; (32) option GNU không đồng nghĩa BSD date; (33) process/env/tzdb ở remote; (34) không; (35) không; (36) lịch kích hoạt so với môi trường của process; (37) New York 2024-03-10 02:30; (38) New York 2024-11-03 01:30 ở `-04:00` và `-05:00`; (39) ngày lịch có thể 23/25 giờ; (40) timeout/duration; (41) offset hoặc fold/disambiguation policy; (42) mơ hồ; (43) runtime không có quy tắc zone; (44) update tzdb và tính lại schedule; (45) nondeterministic và lệ thuộc zone; (46) không; (47) không; (48) rủi ro file-based TZ/traversal và injection qua command source; (49) instant/zone/locale/encoding; (50) identify process → API/runtime → env/explicit zone/OS default → tzdb → offset for instant → locale/format.

## 61. Bảng tham chiếu nhanh theo môi trường

| Cần làm | Bash/Unix | PowerShell/.NET | Ghi nhớ |
|---|---|---|---|
| In UTC tức thời | `date -u '+%Y-%m-%dT%H:%M:%SZ'` | `[DateTimeOffset]::UtcNow.ToString('o')` | Không sửa OS time zone |
| In local time hiện tại | `date '+%Y-%m-%d %H:%M:%S %z'` | `[DateTimeOffset]::Now.ToString('o')` | Offset ở instant hiện tại |
| Chọn zone cho một command | `TZ=Asia/Ho_Chi_Minh date ...` | Dùng `TimeZoneInfo` explicit | Không có cú pháp chung mọi runtime |
| Xem system local zone | `timedatectl` nếu có / API OS | `tzutil /g` trên Windows | Chỉ đọc, không deploy |
| Dùng zone ID | IANA/tzdb trên Unix phổ biến | Windows ID hoặc IANA nếu runtime hỗ trợ | Test trên OS đích |
| Định dạng tiếng Anh ổn định | `LC_TIME=C ...` | InvariantCulture/format explicit | Locale không phải zone |
| Chuyển instant cố định | GNU `date -d` có giới hạn / datetime API | `TimeZoneInfo.ConvertTime` | Tránh tự cộng offset |
| Lịch chạy mỗi ngày | Scheduler zone và DST policy | Scheduler config và runtime zone | Time zone job ≠ time zone trigger |
| Debug container/CI | Kiểm tra env của **process** + tzdb | Query runtime/ID và app config | Đừng suy từ host |
| Kiểm thử DST | Instant cố định + zone data | Explicit zone conversion/test | Xử lý gap và fold |

## 62. Kết luận

`TZ` trên nhiều môi trường POSIX là một cách chỉ định **quy tắc local time conversion cho một process**; nó không phải nút đổi giờ toàn máy và không được mọi runtime Windows/PowerShell hỗ trợ giống nhau. Thời điểm UTC, offset của một instant và time zone ID có quy tắc lịch sử là **ba tầng thông tin khác nhau**. Locale và encoding là những tầng tiếp theo, ảnh hưởng trình bày nhưng không tự định nghĩa zone.

Khi viết shell script và chương trình tự động hóa, cách bền vững là: **lưu/trao đổi UTC instant rõ ràng, chuyển sang time zone explicit khi hiển thị hoặc tính lịch, kiểm soát tzdb và phạm vi environment, và kiểm thử các mốc DST quan trọng**. Với Bash, dùng `TZ=... command` hoặc subshell để thử không side effect; với PowerShell/.NET, dùng `DateTimeOffset` và `TimeZoneInfo` khi cần kết quả portable trong phạm vi API được hỗ trợ.

Hãy luôn đặt câu hỏi **“process nào, runtime nào, rule set nào, instant nào?”** trước khi kết luận một giờ hiển thị là đúng hay sai. Đó là nền tảng để giữ log, lịch chạy, kiểm thử và pipeline nhất quán dù chương trình vận hành trên Windows, Linux, container, SSH hay CI.
