# Đọc mô tả lệnh bằng `COMMAND` và đối chiếu khả năng máy chủ

## 1. Vấn đề: tài liệu nói có lệnh, nhưng máy chủ đang chạy có hỗ trợ không?

Redis là cơ sở dữ liệu khóa–giá trị có nhiều nhóm lệnh: thao tác String, Hash, Set, Sorted Set, Streams, TTL, giao dịch, quản trị và các lệnh do module bổ sung. Khi viết ứng dụng Java hoặc triển khai trên những môi trường Redis khác nhau, không nên suy ra khả năng của **máy chủ đang kết nối** chỉ từ phiên bản thư viện client hoặc từ tài liệu của một bản Redis khác.

Ví dụ, ứng dụng có thể dùng `GET` và `SET` trên Redis thông thường, nhưng `JSON.GET` chỉ khả dụng khi máy chủ cung cấp lệnh RedisJSON tương ứng. Một máy chủ khác có thể chưa hỗ trợ một biến thể cú pháp mới, hoặc người dùng hiện tại không có quyền gọi lệnh dù máy chủ nhận biết lệnh đó.

Nhóm lệnh **`COMMAND`** là cơ chế *tự mô tả lệnh* (command introspection) được Redis cung cấp qua chính kết nối Redis. Nó cho phép hỏi máy chủ về danh sách lệnh, số lượng lệnh, chữ ký, cờ, vị trí khóa và tài liệu lệnh (tùy phiên bản).

Sau bài học, người học có thể:

- Dùng `COMMAND INFO`, `COMMAND COUNT`, `COMMAND LIST` và `COMMAND DOCS` để tìm hiểu tập lệnh của một máy chủ.
- Đọc `arity`, `flags`, thông tin khóa và các trường mở rộng mà không nhầm lẫn giữa các phiên bản Redis.
- Dùng `COMMAND GETKEYS` hoặc `COMMAND GETKEYSANDFLAGS` để nhận diện khóa từ một lời gọi cụ thể.
- Đối chiếu sự hiện diện của lệnh với quyền ACL, cấu hình triển khai, module, Redis Cluster và yêu cầu của ứng dụng.

## 2. Các nhánh quan trọng của `COMMAND`

| Cú pháp | Câu hỏi cần trả lời | Lưu ý |
| --- | --- | --- |
| `COMMAND` | Máy chủ mô tả toàn bộ lệnh như thế nào? | Trả về tập metadata lớn; ít phù hợp để gọi lặp lại trong ứng dụng. |
| `COMMAND COUNT` | Máy chủ biết bao nhiêu lệnh? | Hữu ích để quan sát sơ bộ; **số lượng không chứng minh** lệnh cụ thể có sẵn. |
| `COMMAND INFO GET SET` | Máy chủ nhận biết `GET` và `SET` không, thuộc tính ra sao? | Dùng để kiểm tra một danh sách lệnh đã biết; tên không nhận diện được thường có phần tử `nil`/`null` tương ứng. |
| `COMMAND LIST` | Có những tên lệnh nào, có thể lọc theo tiêu chí nào? | Có từ Redis 7.0; hỗ trợ lọc theo mẫu, nhóm ACL hoặc module tùy cú pháp được hỗ trợ. |
| `COMMAND DOCS GET` | Máy chủ mô tả cách sử dụng `GET` ra sao? | Có từ Redis 7.0; cung cấp thông tin tài liệu, đối số và các thuộc tính bổ sung. |
| `COMMAND GETKEYS <lệnh> <đối số...>` | Trong lời gọi cụ thể, đối số nào là tên khóa Redis? | Cần truyền **lời gọi đầy đủ** của lệnh cần phân tích; không thực thi lời gọi đó. |
| `COMMAND GETKEYSANDFLAGS <lệnh> <đối số...>` | Những khóa nào được truy cập, với các cờ thao tác nào? | Có từ Redis 7.0; chi tiết hơn `GETKEYS`. |

Thử trên kết nối tới một Redis kiểm thử bằng `redis-cli`:

```redis
PING
INFO server
COMMAND COUNT
COMMAND INFO GET SET MGET
COMMAND INFO JSON.GET
```

Trong ví dụ, `INFO server` giúp nhận diện máy chủ/phiên bản triển khai (nếu được cấp quyền); các lệnh `COMMAND INFO` lấy metadata trực tiếp từ chính máy chủ ấy. `JSON.GET` chỉ là ví dụ để kiểm tra một lệnh bổ sung: nếu không được đăng ký, kết quả tra cứu sẽ không có metadata hợp lệ cho tên đó.

Có thể xem danh sách hoặc tài liệu trên máy chủ hỗ trợ Redis 7.0 trở lên:

```redis
COMMAND LIST
COMMAND LIST FILTERBY PATTERN "*get*"
COMMAND DOCS GET SET
```

Lệnh lọc theo mẫu cho biết các tên lệnh phù hợp với mẫu đang có trên máy chủ; nó không cho biết kết nối của ứng dụng đã có quyền thực thi các lệnh ấy hay chưa. Trên máy chủ cũ, hãy kiểm tra hỗ trợ trước khi dùng `COMMAND LIST`/`COMMAND DOCS`, và ưu tiên `COMMAND INFO` làm phương án tương thích.

## 3. Cách đọc phản hồi `COMMAND INFO`

Lấy metadata của ba lệnh phổ biến:

```redis
COMMAND INFO GET MGET SET
```

Redis trả về một phần tử metadata cho từng tên được hỏi, theo thứ tự tương ứng. Tùy phiên bản Redis và giao thức phản hồi RESP2/RESP3, cách client trình bày mảng, map và giá trị rỗng có thể khác nhau. Các trường nền tảng cần hiểu gồm:

| Trường | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| Tên lệnh | Tên mà máy chủ đăng ký, ví dụ `get`. | Xác định lệnh có được nhận diện. |
| `arity` | Số đối số tính **cả tên lệnh**. Số dương là đúng bằng số đó; số âm biểu thị số phần tử tối thiểu bằng trị tuyệt đối. | Phát hiện sơ bộ lệnh nhận số lượng tham số cố định hay biến đổi. |
| Command flags | Tập cờ như `readonly`, `write`, `admin`, `fast`, `blocking`, `movablekeys`... | Phân loại cách dùng và một số đặc tính cần chú ý; không thay cho tài liệu hành vi. |
| `firstkey`, `lastkey`, `keystep` | Cách xác định các đối số là khóa theo quy tắc vị trí đơn giản. | Hỗ trợ định tuyến và phân tích khóa đối với lệnh có cấu trúc đơn giản. |
| ACL categories | Các nhóm quyền như `@read`, `@write` hoặc nhóm khác tùy lệnh. | Đối chiếu chính sách ACL, nhưng không chứng minh người dùng đã có quyền. |
| Tips, key specifications | Mô tả bổ sung và cách phát hiện khóa linh hoạt hơn ở các phiên bản mới. | Ưu tiên key specifications nếu hệ thống cần xử lý lệnh phức tạp. |
| Subcommands | Metadata của các lệnh con, khi máy chủ cung cấp. | Cần kiểm tra đúng lệnh con thay vì chỉ thấy lệnh gốc. |

**Ví dụ về `arity`:**

- `GET key` có `arity = 2`: một tên lệnh và một tên khóa.
- `MGET key [key ...]` có `arity = -2`: tối thiểu hai phần tử, gồm tên lệnh và ít nhất một khóa.
- `SET key value [tùy chọn...]` có `arity = -3`: tối thiểu tên lệnh, khóa và giá trị.

Như vậy, `arity = -3` **không** có nghĩa là lệnh được nhận đúng ba tham số; nó chỉ nêu số lượng phần tử tối thiểu. Những tổ hợp hợp lệ giữa các tùy chọn như `NX`, `XX`, `EX`, `PX` phải được đối chiếu với tài liệu lệnh và phiên bản máy chủ.

Với quy tắc khóa đơn giản, `firstkey = 1`, `lastkey = 1`, `keystep = 1` có thể hiểu là đối số thứ nhất sau tên lệnh là khóa. Đối với `MGET`, danh sách khóa trải từ đối số khóa đầu tiên đến cuối lời gọi. Chỉ số trong metadata bắt đầu từ **đối số sau tên lệnh**, còn `arity` lại **tính cả tên lệnh**; đây là khác biệt dễ gây lỗi khi tự viết bộ phân tích.

Ở một số lệnh như `EVAL`, vị trí và số khóa phụ thuộc vào các giá trị đối số của lời gọi. Các trường vị trí đơn giản có thể bằng 0 hoặc không đủ để suy ra khóa; đừng coi điều đó là bằng chứng lệnh không truy cập khóa.

Khi một tên không tồn tại, `COMMAND INFO <tên>` thường trả về phần tử rỗng ở vị trí tên đó. Phân biệt kết quả này với lỗi **`NOPERM`** (người dùng không được phép gọi lệnh kiểm tra) và lỗi **`ERR unknown command`** khi gọi trực tiếp một lệnh không được đăng ký.

## 4. Xác định khóa thực tế bằng `COMMAND GETKEYS`

Đối với lời gọi có nhiều đối số, việc biết khóa nào được truy cập rất quan trọng trong Redis Cluster, proxy, công cụ quan sát truy vấn và kiểm soát truy cập.

```redis
COMMAND GETKEYS MGET profile:1 profile:2 profile:3
```

Danh sách khóa dự kiến:

```text
profile:1
profile:2
profile:3
```

Với lệnh có số khóa động:

```redis
COMMAND GETKEYS EVAL "return 1" 1 session:{42}:data
```

Số `1` sau đoạn Lua là `numkeys` của `EVAL`; vì vậy `session:{42}:data` được nhận diện là khóa. Redis chỉ phân tích vị trí khóa từ cấu trúc lời gọi, **không chạy đoạn Lua và không phân tích các khóa có thể được tạo động bên trong Lua**. Để phần định tuyến và kiểm soát khóa hoạt động đúng, mã Lua cần sử dụng các khóa được truyền tường minh qua `KEYS`, đúng theo hợp đồng của `EVAL`.

Trên Redis 7.0 trở lên có thể xem thêm cờ của từng khóa:

```redis
COMMAND GETKEYSANDFLAGS MGET profile:1 profile:2
COMMAND GETKEYSANDFLAGS SET profile:1 "Lan"
```

Phản hồi chứa từng khóa đi kèm các cờ mô tả hình thức truy cập, chẳng hạn liên quan tới đọc hay cập nhật. Bộ cờ có thể khác nhau theo loại lệnh và phiên bản. Đừng suy ra rằng mọi khóa xuất hiện trong lệnh đều được ghi hoặc mọi khóa đều chỉ được đọc.

Các điểm cần nhớ:

1. Truyền đúng cấu trúc và đủ tham số của **lệnh muốn kiểm tra**; lời gọi thiếu/sai cú pháp có thể trả lỗi.
2. `GETKEYS`/`GETKEYSANDFLAGS` phục vụ phát hiện khóa, không kiểm tra giá trị khóa đang tồn tại và không thực thi lệnh đích.
3. Lệnh không truy cập khóa hoặc lệnh có đặc điểm không thể phân tích theo cách này có thể cho kết quả rỗng/lỗi; cần đọc metadata và tài liệu thay vì cố suy diễn.
4. Cơ chế nhận diện khóa không thay thế kiểm tra quyền ACL hay kiểm thử hành vi của lệnh.

## 5. Đối chiếu với phiên bản và khả năng thực tế của máy chủ

Nên phân biệt **ba câu hỏi độc lập**:

| Câu hỏi | Cách kiểm tra | Kết luận hợp lệ |
| --- | --- | --- |
| Máy chủ **biết lệnh** này không? | `COMMAND INFO <tên>` hoặc danh sách `COMMAND LIST`. | Có thể xác nhận sự hiện diện của tên lệnh trên đúng kết nối. |
| Máy chủ **hỗ trợ cú pháp/tính năng** ứng dụng định dùng không? | `COMMAND DOCS` nếu có, phiên bản từ `INFO server`, tài liệu phiên bản và thử nghiệm an toàn trên môi trường phù hợp. | Xác nhận được tính tương thích của tùy chọn, không chỉ của tên lệnh. |
| Tài khoản ứng dụng **được quyền dùng** không? | Đối chiếu ACL và kiểm thử với danh tính ứng dụng trong môi trường thích hợp. | Quyền có thể bị giới hạn theo lệnh, nhóm lệnh, mẫu khóa và kênh Pub/Sub. |

Khác biệt nổi bật giữa các đời Redis:

| Nhóm chức năng | Redis trước 7.0 | Redis 7.0 trở lên |
| --- | --- | --- |
| `COMMAND INFO`, `COMMAND COUNT`, `COMMAND GETKEYS` | Đã có trên các bản cũ, nhưng số trường metadata có thể ít hơn. | Vẫn có; metadata phong phú hơn. |
| `COMMAND LIST` | Không nên giả định có. | Có thể liệt kê/lọc tên lệnh. |
| `COMMAND DOCS` | Không nên giả định có. | Có thể truy vấn tài liệu lệnh từ máy chủ. |
| `COMMAND GETKEYSANDFLAGS` | Không nên giả định có. | Có thể phân tích khóa kèm cờ truy cập. |
| Key specifications và metadata mở rộng | Không nên phụ thuộc vào định dạng mới. | Có thêm khả năng mô tả cách tìm khóa. |

Phiên bản chỉ là **đầu mối**: phiên bản Redis tương thích của nhà cung cấp, module đã tải, cấu hình máy chủ và chính sách dịch vụ quản lý có thể làm tập lệnh thực tế khác nhau. Không lấy số phiên bản của `redis-cli` hoặc thư viện Java làm phiên bản của máy chủ.

Quy trình đề xuất khi kết nối tới một hệ thống mới:

1. **Xác định máy chủ và bối cảnh kết nối:** `PING`, `INFO server` (nếu được phép), thông tin triển khai độc lập với client; nếu dùng Redis Cluster, kiểm tra trạng thái cluster phù hợp.
2. **Kiểm tra chính xác lệnh cần dùng:** hỏi `COMMAND INFO` bằng danh sách lệnh bắt buộc, kể cả lệnh có tiền tố module như `JSON.GET`.
3. **Kiểm tra cú pháp định sử dụng:** đọc `COMMAND DOCS` trên máy chủ có hỗ trợ, hoặc đối chiếu tài liệu cho đúng phiên bản; không suy ra tùy chọn mới chỉ từ sự có mặt của lệnh gốc.
4. **Xác minh khả năng thực thi:** đối chiếu quyền ACL của tài khoản ứng dụng, hạn chế của dịch vụ và giới hạn khi chạy theo Cluster.
5. **Chọn hành vi của ứng dụng:** dùng tính năng khi đáp ứng đủ điều kiện, cấu hình phương án thay thế có kiểm soát hoặc báo lỗi khởi động rõ ràng nếu đó là tính năng bắt buộc.

Ví dụ với lệnh module:

```redis
COMMAND INFO GET SET MGET JSON.GET
```

Nếu `GET`, `SET`, `MGET` có metadata nhưng `JSON.GET` không có, ứng dụng vẫn có thể dùng các thao tác String thông thường; chức năng phụ thuộc vào RedisJSON cần được vô hiệu hóa có chủ đích hoặc từ chối khởi động nếu là yêu cầu bắt buộc. **Không** tự đổi `JSON.GET` thành `GET`: chúng làm việc với những cách biểu diễn dữ liệu khác nhau.

Khi có quyền phù hợp, `MODULE LIST` cũng giúp tìm hiểu module đã tải. Tuy nhiên, danh sách module không thay thế kết quả `COMMAND INFO`: tên lệnh mới chính là điều ứng dụng cần kiểm tra.

## 6. Phân biệt hỗ trợ lệnh, ACL và giới hạn Redis Cluster

### ACL: có metadata chưa chắc có quyền thực thi

`COMMAND INFO GET` có thể trả metadata `GET`, nhưng tài khoản ứng dụng vẫn có thể bị chặn khi gọi `GET private:key` vì thiếu quyền lệnh hoặc không được truy cập mẫu khóa đó.

```redis
ACL WHOAMI
```

Khi được quản trị viên cho phép và máy chủ hỗ trợ, có thể xem xét `ACL DRYRUN` để kiểm tra chính sách cho một người dùng và lời gọi cụ thể mà không thực thi lệnh đích:

```redis
ACL DRYRUN app_reader GET profile:1
```

`ACL DRYRUN` xuất hiện ở Redis 7.0; việc gọi nó cũng cần được tài khoản hiện tại cho phép. Trong ứng dụng, cần kiểm tra với **đúng danh tính, đúng tên khóa và đúng môi trường**. Lỗi `NOPERM` khi tra cứu metadata không đủ để kết luận lệnh Redis không tồn tại.

### Cluster: tên lệnh có sẵn chưa chắc lời gọi nhiều khóa hợp lệ

Redis Cluster phân phối khóa theo hash slot. `MGET` có thể được hỗ trợ, nhưng một lời gọi `MGET` với các khóa thuộc slot khác nhau có thể bị từ chối bằng lỗi `CROSSSLOT`.

```redis
MGET customer:{42}:name customer:{42}:email
```

Hai khóa dùng cùng hash tag `{42}`, vì vậy cùng hash slot và phù hợp hơn cho thao tác nhiều khóa trong Redis Cluster. Ngược lại, hai khóa bất kỳ không có cùng slot có thể không dùng chung một lời gọi nhiều khóa. Đó là giới hạn triển khai, **không phải** bằng chứng `MGET` vắng mặt.

Khi cần kiểm tra đặc tính cluster, có thể tham khảo `CLUSTER INFO` hoặc thông tin kết nối do nhà cung cấp trả về, nếu tài khoản có quyền. Cần xét cả định tuyến khóa, trạng thái cluster và những lệnh bị giới hạn trong chế độ phân cụm.

### Tương thích giao thức và thư viện client

Redis có thể trả metadata bằng những cấu trúc phản hồi khác nhau tùy đời máy chủ và lựa chọn RESP2/RESP3. Nếu tự lập trình bộ đọc phản hồi `COMMAND INFO`, hãy kiểm tra `nil`, mảng/map và trường tùy chọn; tránh giả định luôn có một số trường cố định của Redis 7.x. Với Java client, ưu tiên API và bộ giải mã metadata tương thích với server mục tiêu, rồi kiểm tra trên từng cấu hình triển khai.

## 7. Bài thực hành: kiểm tra khả năng trước khi bật tính năng

**Bối cảnh:** một dịch vụ Java dùng `GET`, `SET`, `MGET` để đọc/ghi cache và có tính năng mở rộng truy vấn tài liệu JSON qua `JSON.GET`. Dịch vụ chạy tại nhiều môi trường; một số môi trường không cài module JSON.

**Bước 1 — Hỏi chính máy chủ đang dùng**

```redis
INFO server
COMMAND INFO GET SET MGET JSON.GET
```

Ghi lại cho từng lệnh: **có metadata / không có metadata / không kiểm tra được do lỗi quyền hoặc kết nối**. Không gộp ba trạng thái này thành một giá trị `false`.

**Bước 2 — Đọc kỹ hành vi cần sử dụng**

```redis
COMMAND DOCS GET SET MGET
COMMAND GETKEYS MGET cache:{customer42}:name cache:{customer42}:tier
```

Chỉ chạy dòng `COMMAND DOCS` khi máy chủ hỗ trợ. Đối chiếu các tùy chọn `SET` thực sự dùng trong dự án, ví dụ thao tác có TTL bằng `EX`/`PX`, với phiên bản máy chủ. Việc một lệnh tên `SET` tồn tại chưa bảo đảm mọi tùy chọn mới đều có mặt.

**Bước 3 — Ra quyết định ứng dụng**

| Kết quả kiểm tra | Hành động phù hợp |
| --- | --- |
| Thiếu một trong các lệnh cache bắt buộc | Dừng khởi động phần phụ thuộc đó hoặc báo lỗi cấu hình kèm tên lệnh thiếu. |
| Có đủ lệnh cache, không có `JSON.GET` | Tiếp tục chức năng cache; tắt tính năng JSON hoặc dùng phương án lưu trữ đã được thiết kế và thử nghiệm riêng. |
| Có `JSON.GET` nhưng tài khoản bị chặn | Sửa cấu hình ACL đúng phạm vi cần thiết; không nâng quyền tùy tiện. |
| Có lệnh nhưng lời gọi nhiều khóa gặp `CROSSSLOT` | Thiết kế lại cách nhóm khóa/hash tag hoặc chia thao tác theo slot. |
| Lệnh/metadata khác giữa staging và production | Ghi nhận môi trường thực tế, chốt ma trận tương thích và bổ sung kiểm thử trước khi phát hành. |

**Bước 4 — Theo dõi khả năng bằng dữ liệu có thể tái lập**

Ghi vào báo cáo kỹ thuật: địa chỉ/tên môi trường (không ghi bí mật xác thực), phiên bản Redis khi truy xuất được, danh sách lệnh được hỏi, trạng thái metadata, cách kiểm tra ACL và kết luận về những tính năng được bật. Khi nâng cấp Redis hoặc đổi nhà cung cấp, chạy lại bước đối chiếu vì tập lệnh và quyền có thể thay đổi.

## 8. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Lỗi không nhận diện subcommand `DOCS` khi chạy `COMMAND DOCS` | Máy chủ cũ hơn bản hỗ trợ nhánh `DOCS`, hoặc dịch vụ giới hạn nhánh đó. | Thử `COMMAND INFO`, đối chiếu phiên bản thực tế. |
| Phần tử `nil` trong `COMMAND INFO JSON.GET` | Lệnh chưa được máy chủ đăng ký, thường do không có khả năng/module tương ứng. | Kiểm tra đúng máy chủ, cấu hình module và yêu cầu ứng dụng. |
| `NOPERM` khi gọi `COMMAND` hoặc lệnh ứng dụng | Chính sách ACL chặn thao tác hiện tại. | Xem tài khoản, danh mục lệnh và mẫu khóa qua quy trình quản trị phù hợp. |
| `arity` âm bị hiểu là số đối số chính xác | Nhầm dấu âm với số lượng cố định. | Hiểu trị tuyệt đối là số phần tử tối thiểu, gồm cả tên lệnh. |
| `GETKEYS` báo lỗi | Thiếu đối số, sai cấu trúc, hoặc lệnh không thể phân tích theo yêu cầu. | Kiểm tra cú pháp của lời gọi đầy đủ và metadata lệnh. |
| Có `MGET` nhưng thực thi trả `CROSSSLOT` | Các khóa không cùng hash slot khi chạy Redis Cluster. | Kiểm tra cách đặt tên khóa, hash tag và chiến lược truy cập nhiều khóa. |
| Bộ phân tích client lỗi trên server khác phiên bản | Cố định số trường hoặc kiểu dữ liệu phản hồi `COMMAND INFO`. | Hỗ trợ các phiên bản metadata, RESP2/RESP3 và trường tùy chọn. |

## 9. Tự kiểm tra kiến thức

1. Vì sao `COMMAND COUNT` không đủ để kết luận máy chủ có `JSON.GET`?
2. Với `arity = -3`, lệnh cần tối thiểu bao nhiêu phần tử và có tính tên lệnh không?
3. Khi nào nên dùng `COMMAND GETKEYS` thay vì suy ra khóa từ `firstkey`/`lastkey`/`keystep`?
4. Nếu `COMMAND INFO GET` thành công nhưng `GET secret:key` trả `NOPERM`, cần kiểm tra lớp nào?
5. Vì sao một lệnh được đăng ký vẫn có thể không chạy được trong Redis Cluster?

**Kết luận học tập:** `COMMAND` giúp nhìn thấy *hợp đồng lệnh mà một máy chủ Redis công bố*. Để khẳng định ứng dụng có thể dùng một tính năng, phải ghép metadata đó với cú pháp của phiên bản đang chạy, ACL của tài khoản ứng dụng, module/cấu hình và các ràng buộc triển khai như Redis Cluster. Cách kiểm tra này đặc biệt hữu ích khi phát triển dịch vụ Java cần hoạt động trên nhiều môi trường Redis.
