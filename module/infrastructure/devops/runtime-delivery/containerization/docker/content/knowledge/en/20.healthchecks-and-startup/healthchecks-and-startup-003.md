# Khoảng kiểm tra, thời gian chờ, số lần thử và giai đoạn khởi động

Một container có thể hiển thị `Up 30 seconds` nhưng ứng dụng chưa sẵn sàng nhận request: tiến trình vẫn chạy trong khi phải nạp cấu hình, tạo connection pool hoặc hoàn thành migration. Ngược lại, một ứng dụng khởi động chậm có thể bị báo `unhealthy` quá sớm nếu healthcheck được đặt quá gắt. Hai tình huống này cho thấy **trạng thái tiến trình** và **trạng thái sức khỏe** không đồng nghĩa với nhau.

Docker cho phép khai báo một **healthcheck**: lệnh được Docker Engine thực thi định kỳ bên trong container để quan sát một điều kiện do người xây image hoặc người triển khai lựa chọn. Bốn tham số đặc biệt quan trọng là **`interval` (khoảng kiểm tra), `timeout` (thời gian chờ), `retries` (số lần thất bại liên tiếp) và `start-period` (giai đoạn dung thứ lỗi khi khởi động)**. Các phiên bản Docker mới còn có **`start-interval`** để điều chỉnh tần suất kiểm tra trong giai đoạn khởi động.

Bài học thuộc chương **Sức khỏe và khởi động**, trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức này liên hệ Docker Engine, Dockerfile, vòng đời container, mạng, volume, Compose, quản lý tài nguyên và xử lý sự cố khi vận hành. Mục tiêu là giúp người học **định nghĩa phép đo sức khỏe có ý nghĩa, chọn tham số phù hợp với hành vi startup thực tế, đọc đúng kết quả và biết giới hạn của cơ chế Docker healthcheck**.

## 1. Ba câu hỏi khác nhau: còn chạy, còn sống và sẵn sàng?

Khi vận hành service, cần phân biệt:

1. **Process/container đang chạy?** PID 1 chưa thoát và Docker báo trạng thái `running` hay `Up`.
2. **Ứng dụng còn hoạt động (liveness)?** Tiến trình còn xử lý công việc theo điều kiện đã đặt ra, không chỉ tồn tại.
3. **Ứng dụng sẵn sàng phục vụ (readiness)?** Service có thể nhận traffic/nghiệp vụ theo hợp đồng hiện tại hay chưa.

| Tình huống | Docker process | Liveness | Readiness |
| --- | --- | --- | --- |
| Web server đã mở listener và phục vụ thành công | Running | Đạt | Đạt |
| Web server đang khởi tạo cache, chưa phục vụ nghiệp vụ | Running | Có thể đạt | Chưa đạt |
| Process treo, không xử lý event loop | Running | Không đạt | Không đạt |
| Process chính đã thoát | Exited | Không đạt | Không đạt |
| API tự phục vụ được nhưng DB phụ thuộc đang mất kết nối | Running | Có thể đạt | Tùy cam kết nghiệp vụ |
| Batch worker đang đợi job mới | Running | Có thể đạt | Không nên đánh giá chỉ bằng HTTP nếu không có endpoint |

Docker Engine **chỉ có một cơ chế `HEALTHCHECK` tiêu chuẩn cho mỗi container**. Nó không cung cấp độc lập ba loại probe liveness, readiness và startup như một số hệ orchestrator khác. Vì vậy người thiết kế phải quyết định **điều kiện nào sẽ được phản ánh vào health status** và hệ thống tiêu thụ trạng thái đó sẽ làm gì.

Ví dụ một API HTTP:

```text
GET /live  -> 200 khi tiến trình xử lý request cơ bản còn hoạt động
GET /ready -> 200 khi API sẵn sàng phục vụ, 503 nếu chưa sẵn sàng
```

Nếu healthcheck của Docker gọi `/ready`, Docker theo dõi **readiness theo định nghĩa của ứng dụng**. Điều này có ích với Compose dependency gating; nhưng cần tránh hiểu `unhealthy` là Docker đã tự dừng hoặc thay container.

## 2. Healthcheck hoạt động ở đâu và trạng thái được quản lý như thế nào?

Lệnh healthcheck được Engine chạy **trong container**, với namespace/filesystem và môi trường runtime của container theo cơ chế Docker. Nó không phải một request được gửi từ một hệ thống giám sát ở ngoài Internet, và cũng không phải request đi qua cổng host đã publish.

```mermaid
flowchart TD
    ENG["Docker Engine"] -->|"Định kỳ chạy lệnh HEALTHCHECK"| PROBE["Probe bên trong container"]
    PROBE -->|"Exit 0"| PASS["Một lần kiểm tra thành công"]
    PROBE -->|"Exit khác 0 hoặc timeout"| FAIL["Một lần kiểm tra thất bại"]
    PASS --> HE["State: healthy"]
    FAIL --> CNT["Đếm thất bại liên tiếp theo quy tắc start-period"]
    CNT -->|"Đạt retries"| UN["State: unhealthy"]
    CNT -->|"Chưa đạt retries"| KEEP["Giữ trạng thái phù hợp hiện tại"]
    HE -->|"Lần tiếp theo vẫn kiểm tra"| PROBE
    UN -->|"Lần tiếp theo vẫn kiểm tra"| PROBE
```

Khi container có healthcheck và bắt đầu chạy, trạng thái ban đầu thông thường là **`starting`**. Nếu một probe thành công, trạng thái chuyển thành **`healthy`**. Nếu đủ số lần kiểm tra thất bại liên tiếp được tính, trạng thái chuyển thành **`unhealthy`**. Một probe thành công về sau có thể đưa `unhealthy` trở lại `healthy`.

| Trạng thái | Diễn giải |
| --- | --- |
| `starting` | Healthcheck đã được cấu hình; Docker chưa xác nhận healthy hoặc chưa vượt ngưỡng thất bại sau khởi động |
| `healthy` | Phép kiểm tra gần nhất/chuỗi kiểm tra thỏa điều kiện chuyển trạng thái khỏe |
| `unhealthy` | Đã tích lũy đủ thất bại liên tiếp được tính theo ngưỡng |
| Không có `.State.Health` | Container có thể không được cấu hình healthcheck; không kết luận là lỗi |
| `exited`/`dead` | Là trạng thái vòng đời container, khác với health status khi tiến trình đang chạy |

**Phân biệt hai vòng đời:**

```text
Container lifecycle: created -> running -> exited / removed
Container health:    starting -> healthy <-> unhealthy
```

Chuyển từ `healthy` sang `unhealthy` **không đồng nghĩa** chuyển từ `running` sang `exited`. Với Docker Engine standalone, `HEALTHCHECK` **không tự restart** container chỉ vì nó `unhealthy`. Các restart policies như `--restart=on-failure` được kích hoạt theo logic **tiến trình/container thoát**, không chỉ bởi health status. Compose có thể dùng health status khi khởi động service phụ thuộc, nhưng không vì thế trở thành bộ điều phối khôi phục toàn diện.

## 3. Bốn tham số chính và một tham số bổ sung

Ví dụ Dockerfile:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

| Tham số | Ý nghĩa | Ví dụ | Tác động |
| --- | --- | --- | --- |
| `--interval` | Khoảng giữa các lần Docker lên lịch healthcheck khi hoạt động bình thường | `10s` | Tần suất quan sát sau startup |
| `--timeout` | Thời gian tối đa để **một lần probe** kết thúc | `2s` | Probe quá hạn được tính là thất bại |
| `--retries` | Số lần **thất bại liên tiếp được tính** trước khi báo unhealthy | `3` | Dung thứ các lỗi nhất thời |
| `--start-period` | Khoảng dung thứ thất bại trong pha khởi động | `30s` | Tránh đánh dấu unhealthy khi app chưa kịp sẵn sàng |
| `--start-interval` | Khoảng kiểm tra riêng **trong pha startup**, ở bản Engine hỗ trợ | `3s` | Phát hiện thời điểm sẵn sàng sớm hơn mà không tăng tần suất lâu dài |

Ví dụ có `start-interval` cho môi trường hỗ trợ:

```dockerfile
# Yêu cầu Docker Engine/BuildKit hỗ trợ --start-interval
HEALTHCHECK --interval=30s --timeout=3s \
  --start-period=60s --start-interval=5s \
  --retries=3 CMD ["python", "/app/healthcheck.py"]
```

`--start-interval` được hỗ trợ từ những phiên bản Docker Engine mới hơn (Docker Engine 25.0 trở lên trong các triển khai tương ứng). Với Engine/Buildx cũ, khai báo này có thể bị từ chối; kiểm tra `docker version`, tài liệu version đang dùng và điều chỉnh trước khi sử dụng. Các ví dụ lab phía dưới **không bắt buộc** dùng `--start-interval`, nhằm tránh khóa bài thực hành vào một phiên bản Engine.

### Những điều các tham số **không** làm

- `interval` **không** là timeout của request thực tế mà người dùng gửi vào ứng dụng.
- `timeout` **không** giới hạn thời gian startup của ứng dụng; nó chỉ giới hạn **một lần chạy probe**.
- `retries` **không** có nghĩa Docker tự gọi lại probe ngay lập tức ba lần trong một chu kỳ.
- `start-period` **không** là lệnh `sleep` hoãn mọi probe cho tới hết thời gian này.
- `start-interval` **không** thay thế `start-period` hoặc điều kiện thành công của probe.
- Không tham số nào tự thiết lập TLS, authentication, load balancer routing hay restart container unhealthy.

## 4. `interval`: khoảng kiểm tra, không phải một đồng hồ tuyệt đối

`interval` quyết định tần suất healthcheck khi ở trạng thái hoạt động thông thường. Ví dụ:

```dockerfile
HEALTHCHECK --interval=20s CMD ["true"]
```

Lệnh `true` ở đây chỉ là ví dụ **không có giá trị đo sức khỏe ứng dụng**, bởi nó luôn trả thành công nếu thực thi được.

### Cách hiểu lịch kiểm tra

Docker mô tả các lần kiểm tra như những chu kỳ được lên lịch sau khi container bắt đầu và sau các lần probe trước. Khoảng thực tế giữa các mốc kiểm tra phụ thuộc **thời lượng thực thi, cấu hình startup, tài nguyên host và lịch thực thi của daemon**.

Giả sử probe thường mất khoảng 200 ms:

```text
T0:      Container được khởi động
T0+...:  Probe 1
T1+...:  Probe 2
T2+...:  Probe 3
```

Đừng hiểu `interval=10s` là một cam kết phép đo xuất hiện chính xác vào giây 10, 20, 30 trong mọi trường hợp. Khi đo độ trễ phát hiện lỗi, phải tính thêm thời điểm lỗi xảy ra tương đối với chu kỳ và thời gian probe thực thi.

### Chọn interval thế nào?

- Với API có lưu lượng cao, cần phát hiện lỗi tương đối nhanh nhưng không quá dày đến mức tạo tải đáng kể.
- Với dịch vụ khởi động chậm hoặc batch worker, probe quá thường xuyên có thể tạo nhiễu/log và tăng I/O.
- Với hàng trăm container, một probe nhẹ mỗi vài giây vẫn có thể tạo tổng số truy vấn lớn, đặc biệt nếu mỗi probe truy vấn database.
- Khi ứng dụng có sự cố ngắn hơn interval, Docker health status có thể không bắt được; cần telemetry ngoài healthcheck để quan sát độ trễ, tỷ lệ lỗi và saturation.

**Cân nhắc:** interval nhỏ cải thiện độ nhanh phát hiện theo chu kỳ nhưng tăng overhead; interval lớn giảm overhead nhưng có thể trì hoãn phát hiện lỗi.

## 5. `timeout`: giới hạn cho một lần kiểm tra

Nếu một healthcheck được cấu hình:

```dockerfile
HEALTHCHECK --timeout=2s CMD ["python", "/app/healthcheck.py"]
```

thì Docker kỳ vọng lệnh healthcheck hoàn thành trong khoảng thời gian cho phép. Nếu nó treo quá lâu, **lần kiểm tra đó thất bại**, dù tiến trình ứng dụng chính vẫn có thể đang chạy.

Ví dụ một probe không phù hợp:

```sh
#!/bin/sh
# Không dùng làm healthcheck production nếu thời gian không được kiểm soát.
sleep 60
exit 0
```

Với `--timeout=2s`, probe trên không thể hoàn tất trong thời gian quy định và được đánh giá là thất bại.

### Hai lớp timeout cần phân biệt

Một HTTP probe có thể có **timeout nội bộ của HTTP client** và **timeout ngoài do Docker áp đặt**:

```python
from urllib.request import urlopen

with urlopen("http://127.0.0.1:8080/ready", timeout=1.0) as r:
    ok = r.status == 200
```

Với Docker `--timeout=2s`, client timeout 1 giây giúp script xử lý lỗi sớm hơn, còn Docker có ngưỡng ngoài cho toàn bộ quá trình khởi chạy và thực thi probe. Cần giữ khoảng đệm cho startup của Python, scheduling và phần code bổ sung.

**Đừng đặt timeout quá gần với độ trễ bình thường** của endpoint: việc GC pause, CPU throttling, I/O nhất thời hoặc host overload có thể gây false failures. Ngược lại, timeout quá dài làm chậm việc nhận diện một service treo.

Healthcheck phải có **hành vi hữu hạn**: tránh gọi lệnh có thể chờ vô hạn vì DNS, database hoặc external API không phản hồi.

## 6. `retries`: số thất bại liên tiếp, không phải số lần chạy tổng cộng

Giả sử:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --retries=3 CMD ["python", "/app/healthcheck.py"]
```

Sau khi đã ra khỏi giai đoạn được dung thứ, chuỗi kết quả có thể là:

```text
FAIL(1) -> FAIL(2) -> PASS -> FAIL(1) -> FAIL(2) -> FAIL(3)
                            ^ đặt lại đếm         ^ unhealthy
```

Một probe thành công đặt lại chuỗi thất bại liên tiếp và đưa trạng thái về `healthy` khi phù hợp. Vì vậy `retries=3` không phải “được thất bại ba lần tổng cộng trong toàn bộ đời container”.

### Hai cực đoan không tốt

**`retries=1` với interval ngắn:** nhanh báo unhealthy nhưng rất nhạy với mạng/CPU jitter. Một health endpoint tạm thời không được CPU lập lịch có thể khiến cả service bị đánh giá lỗi.

**`retries` rất lớn với interval dài:** ít false positives hơn nhưng tạo độ trễ phát hiện lỗi thực, khiến hệ thống ngoài tiếp tục gửi traffic tới instance hỏng lâu hơn nếu nó chỉ dựa vào health status.

Nếu cần báo động trong khoảng 30 giây, không nên tự suy ra `interval=10s,retries=3` luôn bảo đảm đúng 30 giây. Phải tính đến độ dài từng probe, startup policy, thời điểm lỗi xuất hiện, lịch thực thi và cơ chế hệ thống giám sát đọc kết quả.

## 7. `start-period`: dung thứ lỗi startup nhưng vẫn kiểm tra

Ứng dụng cần 40 giây để nạp dữ liệu. Nếu probe bắt đầu ngay và có `retries=3` với interval ngắn, nó có thể bị đánh dấu unhealthy trong khi hành vi đó hoàn toàn bình thường.

Cấu hình:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=50s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

Trong **start period**, những lần kiểm tra thất bại thường **không cộng vào bộ đếm thất bại làm container unhealthy**. Tuy nhiên probe **vẫn được thực thi** trong thời gian này.

### Ngoại lệ cực kỳ quan trọng: thành công sớm kết thúc pha dung thứ

Giả sử `start-period=60s`:

```text
t≈0s    Bắt đầu container: health = starting
t≈10s   FAIL: vẫn trong giai đoạn dung thứ
t≈20s   FAIL: chưa cộng lỗi để thành unhealthy
t≈30s   PASS: container đạt healthy
t≈40s   FAIL: tính lỗi liên tiếp vì đã từng healthy
t≈50s   FAIL: tính lỗi liên tiếp
t≈60s   FAIL: có thể chuyển unhealthy (retries=3)
```

Mốc thời gian là **minh họa**, không phải lịch chính xác được Docker cam kết.

Một khi healthcheck báo thành công trong `start-period`, container được coi đã bắt đầu khỏe. **Những lần fail sau đó có thể được tính vào ngưỡng retries ngay cả khi thời gian danh nghĩa của `start-period` chưa kết thúc**.

Vì vậy, health endpoint **không nên trả `200` trước khi ứng dụng thật sự sẵn sàng**, rồi lại trả lỗi do một bước khởi tạo bình thường khác. Nếu readiness thay đổi nhiều lần trong startup, cần định nghĩa trạng thái khởi tạo rõ ràng hơn, hoặc kiểm tra điều kiện đủ chắc chắn.

### `start-period` không cứu được probe quá nặng

Nếu mỗi probe tự đọc toàn bộ database hoặc gây tải lớn, việc đặt `start-period=2m` không làm probe ngừng chạy trong hai phút đó. Cần thiết kế probe **nhẹ, nhanh, không có side effects** ngay từ đầu.

## 8. `start-interval`: nhịp kiểm tra nhanh hơn trong startup

Một nhu cầu thường gặp: ứng dụng có thể sẵn sàng ở bất kỳ thời điểm nào từ 5 đến 40 giây. Sau khi healthy, chỉ cần kiểm tra mỗi 30 giây; nhưng trong startup muốn phát hiện ready nhanh hơn.

Khi phiên bản Engine hỗ trợ:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s \
  --start-period=45s --start-interval=5s \
  --retries=3 CMD ["python", "/app/healthcheck.py"]
```

Ý tưởng:

- Trong pha startup, healthcheck có thể chạy theo nhịp `start-interval=5s`.
- Sau startup, nhịp thông thường là `interval=30s`.
- Một kết quả PASS trong pha startup giúp đánh dấu healthy sớm hơn.
- `start-period=45s` điều chỉnh cách tính failures khi chưa sẵn sàng, **không** quyết định endpoint nào được kiểm tra.

### Tương thích và fallback

Tùy chọn `start-interval` mới hơn bốn tham số cơ bản và yêu cầu version Engine/Buildx/Compose tương ứng. Một Dockerfile có nó có thể không build trên hệ thống cũ. Trước khi sử dụng:

```bash
docker version
docker buildx version
docker compose version
```

Nếu hệ thống cũ không hỗ trợ, cách fallback thường là chọn `interval` đủ nhỏ để đạt yêu cầu startup và chấp nhận tần suất đó sau startup, hoặc nâng cấp Engine/Compose theo quy trình được phê duyệt. Không sửa Docker daemon production tùy tiện chỉ để thử một cờ.

Đừng nhầm `start-interval` với `start-period`: **một tham số quy định tần suất**, tham số còn lại quy định **cách chấp nhận thất bại trong startup**.

## 9. Cách Docker diễn giải kết quả lệnh healthcheck

Lệnh healthcheck chủ yếu thông báo kết quả qua **exit code**:

| Exit code | Ý nghĩa quy ước trong Docker HEALTHCHECK |
| --- | --- |
| `0` | Probe thành công |
| `1` | Probe thất bại |
| `2` | Giá trị dự phòng/reserved; không dùng có chủ đích |
| Các mã khác 0 | Không nên thiết kế như mã “healthy”; Docker coi là lỗi hoặc trạng thái không thành công theo cơ chế tương ứng |

Ví dụ một script:

```sh
#!/bin/sh
if test -r /app/ready.flag; then
  exit 0
fi
exit 1
```

Đây chỉ là probe minh họa dựa trên file. Nếu file được tạo trước khi kết nối tới các dịch vụ thiết yếu sẵn sàng, healthcheck có thể cho **false positive**.

### `CMD` và `CMD-SHELL`

Dockerfile cho phép những hình thức như:

```dockerfile
HEALTHCHECK --interval=10s \
  CMD ["python", "/app/healthcheck.py"]
```

hoặc:

```dockerfile
HEALTHCHECK --interval=10s \
  CMD-SHELL "wget -q --spider http://127.0.0.1:8080/ready || exit 1"
```

- **Exec form** (`CMD ["...", "..."]`) gọi chương trình trực tiếp theo cách được Docker hỗ trợ; không cần shell cho cú pháp lệnh.
- **Shell form** (`CMD-SHELL ...`) cần một shell hợp lệ trong image và cú pháp shell phù hợp với OS.
- Nếu image là `scratch` hoặc distroless **không có shell/curl/wget**, probe dùng shell/curl có thể luôn lỗi dù ứng dụng chạy tốt.
- Những tùy chọn của `curl`/`wget` khác nhau giữa các image và phiên bản; không mặc định mọi công cụ đã được cài.

Một probe dựa trên `curl --fail` có thể chuyển trạng thái HTTP 4xx/5xx thành lỗi. Nhưng nếu chỉ gọi `curl` mà không kiểm tra status code, một phản hồi HTTP 503 vẫn có thể khiến script thoát 0 theo cách người viết không mong muốn.

**Bắt buộc:** xác định tiêu chí thành công. “Có phản hồi TCP” không tự đồng nghĩa “API sẵn sàng phục vụ đơn hàng”.

## 10. Lựa chọn endpoint: nhẹ, đúng nghĩa và không gây side effect

Một probe nên kiểm tra đúng điều kiện mà thành phần điều phối cần biết, với chi phí thấp.

### Liveness và readiness

Ví dụ ứng dụng:

```text
/live
  - Xác nhận event loop/HTTP server phản hồi
  - Không phụ thuộc vào một dịch vụ bên ngoài dễ dao động

/ready
  - Xác nhận ứng dụng đã khởi tạo
  - Có thể kiểm tra dependency thiết yếu theo hợp đồng
  - Trả HTTP 503 nếu chưa thể phục vụ nghiệp vụ
```

**Không nên** để endpoint liveness gọi chuỗi các dịch vụ ngoài như payment gateway, SMTP, analytics và database với nhiều truy vấn nặng. Nếu một dependency ngoài bị gián đoạn, hàng trăm containers có thể cùng báo unhealthy, tạo alarm storm hoặc bị hệ orchestration khác khởi động lại hàng loạt không cần thiết.

Nếu Docker `HEALTHCHECK` đang được dùng làm điều kiện cho Compose `depends_on: condition: service_healthy`, một endpoint **readiness có ý nghĩa** thường thích hợp hơn liveness thuần túy. Nhưng nếu môi trường dùng health status để quyết định thay instance/restart, cần thiết kế theo mục tiêu của hệ đó: không có một endpoint đúng cho mọi hệ.

### Không nhầm “kết nối DB được” với “ứng dụng hoàn toàn sẵn sàng”

Một healthcheck DB có thể trả 200 sau khi TCP connect, trong khi schema migration còn chạy, tài khoản thiếu quyền hoặc transaction mẫu thất bại. Ngược lại, một endpoint quá sâu có thể gây nhiều truy vấn tốn kém.

Thiết kế nên cân bằng:

1. Xác minh bước khởi tạo tối thiểu đã hoàn tất.
2. Kiểm tra process xử lý được một request đơn giản.
3. Nếu phụ thuộc bắt buộc, dùng phép kiểm ngắn có timeout rõ ràng.
4. Không ghi dữ liệu nghiệp vụ, không tạo transaction có side effect trong mỗi probe.
5. Có xác thực/mạng giới hạn phù hợp, tránh lộ chi tiết hệ thống ra Internet.

### `localhost` trong healthcheck trỏ vào chính container

Nếu healthcheck chạy trong container `api`:

```text
http://127.0.0.1:8080/ready
```

nó gọi API **bên trong container đó**, không cần `-p 8080:8080`. Nếu muốn gọi DB container khác, phải dùng tên service/địa chỉ mạng phù hợp; `localhost:5432` trong API container không tự trỏ tới DB.

Điều này đặc biệt quan trọng khi CI/Compose chạy trên remote Docker context: healthcheck vẫn thực thi trong container trên Engine được chọn, không phải trên máy chạy Docker CLI.

## 11. Khai báo trong Dockerfile và các nguồn cấu hình chồng lên nhau

Ví dụ Dockerfile ứng dụng giả định có Python và script probe:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app

COPY app.py healthcheck.py ./

HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=30s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

CMD ["python", "-u", "/app/app.py"]
```

Dockerfile mô tả **mặc định healthcheck trong image**. Khi triển khai, người vận hành có thể ghi đè một số tham số hoặc vô hiệu hóa healthcheck ở tầng run/Compose phù hợp.

### Một image có bao nhiêu `HEALTHCHECK`?

Trong một stage image, chỉ một healthcheck cuối cùng có hiệu lực trong image config. Nếu Dockerfile chứa nhiều lệnh `HEALTHCHECK`, cấu hình cuối cùng sẽ ghi đè trước đó. Stage cuối cùng của multi-stage build cũng quyết định healthcheck của image được xuất, dựa vào kế thừa hoặc khai báo ở stage cuối.

Có thể vô hiệu healthcheck kế thừa từ base image:

```dockerfile
HEALTHCHECK NONE
```

Tuy nhiên không nên tắt healthcheck khi không hiểu lý do base image có cấu hình đó, đặc biệt trên môi trường có hệ điều phối phụ thuộc health status.

### Docker run override

Với image đã có healthcheck:

```bash
docker run -d \
  --name app-hc \
  --health-interval=15s \
  --health-timeout=3s \
  --health-retries=4 \
  app:1.0
```

Các cờ `--health-*` được Docker Engine hỗ trợ giúp ghi đè giá trị healthcheck khi tạo container. Kiểm tra version với những tùy chọn mới, đặc biệt `--health-start-interval`. Nếu cần tắt kiểm tra:

```bash
docker run --no-healthcheck app:1.0
```

Lệnh có `--no-healthcheck` chỉ minh họa ý nghĩa: Docker không theo dõi sức khỏe theo healthcheck kế thừa trong container đó. Không sử dụng để che lỗi startup hoặc để hệ thống tuyên bố healthy giả.

### Cấu hình runtime khác với nội dung image

Thay đổi healthcheck runtime **không** tự chỉnh Dockerfile hoặc rebuild image. Ngược lại, thay Dockerfile rồi build image mới **không** đổi cấu hình của một container cũ đã tạo nếu chưa được recreate. Khi điều tra, đọc **config thực** của container, không chỉ đọc file Dockerfile trong repository.

## 12. Compose: cùng tham số, thêm điều kiện chờ dependency

Ví dụ một Compose service:

```yaml
services:
  api:
    build: .
    environment:
      STARTUP_DELAY_SECONDS: "12"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 18s
```

Các trường `interval`, `timeout`, `retries`, `start_period` ánh xạ tới cấu hình healthcheck tương ứng, theo hỗ trợ của Compose/Engine. Với bản Compose và Engine đủ mới, có thêm `start_interval`.

**Lưu ý:** cấu hình `healthcheck:` ở Compose có thể ghi đè healthcheck trong image. Nếu Compose healthcheck khác Dockerfile, phải xem **giá trị sau khi Compose resolve** và trong container thực tế; không đoán rằng Dockerfile luôn thắng.

Kiểm tra:

```bash
docker compose config
docker compose ps
```

Và xác minh container đã được tạo với tham số nào:

```bash
docker container inspect --format \
  '{{json .Config.Healthcheck}}' CONTAINER_NAME
```

### `depends_on: condition: service_healthy`

Compose có thể chờ một service đạt trạng thái healthy trước khi tạo/khởi động service phụ thuộc theo quy tắc được hỗ trợ:

```yaml
services:
  api:
    build: .
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 18s

  consumer:
    image: alpine:3.21
    command: ["sh", "-c", "echo consumer started; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
```

Trong ví dụ, `consumer` được tạo theo điều kiện readiness của `api`; không phải chỉ vì container `api` đã chạy vài giây.

**Ba giới hạn cần nhớ:**

1. Điều kiện khởi động phụ thuộc **không thay thế** logic retry/reconnect khi API hoặc DB mất kết nối về sau.
2. Docker Compose không tự giám sát và tái tạo consumer liên tục mỗi khi dependency trở thành unhealthy; đừng suy luận một dependency graph là hệ điều phối HA.
3. Khi triển khai sang orchestrator khác, semantics chờ/khởi động/health có thể thay đổi; phải xác minh đúng nền tảng.

Nếu không có healthcheck trên service phụ thuộc mà lại yêu cầu `service_healthy`, Compose không có bằng chứng sức khỏe như dự kiến và workflow có thể không chạy đúng. Không thay thế bằng việc chỉ thêm `depends_on` dạng danh sách khi thực sự cần readiness gating.

## 13. Thực hành đầy đủ: ứng dụng Python sẵn sàng chậm

Bài lab tạo một HTTP service nhỏ dùng **Python standard library**, không phụ thuộc database hay Internet lúc runtime. Service mở cổng sớm, nhưng trả **503 tại `/ready`** cho tới khi hết thời gian startup. Healthcheck kiểm tra `/ready` để minh họa `start-period`, `interval`, `timeout` và `retries`.

**Điều kiện:**

- Docker Engine hoặc Docker Desktop chạy Linux containers, CLI có Dockerfile build và quyền chạy/inspect container.
- Có thể tải `python:3.12-alpine`.
- Tạo thư mục riêng tên `health-lab/`, không dùng trên production host hoặc tên container đã có.
- Cổng host `18088` chỉ dùng khi rảnh; các lệnh shell minh họa dạng Bash/sh, không yêu cầu host cài Python.

### 13.1. Tạo file `app.py`

```python
import json
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

STARTED_AT = time.monotonic()
STARTUP_DELAY = max(0.0, float(os.environ.get("STARTUP_DELAY_SECONDS", "12")))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            body = {"status": "alive"}
        elif self.path == "/ready":
            elapsed = time.monotonic() - STARTED_AT
            ready = elapsed >= STARTUP_DELAY
            status = 200 if ready else 503
            body = {
                "status": "ready" if ready else "starting",
                "elapsed_seconds": round(elapsed, 2),
            }
        else:
            status = 404
            body = {"error": "not found"}

        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), Handler)
    print(f"HTTP server on :8080, startup delay={STARTUP_DELAY}s", flush=True)
    server.serve_forever()
```

**Giải thích:** `/live` trả 200 khi HTTP handler còn xử lý được request; `/ready` trả 503 trước khi thời gian `STARTUP_DELAY` kết thúc. Đây chỉ là mô phỏng readiness, không nên sao chép logic đếm thời gian này vào production thay cho kiểm tra các điều kiện khởi tạo thực tế.

`HTTPServer` xử lý đơn luồng trong ví dụ. Trong production, nên sử dụng HTTP server/framework phù hợp với concurrency, timeout, signal handling và logging của workload.

### 13.2. Tạo `healthcheck.py`

```python
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

URL = "http://127.0.0.1:8080/ready"

try:
    with urlopen(URL, timeout=1.0) as response:
        if response.status == 200:
            print("READY", flush=True)
            sys.exit(0)

        print(f"NOT_READY status={response.status}", flush=True)
        sys.exit(1)
except (HTTPError, URLError, TimeoutError, OSError) as exc:
    print(f"HEALTHCHECK_FAILED {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
    sys.exit(1)
```

Script **trả exit code 0 chỉ khi HTTP 200**, trả 1 khi ứng dụng chưa ready, không kết nối được, có lỗi DNS/TCP hoặc hết timeout. `HTTPError` bao gồm phản hồi HTTP lỗi như 503. `timeout=1.0` của client nhỏ hơn `--timeout=2s` của Dockerfile để có chỗ cho phần khởi chạy Python.

**Không có credentials** trong script và nó chỉ gọi loopback nội bộ; không cần publish host port để healthcheck hoạt động.

### 13.3. Tạo `Dockerfile`

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

COPY app.py healthcheck.py ./

ENV PYTHONDONTWRITEBYTECODE=1

HEALTHCHECK --interval=5s --timeout=2s \
  --start-period=18s --retries=2 \
  CMD ["python", "/app/healthcheck.py"]

EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Tạo `.dockerignore` để tránh đưa file không cần thiết vào build context:

```dockerignore
.git
.venv
__pycache__
*.pyc
.env
.env.*
*.log
```

Ở đây:

- `interval=5s` giúp dễ quan sát nhiều probe trong thời gian ngắn.
- `timeout=2s` giới hạn thời gian thực thi mỗi probe.
- `retries=2` yêu cầu hai lần fail liên tiếp được tính để chuyển unhealthy.
- `start-period=18s` dung thứ cho thời gian khởi động 12 giây của ví dụ.
- `EXPOSE 8080` là metadata; nó **không** publish port ra host.
- HEALTHCHECK exec form sử dụng chương trình `python` đã có trong runtime image.

### 13.4. Build và chạy container

```bash
docker build -t health-lab:1 .

docker run -d \
  --name health-lab-ok \
  -e STARTUP_DELAY_SECONDS=12 \
  -p 127.0.0.1:18088:8080 \
  health-lab:1
```

Cổng publish ở loopback host chỉ để người học quan sát HTTP từ Docker host; **healthcheck không cần cổng publish này**. Nếu Engine ở máy remote, `127.0.0.1:18088` của laptop CLI không tự trỏ đến cổng trên daemon remote.

### 13.5. Quan sát `starting` rồi `healthy`

Chạy nhiều lần trong khoảng thời gian startup:

```bash
docker ps --filter name=health-lab-ok

docker container inspect --format \
  'state={{.State.Status}} health={{.State.Health.Status}}' \
  health-lab-ok

docker container inspect --format \
  '{{range .State.Health.Log}}{{println .Start .End .ExitCode .Output}}{{end}}' \
  health-lab-ok
```

Trong lúc startup, có thể thấy:

```text
state=running health=starting
```

Sau khi `/ready` trả HTTP 200 trong một kỳ healthcheck, kỳ vọng:

```text
state=running health=healthy
```

Mốc chính xác phụ thuộc lịch chạy probe và host scheduling. Nếu đọc kết quả ngay khi chưa có lần probe nào, trường `Log` có thể rỗng. Health log của Docker chỉ lưu một tập kết quả gần đây và đầu ra có giới hạn; **không thay thế log dài hạn của ứng dụng**.

### 13.6. So sánh `/live` với `/ready`

Từ host chạy Engine:

```bash
curl --fail --show-error \
  http://127.0.0.1:18088/live
```

Endpoint `/live` có thể trả 200 ngay khi server đã listen.

Trong lúc chưa sẵn sàng:

```bash
curl -i http://127.0.0.1:18088/ready
```

Dự kiến nhận HTTP 503 và JSON `"status": "starting"`; sau khi hết startup delay, nhận HTTP 200 và `"status": "ready"`.

`curl --fail` thường trả mã khác 0 với HTTP 4xx/5xx. Khi cần xem response body của HTTP 503, dùng `curl -i` như ví dụ thay vì coi một lệnh `curl --fail` không in body là ứng dụng không phản hồi.

### 13.7. Dọn container đúng bài tập

```bash
docker stop health-lab-ok
docker rm health-lab-ok
```

Không dùng `docker rm -f` nếu service đang chứa dữ liệu cần khôi phục; trong lab này service không có volume nghiệp vụ.

## 14. Thực hành đối chứng: cấu hình startup quá ngắn

Dùng **cùng image** nhưng tăng startup delay thành 35 giây, đồng thời ghi đè start period thành 5 giây.

```bash
docker run -d \
  --name health-lab-short \
  -e STARTUP_DELAY_SECONDS=35 \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  --health-start-period=5s \
  health-lab:1
```

Trong cấu hình thông dụng, sau giai đoạn dung thứ ngắn, các lần probe thất bại liên tiếp có thể khiến Docker báo `unhealthy` trong khi process chính vẫn `running`:

```bash
docker ps --filter name=health-lab-short

docker container inspect --format \
  'running={{.State.Running}} health={{.State.Health.Status}}' \
  health-lab-short
```

Kết quả dự kiến ở một thời điểm trong startup:

```text
running=true health=unhealthy
```

Sau khi elapsed time vượt khoảng 35 giây, endpoint `/ready` trả 200. **Healthcheck vẫn được thực thi định kỳ**, vì vậy lần PASS tiếp theo có thể chuyển trạng thái về `healthy` mà không cần restart container.

### Diễn giải đúng kết quả

1. `unhealthy` **không** có nghĩa PID 1 đã chết.
2. Docker Engine standalone **không tự restart** container unhealthy.
3. Nếu Compose dùng dependency `service_healthy`, service phụ thuộc có thể chưa được khởi động khi API unhealthy.
4. Trạng thái hồi phục về healthy chứng minh probe đã thành công trở lại, **không** chứng minh tất cả nghiệp vụ đã được test.
5. Giải pháp thường là sửa điều kiện readiness/start-period và đo startup thực tế, **không** phải vô hiệu hóa healthcheck.

Dọn bài lab:

```bash
docker stop health-lab-short
docker rm health-lab-short
```

### Thử timeout một cách an toàn ở mức ví dụ

Một healthcheck giả định:

```dockerfile
HEALTHCHECK --interval=10s --timeout=1s --retries=2 \
  CMD ["python", "-c", "import time; time.sleep(3)"]
```

sẽ liên tục vượt timeout nếu Python thực thi đúng. Đây là **ví dụ minh họa**, không dùng nó thay healthcheck thật: nó không hề kiểm tra ứng dụng và chỉ tạo false failures. Muốn kiểm thử timeout thực tế, dùng một container thử nghiệm riêng, không can thiệp ứng dụng đang phục vụ người dùng.

## 15. Docker Compose lab: chờ service sẵn sàng

Dùng lại ba file `app.py`, `healthcheck.py`, `Dockerfile`, `.dockerignore`. Tạo `compose.yaml` trong **thư mục lab riêng**:

```yaml
services:
  api:
    build: .
    environment:
      STARTUP_DELAY_SECONDS: "12"
    healthcheck:
      test: ["CMD", "python", "/app/healthcheck.py"]
      interval: 5s
      timeout: 2s
      retries: 2
      start_period: 18s

  consumer:
    image: alpine:3.21
    command: ["sh", "-c", "echo consumer started; sleep 3600"]
    depends_on:
      api:
        condition: service_healthy
```

Lưu ý `api` không có `ports:`: Compose tạo network riêng cho project, consumer vẫn có thể giao tiếp tới `api:8080` qua mạng nội bộ. Healthcheck dùng `127.0.0.1:8080` **trong container API**; không cần host port.

### Khởi động và quan sát

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs api
docker compose logs consumer
```

Nếu version Compose hỗ trợ và các điều kiện đạt, `consumer` chỉ được khởi động theo điều kiện `api` chuyển sang healthy. Thời điểm cụ thể tùy healthcheck scheduling. Đừng suy luận một lệnh `docker compose up -d` thành công là mọi endpoint đã vượt các bài integration tests.

Có thể kiểm tra endpoint trực tiếp trong container:

```bash
docker compose exec api \
  python /app/healthcheck.py
```

Lệnh này **thực thi một probe thủ công** và phản ánh exit code của lần đó; nó không thay thế health status engine đã được tích lũy qua `retries`.

Dọn Compose project của lab:

```bash
docker compose down
```

Không thêm `-v` bừa bãi khi áp dụng sang dự án khác, vì có thể xóa named volumes chứa dữ liệu.

### Khi dependency trở nên unhealthy về sau

`depends_on: condition: service_healthy` là một điều kiện điều phối **khi khởi động** theo cơ chế Compose, không phải cam kết consumer luôn dừng nếu API trở thành unhealthy. Consumer và các service khác phải có timeout, retry/backoff, connection recovery và error handling trong runtime.

Đối với hệ thống phân tán, readiness của một dependency nên được cân nhắc cùng circuit breaker, service discovery và chính sách traffic routing; chỉ healthcheck của Docker không tạo ra high availability.

## 16. Đọc health status qua CLI, inspect và events

### Quan sát nhanh bằng `docker ps`

```bash
docker ps --filter name=health-lab-ok
```

Ví dụ output có thể ghi:

```text
Up 23 seconds (health: starting)
Up 1 minute (healthy)
Up 2 minutes (unhealthy)
```

`docker ps` cho biết trạng thái tổng quan tại thời điểm truy vấn, không cung cấp đủ nguyên nhân.

### Đọc cấu hình và lần probe gần đây

```bash
docker container inspect --format \
  '{{json .Config.Healthcheck}}' \
  CONTAINER_NAME
```

```bash
docker container inspect --format \
  '{{json .State.Health}}' \
  CONTAINER_NAME
```

Một đối tượng `.State.Health` khi tồn tại thường cho biết trạng thái, số thất bại liên tiếp và một số kết quả probe gần đây với thời gian, exit code và output.

Để đọc từng bản ghi:

```bash
docker container inspect --format \
  '{{range .State.Health.Log}}{{println .Start .End .ExitCode .Output}}{{end}}' \
  CONTAINER_NAME
```

Đầu ra probe có thể bị giới hạn/giữ ngắn và không nên ghi credentials, token hoặc nội dung nhạy cảm. Khi container không có healthcheck, truy vấn các thuộc tính sâu của `.State.Health` có thể không có dữ liệu như dự kiến; trước tiên inspect đối tượng tổng quát.

### Theo dõi sự kiện đổi trạng thái

Trong terminal giám sát:

```bash
docker events \
  --filter type=container \
  --filter event=health_status
```

Một số phiên bản Docker cho phép lọc/cách biểu diễn event chi tiết khác nhau; có thể quan sát event type/actor rồi lọc theo container trong hệ thống logs. `docker events` hữu ích khi theo dõi live, nhưng không phải lịch sử lưu vĩnh viễn. Giải pháp production nên xuất metrics/events và logs tới observability backend có retention.

### Đừng bỏ qua Docker context

```bash
docker context show
docker version
```

Nếu CLI ở laptop nhưng daemon ở máy khác, `docker inspect`/events phản ánh container trên **daemon đang kết nối**. Tham chiếu cổng loopback trong probe vẫn là loopback trong container, không phải laptop.

## 17. Phát hiện lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
| --- | --- | --- |
| Container `Up` nhưng chưa phục vụ được request | Process đang chạy, readiness chưa đạt | Endpoint `/ready`, logs và thời gian startup |
| `unhealthy` quá sớm lúc deploy | `start-period` quá ngắn, readiness chậm | Đo startup p95/p99, điều chỉnh start period và retries |
| Không thấy probe nào trong giai đoạn startup | Chưa tới lịch đầu hoặc daemon/version khác | Inspect cấu hình, thời gian và start interval |
| `start-period` dài nhưng vẫn unhealthy sớm | Probe đã từng PASS; các fail sau được tính | Kiểm tra timeline và điều kiện readiness |
| Healthcheck luôn FAIL dù API bình thường | Probe dùng sai port, URL hoặc `localhost` namespace | Test thủ công trong container, inspect listening port |
| `unhealthy` sau khi đổi image sang distroless | Thiếu shell/curl/wget/python trong final image | Chuyển sang probe binary được đóng gói hợp lệ |
| Probe HTTP nhận 503 nhưng Docker vẫn healthy | Script thoát 0 vì không kiểm status | Kiểm tra `curl --fail`, exit code và logic probe |
| Healthcheck timeout liên tục | Endpoint nặng, mạng chậm, CPU throttling | Giảm việc probe làm; chỉnh timeout hợp lý |
| Healthcheck tốn nhiều CPU | Interval quá ngắn hoặc probe nặng | Đo cost, tăng interval, tối giản endpoint |
| `retries=3` nhưng container unhealthy sau startup | Đã có ba fail liên tiếp được tính | Xem `.State.Health.Log` và FailingStreak |
| `unhealthy` nhưng Docker không restart | Health status khác container exit | Thiết kế recovery/monitoring/orchestration phù hợp |
| `restart: always` vẫn không chữa được unhealthy | Restart policy không kích hoạt chỉ vì health status | Tìm nguyên nhân app, không trông chờ restart |
| Compose `depends_on` đã có mà DB chưa ready | Dạng short syntax chờ start, không chờ healthy | Dùng healthcheck + `condition: service_healthy` khi thích hợp |
| Compose service phụ thuộc không được tạo | Dependency không đạt healthy | Inspect health log, URL, start period, retries |
| `docker compose restart` không áp dụng healthcheck mới | Container cũ vẫn có config tạo trước | Recreate có kiểm soát bằng `up` phù hợp |
| Healthcheck thay đổi từ Dockerfile nhưng runtime không đổi | Image mới chưa được build hoặc container chưa recreate | So image ID, `.Config.Healthcheck` |
| `--start-interval` không được nhận | Engine/frontend/Compose quá cũ | Kiểm tra version; fallback hoặc upgrade được phê duyệt |
| Healthcheck gọi external Internet và fail do DNS | Phụ thuộc ngoài, proxy, firewall hoặc CA | Dùng probe nội bộ; tách kiểm tra downstream |
| Sự cố xảy ra nhưng health status vẫn healthy | Probe quá nông, interval quá lớn, không đo đúng failure mode | Bổ sung synthetic monitoring/metrics |
| Container vừa bị OOMKill nhưng `healthy` trước đó | Probe không dự báo memory exhaustion | Đọc OOM events, memory cgroup, `docker stats` trend |
| Health logs không có lỗi cũ | Docker chỉ lưu vài bản ghi gần đây | Xuất logs/events ra hệ thống tập trung |
| Health endpoint bị khai thác từ ngoài | Endpoint public, tiết lộ thông tin | Bind nội bộ, giảm thông tin, auth/network policies |
| `/live` healthy nhưng `/ready` fail | App alive nhưng chưa thể phục vụ | Quyết định signal nào dùng cho Docker health |
| Host `curl localhost` thành công nhưng healthcheck fail | Host published port khác namespace URL probe | Kiểm tra probe từ container và HTTP status |

### Quy trình điều tra ngắn

1. Xác nhận **Engine, container ID và image ID** được kiểm tra.
2. Đọc `docker ps` để phân biệt `running/exited` với `starting/healthy/unhealthy`.
3. Inspect `.Config.Healthcheck`: lệnh, interval, timeout, retries, start period và start interval khi có.
4. Inspect `.State.Health`: probe gần đây, exit code, FailingStreak, thời điểm.
5. Đọc logs ứng dụng; thử probe thủ công bên trong container với công cụ có sẵn.
6. Xác định endpoint sử dụng loopback hay network service, HTTP status và timeout.
7. Đối chiếu timeline startup thật, CPU/RAM/I/O pressure, DB migration và dependencies.
8. Sửa điều kiện probe/tham số, build/recreate nếu cần, xác minh lại từ `starting` đến `healthy`.
9. Thu thập metrics, events, alert và kết quả kiểm thử trong môi trường triển khai thật.

Đừng tự động xóa container/volumes hoặc tắt healthcheck chỉ để dập cảnh báo. Thao tác recreate có thể làm mất dữ liệu trong writable layer nếu dữ liệu chưa được lưu bền vững.

## 18. Chọn tham số bằng số liệu, không bằng cảm giác

Giả sử một API có dữ liệu quan sát:

```text
Startup time:
  p50 = 8 giây
  p95 = 22 giây
  p99 = 36 giây

Probe latency:
  p50 = 30 ms
  p99 = 400 ms
  hiếm khi tới 800 ms dưới CPU throttling

Rủi ro:
  Lỗi sẵn sàng kéo dài cần được phát hiện trong khoảng 1 phút
```

Đây là **số liệu giả định** để luyện cách suy luận, không phải giá trị khuyến nghị chung cho mọi service.

Một cấu hình tham khảo có thể là:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=45s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

Nếu có Engine hỗ trợ và muốn kiểm tra startup nhanh hơn:

```dockerfile
HEALTHCHECK --interval=10s --timeout=2s \
  --start-period=45s --start-interval=3s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]
```

### Cách đánh giá

- **Start period 45s** lớn hơn p99 startup 36s, có khoảng đệm, nhưng vẫn cần xử lý những lần startup ngoại lệ.
- **Timeout 2s** cao hơn p99 probe latency 400 ms trong giả định, cho phép độ trễ ngắn nhưng tránh chờ quá lâu.
- **Interval 10s** cân bằng phát hiện lỗi với overhead, nhưng cần tính khả năng CPU throttling và cluster size.
- **Retries 3** dung thứ một số lỗi ngắn, khiến việc chuyển unhealthy cần nhiều kỳ probe hơn.
- Nếu app report PASS quá sớm rồi phụ thuộc mới sẵn sàng sau, start period sẽ không sửa logic readiness sai.

### Không thể thay một quy trình đo bằng một phép nhân

Phát biểu “`interval=10s,retries=3` nghĩa là báo lỗi đúng sau 30s” là **không đủ chính xác**. Còn phụ thuộc vào:

- Thời điểm lỗi bắt đầu tương đối với probe.
- Probe kết thúc ngay hay sát timeout.
- Thời lượng `start-period`/`start-interval`.
- Scheduler của Docker daemon, host CPU, I/O và contention.
- Hệ thống downstream mất bao lâu để nhận và xử lý health status.

Với service có SLA phát hiện lỗi nghiêm ngặt, phải đo end-to-end từ lúc tạo failure tới lúc alert/traffic reroute và điều chỉnh hệ thống quan sát/orchestration, không chỉ chọn vài cờ HEALTHCHECK.

## 19. Healthcheck không tự bảo đảm tính sẵn sàng của hệ thống

Một service chỉ có một container:

```text
nginx -> api container
```

Nếu API unhealthy nhưng nginx vẫn gửi request đến nó, healthcheck không tự loại API khỏi traffic. Muốn thay đổi routing, cần **load balancer/orchestrator thực sự tiêu thụ health status hoặc endpoint readiness** và áp dụng chính sách.

Với nhiều replicas, cần kết hợp:

1. **Readiness để điều phối traffic** và tránh gửi request tới instance chưa sẵn sàng.
2. **Liveness và process monitoring** để phát hiện treo/hỏng.
3. **Startup policy** tránh kill các instance đang khởi tạo hợp lệ.
4. **Graceful shutdown** để xử lý request đang chạy khi deploy.
5. **Retry/backoff và circuit breaker** khi phụ thuộc tạm lỗi.
6. **Limits CPU/RAM** để không gây OOM hoặc starvation kéo dài.
7. **Observability** ghi latency, errors, saturation, health transitions và user impact.

Docker standalone `HEALTHCHECK` là một **tín hiệu**, không phải một dịch vụ self-healing/HA độc lập. Health status cũng không chứng minh Docker image đã được quét lỗ hổng, package/CA đã đúng hoặc dữ liệu volume an toàn.

### Liên hệ memory OOM và startup chậm

Nếu container bị CPU throttling hoặc memory pressure, healthcheck có thể timeout dù logic ứng dụng vẫn đúng. Ngược lại, một health endpoint chạy nhanh không đo được tất cả bộ nhớ/native dependencies. Khi OOM killer kết thúc process chính, container lifecycle chuyển sang exited và healthcheck không còn tiếp tục theo chu kỳ như container đang chạy.

Cần chẩn đoán **tài nguyên và health cùng nhau**, tránh điều chỉnh `timeout` quá lớn để che giấu việc service không đạt SLO.

## 20. Bảo mật và an toàn vận hành của healthcheck

### Quyền và dữ liệu nhạy cảm

Healthcheck là một lệnh thực thi trong môi trường container. Nếu nó gọi shell script phức tạp, truy cập file credentials, đăng nhập database hoặc gọi ra mạng, đó cũng là một **bề mặt lỗi và lộ dữ liệu**.

Các nguyên tắc:

- Không nhúng mật khẩu, API keys, bearer tokens vào lệnh `HEALTHCHECK`, Dockerfile, `docker inspect` output hoặc health log.
- Tránh in connection strings, response body chứa PII hoặc thông tin nội bộ nhạy cảm ra stdout/stderr của probe.
- Nếu cần kiểm tra dependency có xác thực, cấp quyền tối thiểu bằng cơ chế secrets phù hợp, đồng thời xem xét khả năng lộ qua process arguments/logs.
- Chỉ cho phép health endpoint trả thông tin tối thiểu; **không** public stack trace, hostname, runtime version hoặc cấu hình nội bộ.
- Dùng non-root runtime, filesystem permission và network policy phù hợp; healthcheck không nên yêu cầu thêm `--privileged`.
- Không cho probe ghi dữ liệu nghiệp vụ hoặc tạo tài nguyên có side effects.
- Có timeout ở cả HTTP client và Docker; tránh script treo gây tích lũy processes.
- Khi image thay đổi, xác minh tool probe vẫn có mặt trong **final image**.
- Nếu dùng shell form, escape/quote cẩn thận; tránh nội suy dữ liệu không tin cậy vào lệnh shell.

### Rủi ro healthcheck quá sâu

Ví dụ mỗi 5 giây một probe thực hiện truy vấn database nặng. Với 200 container, số lượng kiểm tra có thể tạo tải đáng kể, nhất là trong lúc database đang yếu. Kết quả là healthcheck có thể **làm trầm trọng thêm sự cố**.

Nên giữ probe ngắn, dùng cached state khi hợp lý, phân tầng checks (local readiness vs external synthetic monitoring) và đặt rate limit/timeout cho các dependency checks. Không dùng một healthcheck như một bài load test lặp đi lặp lại.

## 21. Checklist trước khi phát hành

| Câu hỏi | Tiêu chí cần xác minh |
| --- | --- |
| Healthcheck đo điều gì? | Liveness/readiness được định nghĩa rõ theo chức năng |
| Container có listener ở đúng cổng? | Probe gọi đúng namespace, URL và port nội bộ |
| Exit code 0/1 được xử lý đúng? | HTTP 503/connection error khiến probe fail |
| Probe có thể chạy trong final image? | Có binary và dependencies cần thiết, không phụ thuộc shell thiếu |
| Interval được chọn dựa trên gì? | Overhead vs yêu cầu phát hiện lỗi được đo |
| Timeout có hợp lý? | Lớn hơn probe latency bình thường, nhỏ hơn ngưỡng chấp nhận treo |
| Retries được chọn thế nào? | Không quá nhạy với transient failures, không che lỗi lâu |
| Start period phản ánh startup p95/p99? | Có headroom và không tạo false unhealthy |
| Probe có PASS quá sớm? | Chỉ trả success sau khi app đạt điều kiện ready thật |
| Có dùng start interval? | Engine/Compose tương thích, nhịp startup đã thử |
| Cấu hình Dockerfile/Compose có nhất quán? | `docker compose config`, `.Config.Healthcheck` |
| Có dùng depends_on với dependency? | Nếu cần, `condition: service_healthy` và app vẫn có retry |
| Unhealthy sẽ dẫn đến hành động gì? | Alert, routing, operator hoặc orchestrator xử lý rõ ràng |
| Docker restart policy có được hiểu đúng? | Không coi unhealthy như process exit |
| Có log và metric history? | Health changes, latency, failures, app logs và resource metrics |
| Probe có làm lộ secret/PII? | Output và lệnh kiểm tra tối thiểu, quyền hạn chế |
| Kiểm tra có gây tải? | Probe cost đo được ở số replica thực |
| Có xử lý failure giữa chừng? | Backoff/reconnect, readiness có thể trở lại healthy |
| Startup khác nhau trên platform/host? | Đo trên AMD64/ARM64, Desktop/production hardware khi cần |
| Có chạy fault injection có kiểm soát? | Test starting, healthy, unhealthy, recovery, timeout |
| Có runbook điều tra? | Inspect logs, config, events, network và resources |
| Có kế hoạch rollout/rollback? | Image digest, Compose recreate, volume và dependency compatibility |

**Tiêu chí vận hành:** khi service thực sự chưa sẵn sàng, health status không được báo khỏe giả; khi service đã sẵn sàng, nó không nên bị báo unhealthy lặp lại chỉ vì một probe quá nặng hoặc timeout quá gắt. Đồng thời, trạng thái health phải được kết nối tới một hành động có chủ đích trong pipeline hoặc hệ thống giám sát.

## 22. Câu hỏi tự kiểm tra

1. Vì sao một container `running` vẫn có thể `unhealthy`?
2. Docker `HEALTHCHECK` khác trạng thái process lifecycle như thế nào?
3. Ba trạng thái `starting`, `healthy`, `unhealthy` chuyển đổi ra sao?
4. `interval` kiểm soát điều gì, và vì sao không nên tính lịch probe như đồng hồ chính xác tuyệt đối?
5. `timeout` áp dụng cho mỗi probe hay cho thời gian khởi động ứng dụng?
6. Vì sao một HTTP probe nên có client timeout ngắn hơn Docker health timeout?
7. `retries=3` đếm ba lỗi tổng cộng hay ba lỗi liên tiếp được tính?
8. Một PASS ở giữa hai chuỗi thất bại ảnh hưởng bộ đếm retries ra sao?
9. `start-period=60s` có hoãn toàn bộ healthcheck 60 giây không?
10. Nếu một probe PASS ở giây 20 của start period 60 giây, rồi sau đó FAIL, những lỗi ấy có được tính không?
11. `start-interval` khác `interval` và `start-period` như thế nào?
12. Vì sao phải xác minh phiên bản Engine/Compose khi dùng `start-interval`?
13. HEALTHCHECK exit code 0 và 1 có ý nghĩa gì? Vì sao không chủ động dùng exit code 2?
14. `CMD` exec form có ưu điểm gì với image không có shell?
15. Tại sao chỉ kiểm tra một TCP port đang mở có thể tạo false healthy?
16. Khi nào Docker healthcheck nên gọi `/ready` thay vì `/live`?
17. Vì sao healthcheck trong container không cần Docker `-p` để gọi `127.0.0.1:8080`?
18. Với API container muốn gọi DB container, `localhost:5432` có đúng không?
19. Hai lệnh inspect nào giúp xem `.Config.Healthcheck` và `.State.Health`?
20. Vì sao Docker Engine standalone không tự restart một container chỉ vì `unhealthy`?
21. Compose `depends_on: condition: service_healthy` giải quyết được phần nào của startup dependency?
22. Vì sao `depends_on` không thay thế retries khi dependency mất kết nối trong runtime?
23. Trong lab Python, khác biệt giữa `/live` và `/ready` là gì?
24. Vì sao giảm `start-period` xuống 5 giây có thể khiến app startup 35 giây bị báo unhealthy?
25. Khi app từ `unhealthy` hồi phục thành `healthy`, có cần Docker restart container mới cập nhật trạng thái không?
26. Những chỉ số CPU, memory hoặc I/O nào có thể làm probe timeout dù endpoint vẫn đúng logic?
27. Làm cách nào ngăn healthcheck làm quá tải chính database đang gặp sự cố?
28. Vì sao không nên ghi token hoặc thông tin nhạy cảm ra output healthcheck?
29. Nếu health status healthy nhưng người dùng vẫn lỗi, cần bổ sung quan sát nào?
30. Trước khi dùng healthcheck làm điều kiện nhận traffic trong production, cần kiểm thử những failure mode nào?

**Ghi nhớ:** **`interval`** điều chỉnh nhịp kiểm tra, **`timeout`** giới hạn thời gian của **mỗi** probe, **`retries`** yêu cầu số lần thất bại **liên tiếp**, còn **`start-period`** dung thứ lỗi trong giai đoạn khởi động chứ **không** trì hoãn mọi probe. Khi được hỗ trợ, **`start-interval`** cho nhịp kiểm tra riêng trong startup. Một lần PASS có thể đánh dấu healthy sớm, và các FAIL sau đó có thể bị tính dù start period danh nghĩa chưa hết. Docker health status **khác** trạng thái chạy/dừng và không tự bảo đảm restart hay HA. Muốn cấu hình đúng, hãy đo startup thực tế, viết probe có ý nghĩa và chi phí thấp, đối chiếu `.Config.Healthcheck`/`.State.Health`, và nối health status vào quy trình giám sát, điều phối, xử lý sự cố phù hợp.
