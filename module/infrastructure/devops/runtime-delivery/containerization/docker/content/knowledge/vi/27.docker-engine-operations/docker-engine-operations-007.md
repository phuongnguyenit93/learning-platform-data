# Đánh giá tác động trước khi dùng các lệnh prune

Ổ đĩa Docker Engine đầy không đồng nghĩa mọi đối tượng đang chiếm chỗ đều là **rác có thể xóa an toàn**. Một container đã dừng có thể đang giữ logs và file chỉ tồn tại trong writable layer để điều tra sự cố. Một image chưa được container nào dùng có thể là bản rollback được chuẩn bị trước. Một named volume không gắn vào container nào có thể chứa cơ sở dữ liệu quan trọng của môi trường đã tạm dỡ. Build cache có thể giúp CI build trong vài phút thay vì tải và biên dịch lại hàng giờ.

Nhóm lệnh `docker ... prune` dọn **các tài nguyên được Docker xác định là không còn tham chiếu hoặc không còn sử dụng theo quy tắc riêng của từng loại**. Chúng **không biết giá trị nghiệp vụ** của dữ liệu, thời hạn giữ logs, kế hoạch rollback hoặc cam kết khôi phục của tổ chức. Vì thế, tiêu chí “unused/dangling” chỉ là **điều kiện kỹ thuật để cân nhắc**, không phải sự phê duyệt xóa.

Bài thuộc chương **Vận hành Docker Engine** của module Docker. Người học sẽ đối chiếu `container prune`, `image prune`, `network prune`, `volume prune`, `system prune`, `builder prune` và `buildx prune`, xác định phạm vi ảnh hưởng trước khi xóa, kiểm kê bằng các lệnh chỉ đọc, phân tích tương tác giữa nhiều loại tài nguyên và xây dựng quy trình dọn an toàn cho Docker Compose/BuildKit/CI.

> **Nguyên tắc an toàn của bài:** Không chạy một lệnh `prune` nào trên Docker host dùng chung hoặc có dữ liệu quan trọng chỉ để học. Các đoạn lệnh `prune` trong bài là **cú pháp để phân tích rủi ro**, không phải yêu cầu thực thi. Bài lab thực hành chính dùng thao tác đọc-only hoặc tài nguyên tự tạo với tên riêng; nếu cần thử xóa hàng loạt, chỉ làm trên **Docker Engine/VM dùng một lần, có thể hủy hoàn toàn** sau khi được phép.

## 1. Trước khi dọn: xác định mục tiêu và ranh giới tin cậy

Một yêu cầu “dọn Docker để lấy lại 20 GB” cần ít nhất năm câu trả lời:

1. **Đúng máy nào?** Docker CLI đang trỏ tới Docker Engine local, Docker Desktop Linux VM, máy từ xa hay shared CI builder?
2. **Đĩa nào đầy?** Disk của daemon, disk của BuildKit builder độc lập, filesystem chứa volumes hay dung lượng của VM image Docker Desktop?
3. **Tài nguyên nào đang chiếm chỗ?** Containers dừng, images ít dùng, cache build, local volumes hay log files?
4. **Ai có thể bị ảnh hưởng?** Compose projects, môi trường staging, CI, rollback images, database volumes, bên sở hữu external networks và jobs đang chạy?
5. **Có đường phục hồi đã kiểm chứng chưa?** Image có thể pull lại đúng digest? Volume có backup/restore? Logs đã được lưu tập trung? Private dependencies còn khả dụng?

```mermaid
flowchart TD
    A["Disk pressure / yêu cầu dọn Docker"] --> B["Xác định Docker context/daemon/builder"]
    B --> C["Đo docker system df -v<br/>buildx du, inventory resources"]
    C --> D{"Có container, volume hoặc<br/>artifact có giá trị cần giữ?"}
    D -->|"Có/chưa biết"| E["DỪNG: xác minh owner, backup,<br/>logs, rollback và dependencies"]
    D -->|"Đã phân loại"| F["Chọn prune cụ thể nhất<br/>theo loại và scope"]
    F --> G["Đánh giá candidates, label/time,<br/>race với job đang chạy"]
    G --> H{"Được phê duyệt, có rollback?"}
    H -->|"Chưa"| E
    H -->|"Có"| I["Thực hiện trong maintenance window<br/>và ghi audit trail"]
    I --> J["Đo dung lượng, kiểm thử<br/>và ghi nhận hậu quả"]
```

**Đường đi mặc định nên là quan sát → phân loại → dọn có phạm vi → xác minh**, thay vì gõ `docker system prune -a --volumes -f` ngay khi nhận cảnh báo disk.

## 2. Phân biệt "unused", "dangling", "stopped" và "reclaimable"

Các từ xuất hiện trong Docker CLI không có cùng nghĩa ở mọi nhóm tài nguyên:

| Từ | Nghĩa kỹ thuật thường gặp | Hiểu nhầm nguy hiểm |
| --- | --- | --- |
| **Stopped container** | Container không chạy nhưng đối tượng container vẫn tồn tại | “Không chạy thì không còn log hay dữ liệu đáng giữ” |
| **Dangling image** | Image layer/tag record không còn tên/tag được tham chiếu theo quy tắc của image store | “Mọi dangling image chắc chắn không có giá trị điều tra” |
| **Unused image** | Không được container nào **hiện có** tham chiếu, kể cả container dừng | “Chưa chạy hiện tại thì không cần giữ để rollback” |
| **Unused network** | Network không có endpoint/container tham gia theo tiêu chí prune | “Không có endpoint nghĩa là network này không thuộc hệ thống nào” |
| **Unused volume** | Không được **bất kỳ container hiện có** nào tham chiếu | “Không được gắn thì volume rỗng hoặc đã backup” |
| **Unused build cache** | Build cache records không còn được builder xem là đang sử dụng/được giữ theo chính sách | “Xóa cache không ảnh hưởng hiệu năng hoặc private artifacts” |
| **Reclaimable** | Dung lượng Docker ước tính có thể thu hồi theo cách hạch toán của đối tượng | “Dọn xong sẽ thấy đúng từng đó GB trống trên đĩa host” |

**Đặc biệt với volume:** Một container **đã dừng nhưng còn tồn tại** vẫn có thể tham chiếu volume. Dọn container trước có thể khiến volume đó chuyển từ “đang được tham chiếu” sang “unused” và trở thành đối tượng bị xóa ở lần prune volume tiếp theo.

**Đặc biệt với image:** Một container dừng vẫn có thể giữ image được tham chiếu. Nếu container đó bị prune, image của nó có thể trở thành eligible cho `image prune -a`, ngay cả khi là image đã được chủ động giữ làm bản rollback.

## 3. Bản đồ các lệnh prune và phạm vi thực tế

| Lệnh | Mặc định có thể xóa | Khi mở rộng phạm vi | Điều phải kiểm tra trước |
| --- | --- | --- | --- |
| `docker container prune` | Containers đã dừng, trên **daemon đang kết nối** | `--filter until=...`, `label=...` chọn subset | Container logs, writable layer, state phục vụ debug, owner |
| `docker image prune` | Dangling images | `-a` xóa **mọi image không được container hiện có tham chiếu**, kể cả tagged | Rollback/offline images, khả năng pull/build lại, digest |
| `docker network prune` | Networks không có container tham gia, trừ các mạng mặc định không thể dọn kiểu này | Filters thời gian/labels | Network đặt trước cho deployment hoặc Compose external network |
| `docker volume prune` | **Anonymous local volumes** không được container tham chiếu | `-a / --all` bao gồm **named unused volumes** (API 1.42+) | Database/uploads, backup/restore, external volumes |
| `docker system prune` | Stopped containers, unused networks, dangling images, unused build cache | `-a` mở rộng image; `--volumes` thêm **unused anonymous volumes** | Ảnh hưởng nhiều loại tài nguyên trong một lần |
| `docker builder prune` | Cache build theo builder/backend mặc định | `-a`, `--keep-storage`, filters | CI performance, cache mounts, builder đang phục vụ ai |
| `docker buildx prune` | Cache của **builder được chọn** | `-a` gồm frontend/internal images; lọc loại/tuổi/space policy | Driver/builder, shared cache, dependencies và builds |

Các cờ `-a` **không đồng nghĩa nhau ở mọi lệnh**: với `image prune` là “thêm unused tagged images”; với `volume prune` là “thêm unused named volumes”; còn với `buildx prune` là “cho phép xóa thêm internal/frontend images”. Luôn đọc trợ giúp/phiên bản của **đúng lệnh**.

### 3.1. Prune không có chế độ xem trước phổ quát

Các lệnh Docker CLI prune nêu trong bài **không có một `--dry-run` chung bảo đảm liệt kê chính xác mọi đối tượng sẽ xóa mà không xóa**. `docker system df -v`, `docker ps -a`, `docker image ls` và `docker volume ls` hỗ trợ **ước lượng/kiểm kê**, chứ **không** phải transaction preview nguyên tử của kết quả prune.

Từ lúc kiểm kê đến lúc prune, CI hoặc daemon khác có thể tạo, xóa, attach hoặc detach tài nguyên. Có **race condition** giữa danh sách ứng viên đã được duyệt và danh sách thật lúc command thực thi.

## 4. Container prune: vì sao "container đã dừng" vẫn có giá trị?

Cú pháp để nhận diện:

```text
docker container prune
docker container prune --filter "until=24h"
docker container prune --filter "label=cleanup-approved=true"
```

Đây là **các ví dụ cú pháp, KHÔNG chạy mặc định**. `docker container prune` có thể xóa containers đã dừng trên toàn daemon, không chỉ containers trong thư mục làm việc hoặc Compose project hiện tại.

### 4.1. Các thứ thường mất khi xóa container

- **Writable layer** gắn với container: file/log/cache chỉ lưu trong filesystem container mà không có volume/bind.
- **Container metadata**, ID, một số thông tin `inspect`, restart history/trạng thái và network endpoint.
- **Logs do Docker quản lý gắn với container** có thể không còn truy xuất qua `docker logs CONTAINER_ID`; log backend bên ngoài có retention riêng.
- **Khả năng `docker start` container cũ**. Sau khi đã xóa phải `docker run` hoặc `docker compose up` để tạo lại.
- **Tham chiếu tới image và volumes** có thể biến mất, khiến chúng trở thành ứng viên cho các lệnh prune khác.

`container prune` **không tương đương xóa dữ liệu trong mọi named volume**: named volume thường tồn tại riêng. Nhưng dữ liệu chỉ ở writable layer có thể không phục hồi được nếu chưa sao lưu.

### 4.2. Bộ lọc until dễ gây hiểu nhầm

Theo Docker CLI, `docker container prune --filter "until=24h"` xét **thời điểm container được tạo** (created), **không phải** “đã stopped đủ 24 giờ”. Một container được tạo cách đây một tháng nhưng vừa dừng do lỗi vài phút trước **vẫn có thể thỏa điều kiện tuổi**.

Vì vậy **không dùng `until=24h` làm tiêu chí duy nhất** cho chính sách “chỉ xóa các container đã dừng hơn 24 giờ”. Muốn retention sau sự cố, cần kiểm kê trạng thái/timestamp riêng và có workflow do team vận hành kiểm soát.

### 4.3. Kiểm tra không xóa

```bash
docker context show
docker container ls -a
docker container ls -a --filter status=exited

# Compose containers của đúng project (thay project name).
docker ps -a --filter label=com.docker.compose.project=review-app

# Chọn một ID đã xác minh chủ sở hữu để xem mount và thời gian.
docker inspect --format \
  'name={{.Name}} created={{.Created}} status={{.State.Status}} image={{.Image}}' \
  CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

**Lưu ý:** `status=exited` chỉ là một nhóm trạng thái; container `created` hoặc trạng thái khác có thể có quy tắc xét riêng. Kết quả `docker ps` không phải preview tuyệt đối của toàn bộ container prune candidates. Không đưa secret trong `docker inspect` hoặc logs ra kênh công khai.

## 5. Image prune: phân biệt dangling và unused

Hai lệnh thường được thấy:

```text
docker image prune
docker image prune -a
```

**Câu hỏi quyết định:** Trên Docker daemon hiện tại, image này có **container hiện có** nào đang tham chiếu không? Docker không tự hiểu image đó là bản **rollback được giữ dự phòng**.

| Tình huống image | `image prune` | `image prune -a` | Vì sao? |
| --- | --- | --- | --- |
| Image dangling, không còn container tham chiếu | Có thể bị xóa | Có thể bị xóa | Không có tag/đối tượng giữ lại |
| Image tagged `api:rollback-v2`, không container tham chiếu | Thường giữ | **Có thể bị xóa** | `-a` mở rộng sang unused tagged images |
| Image đang được container running tham chiếu | Giữ | Giữ | Còn container reference |
| Image đang được container stopped tham chiếu | Giữ | Giữ **chừng nào container còn** | Container dừng vẫn là reference |
| Image vừa mất reference do container prune | Tùy image/tag | Có thể bị xóa | Kết quả phụ thuộc thứ tự thao tác |

Các images có thể chia sẻ layers. Việc xóa một tag/image không đồng nghĩa giải phóng tổng kích thước ảo của nó: layer đang được image khác dùng sẽ không được reclaim. Ngược lại, một image local chưa có container nào có thể cần thiết khi registry bị gián đoạn hoặc deployment không được phép tải mạng.

### 5.1. Kiểm kê image trước khi xóa

```bash
docker image ls -a
docker image ls --filter dangling=true
docker system df -v

# Chọn image cụ thể và xem tags/digests.
docker image inspect IMAGE_ID

# Những container hiện có đang dùng image có thể kiểm tra qua docker ps -a.
docker ps -a --no-trunc
```

Nếu mục tiêu là giải phóng images cũ, **đánh giá rollback plan** trước khi chạy `image prune -a`: pin digest trong manifest/registry, xác minh quyền pull, network egress, image signature/provenance và thời gian khôi phục.

Không suy rằng `docker pull repo:tag` ngày mai chắc chắn tải lại **cùng bytes** như hôm nay; tags có thể thay đổi. Dùng digest hoặc artifact chính thức có kiểm chứng.

## 6. Volume prune: vùng rủi ro mất dữ liệu cao nhất

Docker volume được thiết kế để tồn tại độc lập với container. Một named volume có thể chứa PostgreSQL database, uploads, state của queues hoặc dữ liệu người dùng, dù container sử dụng nó đã bị dỡ từ nhiều tuần trước.

Theo Docker CLI hiện hành:

```text
docker volume prune          # Chỉ unused anonymous local volumes (mặc định)
docker volume prune --all    # Thêm unused named local volumes (API 1.42+)
```

**"Unused" ở đây nghĩa là không có container hiện có nào tham chiếu**, chứ không phải volume rỗng, không còn giá trị, không có tên hay không thuộc project đang chạy.

| Volume | Container reference? | `volume prune` | `volume prune --all` |
| --- | --- | --- | --- |
| Anonymous volume không được container nào tham chiếu | Không | **Có thể xóa** | **Có thể xóa** |
| Named volume `project_db-data`, không tham chiếu | Không | Giữ mặc định | **Có thể xóa** |
| Named volume có container **stopped** tham chiếu | Có | Giữ | Giữ |
| Volume đang được container running tham chiếu | Có | Giữ | Giữ |
| Volume do Compose khai báo `external: true`, không có container tham chiếu | Không | Phụ thuộc kiểu anonymous/named | **Không được Compose bảo vệ khỏi Docker volume prune --all** |

**External volume là ngoại lệ của Compose ownership, không phải một lá chắn trước daemon-wide volume prune.** Khi `docker compose down` không xóa external volume, điều đó **không chứng minh** `docker volume prune --all` sẽ giữ nó nếu volume không còn được container tham chiếu.

### 6.1. Rủi ro lan truyền theo chuỗi

```mermaid
flowchart LR
    C["Container db đã dừng<br/>vẫn giữ reference"] --> V["Named volume db-data<br/>có dữ liệu quan trọng"]
    C -->|"container prune"| D["Container bị xóa"]
    D --> U["Volume không còn reference"]
    U -->|"volume prune --all"| X["Volume có thể bị xóa<br/>không có Undo"]
    V -. "Không backup thì mất dữ liệu" .-> X
```

Đặc biệt nguy hiểm khi một job tự động chạy `container prune` định kỳ, sau đó job khác chạy `volume prune --all`. **Mỗi job có thể được xem là “dọn tài nguyên unused”, nhưng tổ hợp gây mất dữ liệu**.

### 6.2. Kiểm kê và bảo vệ volumes

```bash
docker volume ls
docker volume ls --filter dangling=true
docker system df -v

# Chỉ chọn volume đã biết, không in dữ liệu nhạy cảm.
docker volume inspect project_db-data

# Kiểm tra containers của project, kể cả container đã dừng.
docker ps -a --filter label=com.docker.compose.project=project
```

`docker volume ls --filter dangling=true` là **cách tìm ứng viên không có container tham chiếu**, không phải bằng chứng chúng được phép xóa.

Trước khi cân nhắc xóa named volume cần có: owner, hệ thống liên quan, dữ liệu/backup có giá trị hay không, retention, snapshot đã kiểm tra, restore test và xác nhận không có workload đang chuẩn bị attach. Chỉ xem `Mountpoint` không đủ xác định nội dung an toàn để xóa.

**Không dùng `--force` để bỏ qua đánh giá**: cờ `-f` chỉ bỏ prompt tương tác, không làm lệnh an toàn hơn.

## 7. Network prune: "không có endpoint" không đồng nghĩa vô chủ

```text
docker network prune
docker network prune --filter "until=24h"
docker network prune --filter "label=cleanup-approved=true"
```

Docker dọn các mạng không còn được container sử dụng theo quy tắc engine, chủ yếu là những user-defined networks, chứ không xóa các built-in networks mặc định chỉ bằng lệnh prune này.

Một network `backend_shared` có thể được operator tạo **trước** để hai Compose projects gắn vào. Nếu cả hai project đều `down`, network đó có thể tạm thời không có endpoint. **Docker network prune có thể dọn nó**, dù các Compose files tiếp tục khai báo:

```yaml
networks:
  shared:
    external: true
    name: backend_shared
```

Lần `docker compose up` sau sẽ gặp lỗi external network không tồn tại; Compose không tự tạo nó vì `external: true` nói network do bên ngoài quản lý.

### 7.1. Kiểm tra network và labels trước

```bash
docker network ls
docker network inspect backend_shared
docker network ls --filter label=com.docker.compose.project=project
```

Không phải mọi network có giá trị quản trị đều có labels đầy đủ. Một network external hoặc được tạo bằng script/provisioner có thể **không có Docker Compose project label**. Hãy kiểm tra tài liệu hạ tầng, owner và khả năng tạo lại network cùng subnet/driver/options.

**Prune network có thể cắt đường kết nối của deployment sắp chạy** và làm thay đổi quy trình attach/firewall, dù không làm mất database bytes trực tiếp.

## 8. System prune: một lệnh tác động nhiều loại tài nguyên

Một số hướng dẫn trên mạng khuyên:

```text
docker system prune
docker system prune -a
docker system prune --volumes
docker system prune -a --volumes -f
```

Đây là **bốn mức phạm vi khác nhau**, không phải lệnh đồng nghĩa.

| Lệnh | Phạm vi theo Docker Docs hiện hành |
| --- | --- |
| `system prune` | Stopped containers, unused networks, dangling images, unused build cache |
| `system prune -a` | Như trên **cộng unused tagged images** không có container tham chiếu |
| `system prune --volumes` | Như mặc định **cộng unused anonymous volumes** |
| `system prune -a --volumes` | Gồm các nhóm trên; tác động đồng thời lớn, dễ bỏ sót sự phụ thuộc giữa chúng |
| Thêm `-f` | **Chỉ bỏ xác nhận**, không giới hạn mục tiêu |

**Điểm cần nhớ:** `docker system prune --volumes` **không có cùng phạm vi với** `docker volume prune --all`. Theo Docker Docs, `system prune --volumes` nhắm tới unused **anonymous** volumes, còn `volume prune --all` có thể xóa cả **named volumes** không tham chiếu.

`system prune` còn dọn **BuildKit cache**, gồm những cache mounts được tạo bằng `RUN --mount=type=cache` nếu đủ điều kiện. Như vậy một thao tác tưởng chỉ dọn container/image có thể làm CI compile chậm đáng kể.

### 8.1. Lệnh hệ thống không có phạm vi project

`docker system prune` làm việc với **daemon được chọn**, không biết bạn vừa `cd` vào thư mục nào hoặc đang muốn dọn Compose project gì. Docker context có thể trỏ tới:

- Local Docker Engine trên Linux.
- Docker Desktop daemon bên trong Linux VM.
- Remote Docker Engine dùng qua SSH/TCP/TLS.
- Shared runner host phục vụ nhiều pipeline hoặc nhiều nhóm.

Đừng coi thông báo tương tác “Are you sure?” là bản kiểm kê đầy đủ các tài nguyên thuộc đúng owner. Prompt chỉ nhắc **nhóm** đối tượng, không thể tự xác minh dữ liệu có backup hoặc image có trong rollback plan.

### 8.2. System prune theo tuổi/nhãn vẫn phải xem phạm vi

Ví dụ cú pháp:

```text
docker system prune --filter "until=24h"
docker system prune --filter "label=cleanup-approved=true"
```

Theo tài liệu system prune, bộ lọc `until` áp dụng cho containers, images và networks theo timestamp phù hợp, **không thể mặc định coi đó là một quy tắc thời gian chung cho named volumes và mọi loại build cache**. `label` cũng phụ thuộc việc từng resource có labels và loại resource hỗ trợ filter.

**Không dùng một filter “trông hợp lý” trên system prune làm bằng chứng rằng tất cả đối tượng bị xóa đều thuộc một dự án.** Tốt hơn là chạy chiến lược phân loại theo resource trước, với quyền hạn và phê duyệt riêng cho dữ liệu.

## 9. Builder prune và buildx prune: cache là tài nguyên vận hành

BuildKit cache có thể gồm source contexts, results từ `RUN`, compiler layers, artifact downloads và cache mounts của Maven/Gradle/npm/apt. Dọn cache có thể tăng network egress, thời gian CI, tải lên private registry và thời gian phục hồi khi build lại image.

### 9.1. Docker builder prune

```text
docker builder prune
docker builder prune -a
docker builder prune --filter "until=24h"
docker builder prune --keep-storage 20GB
```

`docker builder prune` nhắm tới build cache; `-a` cho phép loại bỏ **toàn bộ unused build cache**, không chỉ dangling cache records theo cơ chế builder này. `--keep-storage` đặt mục tiêu lượng cache được giữ theo tùy chọn hiện có, **không phải một cơ chế giữ riêng artifacts mà nhóm vận hành đánh dấu bằng file bất kỳ**.

### 9.2. Docker buildx prune

```text
docker buildx ls
docker buildx du

# Chỉ để đọc cú pháp; KHÔNG chạy các lệnh xóa nếu chưa duyệt.
docker buildx prune --filter "until=24h"
docker buildx prune --filter "type=source.local"
docker buildx prune --max-used-space 20GB
docker buildx prune -a
```

`docker buildx prune` tác động tới cache của **builder được chọn**. Docker Buildx có thể có nhiều builders với drivers `docker`, `docker-container` hoặc backend khác. Vì thế phải biết builder nào đang được sử dụng trước khi đo hoặc dọn.

Trong Buildx:

- `-a / --all` cho phép xóa thêm **internal/frontend images** như những artifacts hỗ trợ Dockerfile frontend.
- `--filter until=24h` xét cache records theo **tuổi sử dụng** của BuildKit, không đồng nhất với `container prune until` dựa trên creation time.
- `--max-used-space`, `--min-free-space`, `--reserved-space` là các lựa chọn điều tiết dung lượng hiện có; cách GC vận hành còn tùy builder driver.
- `--filter "type=exec.cachemount"` có thể nhắm tới cache mounts; những mounts này có thể chứa private dependencies/metadata và đang hữu ích cho builds khác.

**Cẩn thận:** `docker system df -v` chỉ nói về daemon. Builder `docker-container` hoặc remote BuildKit có phạm vi disk/cache riêng; cần phối hợp `docker buildx ls`, `docker buildx du` và thông tin nơi builder lưu trữ để biết đĩa nào thật sự được giải phóng.

### 9.3. Garbage collection thường tốt hơn cron prune cực đoan

BuildKit hỗ trợ **garbage collection policies** theo tuổi/lượng cache và các ngưỡng `reservedSpace`, `maxUsedSpace`, `minFreeSpace` ở những builder versions/drivers có hỗ trợ. Nhiều cài đặt có GC mặc định.

Thay vì chạy `buildx prune -a -f` sau mỗi CI job, nên:

1. Tách builder của nhánh/PR chưa tin cậy khỏi builder phát hành.
2. Giới hạn dung lượng và tuổi cache theo khối lượng build thực tế.
3. Bảo vệ cache chứa dependencies nội bộ bằng quyền phù hợp.
4. Theo dõi cache hit rate, thời gian build, dung lượng và tốc độ tăng.
5. Điều chỉnh GC/retention trước khi dùng xóa sạch mọi cache.

**Chú ý chuỗi cung ứng:** BuildKit secret mounts không lưu trực tiếp giá trị secret vào image/cache theo thiết kế, nhưng script build vẫn có thể **ghi secret vào output hoặc cache mount**. Cache được dọn không thay cho revoke/rotate credential khi có sự cố lộ dữ liệu.

## 10. Các bộ lọc: label, until và vì sao không phải hàng rào an toàn tuyệt đối

### 10.1. Label filter

Docker CLI hỗ trợ `--filter` với `label=KEY`, `label=KEY=VALUE` hoặc `label!=...` trên những resource families có hỗ trợ. Ví dụ một object do CI tạo có:

```text
cleanup.owner=ci-review
cleanup.approved=true
environment=ephemeral
```

Một strategy dọn theo label có thể **ít rộng hơn** quét cả daemon, nhưng:

- Không phải object nào cũng được gắn label lúc tạo; thiếu label **không có nghĩa được phép xóa**.
- Image, containers, networks, volumes có **nguồn gốc labels khác nhau**; label của một container không tự lan sang image/volume/network.
- Label không chứa thông tin backup/retention thật trừ khi quy trình quản trị bảo đảm nó được cập nhật.
- Bộ lọc phủ định `label!=keep` thường nguy hiểm hơn bộ lọc **allowlist dương** như `label=cleanup.approved=true`.
- Không phải loại cache BuildKit nào cũng có label filter tương đương Docker objects.

### 10.2. Nhiều filters kết hợp thế nào?

Theo Docker CLI của các resource prune thông thường:

- Nhiều filters **khác khóa** được kết hợp kiểu **AND**: ví dụ `label=cleanup.approved=true` **và** `until=168h`.
- Nhiều filter **cùng khóa** có thể được kết hợp kiểu **OR**: ví dụ `label=team=a` **hoặc** `label=team=b`.
- Buildx cache filters có cú pháp/operators riêng (`=`, `!=`, `~=`) và các selectors được kết hợp theo chính sách Buildx, **không suy từ Docker image/volume filters**.

Đừng tự gộp labels/filters bằng một script mà chưa xác minh semantics của lệnh/phiên bản. Một biểu thức OR ngoài dự kiến có thể mở rộng tập đối tượng bị dọn.

### 10.3. Until không đồng nghĩa “không dùng trong N ngày”

| Lệnh | Một số ý nghĩa cần nhớ với `until` |
| --- | --- |
| `container prune` | Xét tuổi **tạo container**; không phải thời gian từ lần stopped gần nhất |
| `image prune` | Xét thời điểm **tạo image** theo metadata/Engine |
| `network prune` | Xét thời điểm **tạo network** |
| `volume prune` | **Không có `until` như các loại trên**; chủ yếu hỗ trợ label filters |
| `buildx prune` | Xét cache records theo tiêu chí **last used/age** của BuildKit |

Định dạng `until` có thể là duration `24h` hoặc timestamp do CLI/daemon xử lý. Với Docker daemon remote và timestamp không có timezone offset, **timezone của daemon** có thể ảnh hưởng kết quả. Dùng mốc thời gian rõ timezone và kiểm tra source-of-truth khi vận hành đa vùng.

## 11. Checklist kiểm kê *chỉ đọc* trước khi đề xuất prune

### 11.1. Xác minh đúng Docker context và daemon

```bash
docker context show
docker context ls
docker version
docker info
```

`docker info` có thể cho biết Docker Root Dir, storage driver, rootless/security options và cấu hình tài nguyên; **không đăng toàn bộ output lên kênh công khai** vì có thể lộ thông tin nội bộ. Phân biệt Docker CLI của laptop với daemon thực trên server/VM.

**Nếu không chắc đang trỏ tới daemon nào, dừng ngay kế hoạch prune.** Không xác nhận dựa trên tên terminal hoặc thư mục đang mở.

### 11.2. Đo nguồn tiêu thụ dung lượng trước

```bash
docker system df
docker system df -v
docker container ls -a --size
docker image ls -a
docker volume ls
docker network ls
```

Diễn giải:

- `docker system df` tóm tắt số lượng/tổng dung lượng/reclaimable cho images, containers, volumes và build cache tùy runtime/version.
- `docker system df -v` cho biết chi tiết image shared/unique size, container writable size và volume usage ở điều kiện driver hỗ trợ.
- `docker container ls -a --size` giúp tìm writable layer lớn nhưng **không tính thay toàn bộ dung lượng logs/volumes**.
- `docker volume ls` liệt kê volumes, không chứng minh volume nào đã được backup.
- `docker network ls` giúp xác định networks, **không cho biết dung lượng đáng kể** vì network metadata thường không phải thủ phạm disk chính.

**Reclaimable không phải con số GB sẽ xuất hiện chính xác trên disk host.** Shared image layers, cache records, filesystem accounting, Docker Desktop sparse disk/VM và các tiến trình còn giữ file mở có thể làm chênh lệch kết quả.

### 11.3. Kiểm tra builder và build cache riêng

```bash
docker buildx ls
docker buildx du
```

Nếu dùng nhiều builders, cần xác định **builder nào thực sự chạy builds cần giải phóng dung lượng**. Không dùng `docker buildx prune` theo thói quen khi job CI đang build hoặc khi cache nằm ở builder production có SLA về thời gian.

### 11.4. Kiểm kê containers/volumes theo project và labels

```bash
# Thay PROJECT bằng project name đã xác minh.
docker ps -a --filter label=com.docker.compose.project=PROJECT
docker network ls --filter label=com.docker.compose.project=PROJECT
docker volume ls --filter label=com.docker.compose.project=PROJECT

# Chỉ đọc thông tin service/container của một project Compose.
docker compose -p PROJECT ps -a
docker compose -p PROJECT config
```

**Không có project label không có nghĩa resource không được sử dụng**: external networks, host-created volumes, image caches hoặc container do `docker run` tạo có thể không mang labels Compose.

### 11.5. Ghi lại bằng chứng tối thiểu

Với từng object dự kiến xóa, lập hồ sơ:

| Trường bằng chứng | Ví dụ điền trong phiếu thay đổi |
| --- | --- |
| Docker context/daemon | `ci-runner-02`, driver/version, host owner |
| Resource type/ID | Container ID / image digest / volume name / builder ID |
| Owner và môi trường | `team-payments`, `review-pr42` |
| Tình trạng và timestamps | Stopped lúc nào, created lúc nào, cache last-used |
| Reference hiện tại | Container → image/volume, network endpoints, cache builder |
| Giá trị nghiệp vụ | DB data, logs pháp lý, rollback image, private dependency |
| Khả năng khôi phục | Backup ID + restore test, image digest và quyền pull |
| Tác động dự kiến | Dung lượng ước lượng, downtime, build-cache miss, network recreation |
| Phê duyệt/rollback | Owner xác nhận, thời điểm bảo trì, người trực |

Chỉ sau khi hồ sơ này được phê duyệt mới xem xét một lệnh xóa. **Đừng biến một command prune hàng loạt thành thay thế cho phiếu change management**.

## 12. Tình huống mô phỏng: dự đoán chính xác tác động theo thứ tự

Giả sử Docker Engine có các object sau, **đây là bảng giả định để suy luận, không phải dữ liệu thực từ máy bạn**:

| ID mô phỏng | Loại | Trạng thái/tham chiếu | Giá trị có thể cần giữ |
| --- | --- | --- | --- |
| C1 | Container `api-running` | Running, dùng image I1 và volume V1 | Traffic production |
| C2 | Container `api-debug-old` | Stopped, dùng image I2 và volume V2 | Logs + writable layer điều tra |
| I1 | Image `api:current` | Được C1 tham chiếu | Bản production |
| I2 | Image `api:rollback` | Được C2 tham chiếu | Bản rollback |
| I3 | Image `tool:old` | Tagged nhưng không container tham chiếu | Có thể dùng để xử lý sự cố |
| V1 | Named volume `prod_db` | Được C1 tham chiếu | Database production |
| V2 | Named volume `debug_snapshot` | Được C2 tham chiếu | Dữ liệu để điều tra |
| V3 | Named volume `retained_backup` | Không container tham chiếu | Backup chưa xác minh |
| V4 | Anonymous volume | Không container tham chiếu | Không rõ; cần kiểm tra |
| N1 | User-defined network `shared-ingress` | Có endpoint C1 | Kết nối production |
| N2 | User-defined network `review-ready` | Không có endpoint | Network chuẩn bị cho job kế tiếp |
| B1 | BuildKit cache | Không được builder giữ ở trạng thái active | Tăng tốc CI |

### 12.1. Dự đoán theo lệnh riêng lẻ

| Giả định chỉ chạy **một lệnh** | Những đối tượng có thể là ứng viên | Điều giữ lại theo mô hình |
| --- | --- | --- |
| `container prune` | C2 | C1, các images/volumes chưa bị chính lệnh này xóa |
| `image prune` | Dangling images **nếu có**, bảng không liệt kê | I1/I2/I3 tagged được giữ mặc định |
| `image prune -a` trước khi container prune | I3 | I1 và I2 còn container references |
| `volume prune` | V4 | V1, V2 và named V3 |
| `volume prune -a` trước khi container prune | V3, V4 | V1 và V2 vì còn container references |
| `network prune` | N2 | N1 còn endpoint C1 |
| `system prune` | C2, N2, cache B1, dangling images nếu có | Named volumes được giữ mặc định |
| `system prune -a --volumes` | C2, N2, I2/I3 nếu không còn reference, V4, B1 | I1 và named V1/V2/V3 còn theo loại tài nguyên; **không phải backup đảm bảo** |

**Lưu ý về thứ tự:** Dòng `system prune -a --volumes` là phân tích phạm vi *sau khi những references bị xóa*; Docker Engine/BuildKit vẫn có cơ chế giữ những object đang sử dụng và thứ tự cleanup nội bộ. Không dùng bảng này để tiên đoán chính xác từng image layer hoặc từng MB sẽ được xóa.

### 12.2. Nếu chạy container prune trước volume prune --all

```mermaid
sequenceDiagram
    participant O as Người vận hành
    participant D as Docker Engine
    participant C as C2 (stopped)
    participant V as V2 (named snapshot)
    O->>D: container prune
    D->>C: Xóa C2
    Note over V: Mất reference từ C2<br/>nhưng dữ liệu còn tạm
    O->>D: volume prune --all
    D->>V: Có thể xóa V2<br/>nếu không còn container tham chiếu
    Note over O,V: Không có backup → mất dữ liệu
```

Do đó câu hỏi đúng không chỉ là “lệnh này xóa gì?” mà còn là **“nó khiến tài nguyên nào có thể bị lệnh dọn tiếp theo xóa?”**

## 13. Thực hành an toàn: bài kiểm kê không chạy prune

Bài thực hành mặc định **chỉ đọc**. Trên máy được phép truy cập Docker, bạn có thể làm:

```bash
# 1. Xác định đúng đối tượng vận hành.
docker context show
docker version

# 2. Đo dung lượng và thống kê đối tượng.
docker system df -v
docker ps -a
docker image ls -a
docker network ls
docker volume ls

# 3. Kiểm tra builder đang được dùng.
docker buildx ls
docker buildx du

# 4. Ghi lại kết quả bằng phiếu kiểm kê của bài học.
# KHÔNG CHẠY prune trong bài thực hành mặc định.
```

Sau đó chọn **một container đã dừng** mà bạn có quyền xem, không có thông tin nhạy cảm, và trả lời:

1. Nó được tạo lúc nào? Dừng lúc nào? Vì sao dừng?
2. Nó giữ image ID/digest nào? Image này có vai trò rollback?
3. `docker inspect CONTAINER_ID` cho thấy volumes/bind mounts nào?
4. Logs của container có cần phục vụ incident review không?
5. Nếu xóa container, volume nào trở nên unused?
6. Trên daemon còn project/job khác đang sử dụng cùng image hoặc external network không?
7. Có approval, backup và một kế hoạch `up` hoặc restore cụ thể không?

**Hoàn thành bài khi trả lời được bảy câu hỏi**, không phải khi đã reclaimed nhiều GB. Đây là cách thực hành đánh giá trước thao tác phá hủy mà không gây rủi ro cho host dùng chung.

### 13.1. Tùy chọn phòng lab cô lập (không thực hiện trên shared host)

Nếu người học sở hữu **một Docker Engine/VM hoàn toàn dùng một lần**, có thể tạo đối tượng thử nghiệm có nhãn riêng để quan sát reference (lệnh tạo tài nguyên dưới đây **không chạy prune**):

```bash
# CHỈ chạy trong Docker VM chuyên dụng cho lab và sau khi kiểm tra tên.
docker volume create --label training.owner=prune-lab prune-impact-lab-data

docker container create \
  --name prune-impact-lab-stopped \
  --label training.owner=prune-lab \
  --mount type=volume,source=prune-impact-lab-data,target=/data \
  busybox:1.36 sleep 3600

docker ps -a --filter name=prune-impact-lab
docker volume inspect prune-impact-lab-data
docker inspect --format '{{json .Mounts}}' prune-impact-lab-stopped
```

Container được `docker container create` tạo nhưng chưa chạy, chỉ để minh họa **volume đã được container tham chiếu dù process chưa chạy**. Bạn có thể so sánh với bảng mô phỏng; **không cần chạy bất kỳ lệnh prune nào**.

Khi đã chắc chắn đó là tài nguyên **do chính bạn vừa tạo trong VM lab**, dọn bằng tên cụ thể:

```bash
# Chỉ dọn hai object của lab, KHÔNG dùng prune toàn daemon.
docker rm prune-impact-lab-stopped
docker volume rm prune-impact-lab-data
```

Lệnh `docker volume rm` chỉ chạy sau khi đã xác nhận dữ liệu không có giá trị và không còn container tham chiếu. Nếu đã có object trùng tên từ trước, **không tạo hoặc xóa** chúng; đổi prefix lab và kiểm tra lại owner.

## 14. Compose: down có phạm vi project, prune có phạm vi daemon

Một Compose project thường tạo containers, networks và named volumes theo project name. Khác biệt:

| Lệnh | Phạm vi | Tác động chính |
| --- | --- | --- |
| `docker compose -p app-dev stop` | Service containers của Compose project được chọn | Dừng nhưng giữ container và mounts |
| `docker compose -p app-dev down` | Project/tập Compose files đã chọn | Dừng/xóa service containers và managed networks; mặc định giữ named volumes |
| `docker compose -p app-dev down -v` | Project/tập Compose files đã chọn | **Thêm xóa declared named volumes và anonymous volumes**, trừ external |
| `docker container prune` | **Toàn daemon** | Xóa stopped containers, có thể gồm nhiều Compose projects |
| `docker volume prune --all` | **Toàn daemon** | Có thể xóa named unused volumes từ nhiều projects |
| `docker system prune` | **Toàn daemon** | Dọn nhiều loại tài nguyên đồng thời |

**Cú pháp `docker compose -p PROJECT down` không tự bảo đảm xóa đúng tài nguyên nếu bạn dùng nhầm project name hoặc nhầm bộ `-f` files**. Nhưng nó vẫn có phạm vi quản lý rõ hơn `docker system prune` vốn không hề biết bạn đang làm việc với project nào.

### 14.1. Một named volume đang chờ service quay lại

Giả sử `docker compose down` của staging đã dỡ container/networks và **giữ named volume** `staging_db-data`. Trước khi staging được `up` lại, volume không có container reference.

- `docker system prune --volumes` vẫn giữ named volume theo phạm vi thông thường.
- `docker volume prune --all` có thể **xóa named volume này** nếu không còn container tham chiếu.
- Nếu project dùng **external volume** thì `docker compose down -v` không xóa nó theo mô hình Compose, nhưng `docker volume prune --all` trên Engine vẫn có thể xem nó là unused.

Đừng biến một hoạt động bảo trì tạm dừng ứng dụng thành “dữ liệu cũ không ai dùng”.

## 15. Quy trình phê duyệt và thực thi an toàn trên CI/shared host

### 15.1. Chính sách khuyến nghị

Với Docker host có nhiều chủ sở hữu, cân nhắc chính sách:

1. **Inventory định kỳ:** `docker system df -v`, containers/image/volume/network audit và Buildx usage; ưu tiên quan sát, không tự xóa.
2. **Phân loại owner:** mỗi tài nguyên mới có metadata team/project/environment/retention; không có owner thì không tự động xóa.
3. **Retention riêng theo loại:** containers phục vụ incident 7 ngày, images rollback theo release policy, volumes theo backup/retention, build cache theo age/size; số ngày chỉ là **ví dụ**, không phải chuẩn chung.
4. **Lệnh scope hẹp:** dùng chính xác object IDs hoặc prune theo **positive allowlist labels** khi được phê duyệt, thay vì `system prune -a --volumes -f` cho mọi trường hợp.
5. **Không xóa volumes tự động nếu thiếu kiểm soát:** chỉ xóa khi đã có owner, backup và restore test nếu dữ liệu có giá trị.
6. **Giữ CI builders tách biệt:** ephemeral runner có thể có policy dọn mạnh hơn shared release builder.
7. **Có maintenance window và người trực:** xem job đang chạy, ngắt race với deploy/recover trước khi dọn.
8. **Audit kết quả:** đối chiếu đối tượng thực sự bị xóa, dung lượng trước/sau, regression và thời gian build.

### 15.2. Mẫu phiếu đánh giá thay đổi

```text
Yêu cầu:           Thu hồi dung lượng Docker host ______
Docker context:    ______ (đã xác minh host/daemon)
Builder:           ______ (nếu liên quan BuildKit)
Disk hiện tại:     ______ GiB used, ______ GiB free
Object candidates: Container IDs / image digests / network names / volume names
Loại lệnh dự kiến: ______ (chỉ một nhóm tài nguyên nếu có thể)
Filter/nhãn:       ______
Đối tượng cần giữ: ______
Ảnh hưởng CI:      ______ (cache hit, build latency)
Ảnh hưởng runtime: ______ (logs, rollback, network, data)
Backup/restore:    ______ (ID + đã kiểm thử)
Phê duyệt:         ______ / ______
Thời gian chạy:    ______
Phương án dừng:    ______
Sau thực hiện:     df/health/build check + audit
```

**Không đưa mật khẩu, token hoặc dữ liệu cá nhân vào phiếu.** Lưu evidence ở kho vận hành có phân quyền.

### 15.3. Có nên đặt cron chạy prune -f mỗi đêm?

Không nên trên shared host khi chưa có policy và owner rõ. `-f` bỏ prompt nên dễ bị tự động hóa một cách thiếu giám sát. Nếu thật sự dùng automation dọn rác trên ephemeral CI runner, hãy đảm bảo runner chuyên dụng, không có persistent production volumes, không có shared rollback image requirements, có giới hạn builder cache và hành vi dọn đã được kiểm thử.

**Tuyệt đối tránh** lịch `docker volume prune --all -f` chung cho các máy mà một team có thể tạm tắt database hoặc `docker compose down` để bảo trì.

## 16. Số GB thu hồi có thể khác ước tính

`docker system df` đo những object trong phạm vi Docker daemon. Các yếu tố gây chênh lệch:

- **Shared layers:** hai images có thể cùng tham chiếu một layer; xóa một image không giải phóng toàn bộ kích thước ảo.
- **Containers và log files:** writable layer size khác tổng log/metadata usage.
- **Volumes:** dữ liệu volume có thể nằm trên local filesystem hoặc volume driver/provider riêng, không giống image layer accounting.
- **Buildx builders:** một builder độc lập có storage/cache ở container, VM hoặc remote host khác.
- **Docker Desktop VM disk image:** Docker có thể báo đã reclaim bên trong VM nhưng filesystem host chưa thấy tệp đĩa ảo nhỏ lại ngay, tùy backend/filesystem.
- **Filesystem/snapshots:** copy-on-write, overlay, open file descriptors và snapshots có thể khiến dung lượng host không giảm tuyến tính.
- **Tải lại sau cleanup:** CI pull/build lại image/cache gần như lập tức, khiến mức giảm disk chỉ tồn tại thời gian ngắn.

### 16.1. Đo trước/sau và kiểm thử chức năng

Khi một thay đổi đã được phê duyệt và thực thi bởi người có quyền, ghi nhận:

```bash
# Thực hiện TRƯỚC và SAU thay đổi đã duyệt.
docker system df
docker system df -v
docker buildx du
docker ps -a
docker volume ls
docker network ls
```

Sau cleanup, cần kiểm tra:

1. Các service quan trọng còn `healthy`/`running` theo chuẩn ứng dụng.
2. Các volumes/datasets quan trọng còn và khả năng mount/restore đúng.
3. Tên network external và cấu hình ingress còn tương thích với deployment tiếp theo.
4. Image rollback hoặc image digest được phê duyệt vẫn có thể lấy lại từ nguồn đáng tin.
5. CI build có cache hit rate, thời gian build và khả năng truy cập private dependencies chấp nhận được.
6. Host disk free **thực tế** và alert disk pressure đã thay đổi như mong muốn.

## 17. Nếu lỡ prune nhầm: có thể phục hồi gì?

| Tài nguyên đã bị xóa | Có thể làm gì? | Điều không thể hứa |
| --- | --- | --- |
| Stopped container | Recreate bằng Compose/Dockerfile/image nếu artifact và config còn | Writable layer/log local đã xóa **không tự trở lại** |
| Image tag/layer | Pull lại image theo **digest chính xác** hoặc rebuild từ source đã pin | Tag di động không bảo đảm đúng bytes; registry có thể không còn image |
| User-defined network | Tạo lại đúng driver/subnet/options nếu được quản lý bằng IaC/Compose | Endpoint IDs/IP, firewall/routing state không nhất thiết y nguyên |
| Named volume | Restore từ backup/snapshot đã thử nghiệm | Nếu không backup, Docker không có **Undo prune** |
| Anonymous volume | Chỉ khôi phục từ backup hoặc nguồn độc lập | Không thể lấy lại bằng tên ngẫu nhiên sau khi dữ liệu đã xóa |
| Build cache | Rebuild/download dependencies, khôi phục cache export nếu có | Không bảo đảm thời gian build/chi phí mạng giữ nguyên |

**Khi nghi xóa nhầm dữ liệu:** Dừng ngay các job có thể tạo dữ liệu mới hoặc ghi đè storage; kiểm tra logs/audit được phép; báo owner và khởi động quy trình incident/restore. Không chạy thêm `prune` hoặc thử nhiều câu lệnh `volume rm` để “sửa” lỗi.

Nếu credential từng nằm trong image/cache bị xóa, việc prune **không thu hồi những bản sao đã được push hoặc bị truy cập trước đó**. Cần revoke/rotate token và xử lý artifact theo incident response.

## 18. Troubleshooting: các hiểu nhầm thường dẫn tới cleanup sai

| Hiện tượng hoặc nhận định | Sai ở đâu? | Cách đánh giá |
| --- | --- | --- |
| “Container Exited thì xóa an toàn” | Writable layer/logs có thể còn hữu ích | Check owner, incident retention và mounts |
| “`until=24h` nghĩa là stopped hơn 24h” | Container prune dựa trên **created time** | Xem Created/FinishedAt riêng |
| “`image prune -a` chỉ xóa dangling images” | Nó còn xóa unused tagged images | Liệt kê rollback candidates và registry digests |
| “Named volume không có container thì là rác” | Named volume có thể chứa database đang chờ restore | Backup/owner/retention trước khi xóa |
| “`system prune --volumes` xóa mọi named volumes” | Theo Docs hiện hành nó nhắm tới unused anonymous volumes | Phân biệt với `volume prune --all` |
| “Compose external volume được bảo vệ khỏi mọi prune” | External là khái niệm vòng đời **Compose**, không phải daemon global | Review `volume prune --all` |
| “Network external luôn tồn tại” | `network prune` có thể xóa network không có endpoint | IaC inventory và policy label |
| “`docker system df` là bản xem trước chính xác” | Chỉ là thống kê/ước lượng | Kiểm tra từng object/ref và race |
| “`-f` an toàn hơn vì không hỏi” | `-f` chỉ bỏ prompt | Không dùng auto force thiếu allowlist |
| “Image còn tag nên không bị prune” | `image prune -a` có thể xóa unused tagged image | Kiểm tra references và rollback |
| “Prune cache không ảnh hưởng vận hành” | Build sau có thể tải/build lại lâu, private registry dễ bị overload | Theo dõi builder cache hit/latency |
| “Lệnh prune chỉ dọn project trong thư mục hiện tại” | Prune nhắm tới **daemon**, không phải Compose project | Kiểm tra Docker context và labels |
| “Tất cả unused đều đã tồn tại hơn một ngày” | Các command có điều kiện tuổi khác nhau, có cái không hỗ trợ `until` | Đọc help/docs đúng subcommand |
| “Sau prune đĩa host không giảm, lệnh không làm gì” | Shared layers/Desktop VM/builder khác có thể gây chênh | Đo đúng nơi và accounting |
| “Buildx prune -a nghĩa là xóa tất cả images Docker” | Nó quản lý cache/frontend/internal images của builder | Xem builder driver, `buildx du` và docs |

### 18.1. Cây quyết định nhanh khi thiếu disk

```mermaid
flowchart TD
    A["Disk đầy trên Docker host?"] --> B["Kiểm tra docker context, df -v<br/>và buildx du"]
    B --> C{"Nơi chiếm dung lượng chính?"}
    C -->|"Build cache"| D["Kiểm tra builders, GC policy,<br/>cache scopes, CI dependency"]
    C -->|"Stopped containers"| E["Kiểm tra logs, writable data,<br/>references, incident retention"]
    C -->|"Unused images"| F["Kiểm tra tag/digest,<br/>rollback và registry availability"]
    C -->|"Volumes"| G["Kiểm tra owner, dataset,<br/>backup và restore test"]
    C -->|"Khác"| H["Host logs/VM disk/driver<br/>điều tra đúng storage layer"]
    D --> I["Lập danh sách được phép dọn<br/>theo loại và owner"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Phê duyệt; không dùng system prune<br/>thay cho việc phân loại"]
```

## 19. Bài tập và câu hỏi tự đánh giá

### 19.1. Bài tập đọc-only

1. Trên Docker context được phép, chạy `docker system df -v` và ghi lại container/image/volume/build cache có thể là nguồn chiếm dung lượng chính. **Không chạy prune.**
2. Dùng `docker ps -a` tìm một container đã dừng. Liệt kê file/mount/log cần giữ trước khi xóa và image/volume references sẽ bị giải phóng.
3. Lập bảng về các images: dangling, tagged unused, tagged referenced by stopped container và tagged referenced by running container. Dự đoán sự khác biệt giữa `image prune` và `image prune -a`.
4. Trên giấy, phân tích vì sao `container prune` rồi `volume prune --all` có thể xóa database volume mà `volume prune --all` trước đó chưa xóa được.
5. Với một network `external: true`, xác định owner và điều gì xảy ra nếu `network prune` xóa nó trước lần deployment tiếp theo.
6. So sánh `system prune --volumes` với `volume prune --all` theo loại named/anonymous volumes.
7. Kiểm tra `docker buildx ls` và `docker buildx du`, phân biệt cache của daemon với cache ở builder driver khác.
8. Phân tích ý nghĩa của `container prune --filter "until=24h"` nếu container đã được tạo 30 ngày nhưng vừa dừng 10 phút trước.
9. Thiết kế bộ labels `cleanup.owner`, `cleanup.approved`, `retention` cho CI nhưng chỉ đưa ra **điều kiện đề xuất**, không áp một filter chưa kiểm chứng lên toàn daemon.
10. Điền mẫu phiếu thay đổi mục 15 cho một môi trường staging đã dỡ containers nhưng còn named volume.

### 19.2. Câu hỏi suy luận

1. Vì sao không thể kết luận một volume unused là dữ liệu không cần nữa?
2. `docker container prune` có thể làm thay đổi điều kiện xóa image và volume như thế nào?
3. `image prune` và `image prune -a` khác nhau ở chỗ nào?
4. Một image đã tag `rollback-v1` nhưng không có container tham chiếu có được giữ bởi `image prune -a` không?
5. Vì sao `docker system prune --volumes` không tương đương `docker volume prune --all`?
6. Khi một project Compose dùng `external: true`, vì sao `network prune` hoặc `volume prune --all` vẫn cần được xem xét?
7. `docker system df -v` có phải dry-run chính xác của `docker system prune` không?
8. `--filter until=24h` có cùng ngữ nghĩa với mọi loại prune không?
9. Vì sao label `cleanup.approved=true` nên là positive allowlist và vì sao label vẫn chưa đủ để thay thế backup?
10. Buildx prune ảnh hưởng loại cache nào và vì sao nó có thể làm CI chậm hơn?
11. `docker buildx prune -a` có giống `docker image prune -a` không?
12. Tại sao một Docker daemon remote có thể bị prune dù người chạy lệnh đang ở thư mục local khác?
13. Làm sao ước lượng dung lượng sẽ thu hồi khi images có shared layers?
14. Nếu container logs cần cho điều tra sự cố, cleanup phải phối hợp logging backend/retention thế nào?
15. Nếu volume bị xóa mà không có backup, Docker có lệnh undo không?
16. Nếu artifact cache từng chứa token bí mật, xóa cache có thay thế revoke/rotate credential không?

## 20. Kết luận và tài liệu tham khảo

### 20.1. Tóm tắt theo mức độ rủi ro

| Nhóm tài nguyên | Mất mát tiềm tàng | Phòng vệ ưu tiên |
| --- | --- | --- |
| Containers đã dừng | Writable layer, log local, debug state, mất khả năng `start` | Incident retention, sao lưu dữ liệu quan trọng |
| Images unused/dangling | Artifact offline, rollback readiness, chi phí pull/build lại | Image digest, artifact registry, provenance |
| Networks unused | Hạ tầng mạng đã chuẩn bị, external network references | IaC, owner và network labels |
| **Volumes unused** | **Mất dữ liệu có thể không phục hồi** | **Backup/restore và duyệt riêng trước mọi xóa named volume** |
| BuildKit cache | CI chậm hơn, private dependency re-download, gián đoạn build | GC policy, trusted builder và cache scopes |
| System prune | Nhiều loại ảnh hưởng cùng lúc; references thay đổi | Ưu tiên lệnh hẹp, inventory và kiểm chứng |

**Thông điệp cuối:** *Docker có thể biết đối tượng nào không còn được tham chiếu, nhưng không thể biết đối tượng đó đã hết giá trị với tổ chức hay chưa.* Chọn đúng Docker context, phân biệt phạm vi từng lệnh, đánh giá chuỗi ảnh hưởng, bảo vệ dữ liệu/rollback và chỉ dọn những resources đã được owner xác nhận. Khi chưa chắc, **không chạy prune**.

### 20.2. Tài liệu Docker chính thức

- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): tổng quan images, containers, networks, volumes, build cache và system prune.
- [Docker CLI — docker system prune](https://docs.docker.com/reference/cli/docker/system/prune/): phạm vi `--all`, `--volumes`, filters và build cache.
- [Docker CLI — docker container prune](https://docs.docker.com/reference/cli/docker/container/prune/): stopped containers và điều kiện `until`.
- [Docker CLI — docker image prune](https://docs.docker.com/reference/cli/docker/image/prune/): dangling/unused image và `-a`.
- [Docker CLI — docker network prune](https://docs.docker.com/reference/cli/docker/network/prune/): networks unused và filters.
- [Docker CLI — docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/): anonymous mặc định, named với `--all`, label filters.
- [Docker CLI — docker system df](https://docs.docker.com/reference/cli/docker/system/df/): thống kê disk usage, shared/unique size, reclaimable và `-v`.
- [Docker CLI — docker builder prune](https://docs.docker.com/reference/cli/docker/builder/prune/): Build cache và `--keep-storage`.
- [Docker CLI — docker buildx prune](https://docs.docker.com/reference/cli/docker/buildx/prune/): cache của selected builder, `--all`, các loại filters và space limits.
- [Docker CLI — docker buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/): xem dung lượng cache theo builder.
- [Docker Docs — Build cache garbage collection](https://docs.docker.com/build/cache/garbage-collection/): GC policies cho BuildKit/docker driver và các builder khác.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): dỡ project và phạm vi volume/external resources.
