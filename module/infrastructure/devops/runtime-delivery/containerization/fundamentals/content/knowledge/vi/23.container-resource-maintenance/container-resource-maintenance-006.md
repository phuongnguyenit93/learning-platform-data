# Dọn network không còn sử dụng mà không làm gián đoạn stack khác

Docker host thường tích lũy nhiều network sau các lần chạy thử, deploy, đổi tên project hoặc xóa container. Network cũ có thể làm danh sách tài nguyên khó quản lý, nhưng xóa nhầm network dùng chung có thể khiến service của một stack khác mất kết nối. Việc dọn dẹp vì thế cần xác định đúng Docker daemon, chủ sở hữu network, endpoint đang gắn và ý định sử dụng trong tương lai.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu network namespace, Docker network driver, cách container giao tiếp và vòng đời triển khai. Bài học này hướng dẫn kiểm kê network, nhận diện network thật sự có thể thu hồi, phân biệt network riêng của Compose với network dùng chung hoặc external, và thực hiện cleanup có kiểm soát để bảo vệ các stack đang hoạt động.

## 1. Network Docker tồn tại độc lập với một lần chạy container

Docker network là tài nguyên do Docker Engine quản lý. Container kết nối vào network thông qua endpoint; network có thể tiếp tục tồn tại sau khi container bị xóa. Điều này hữu ích khi nhiều container cùng tham gia một mạng, nhưng cũng tạo ra network cũ sau các lần thử nghiệm.

Một network không có container endpoint tại thời điểm kiểm tra chưa chắc đã vô dụng. Ví dụ:

- Stack đang tạm dừng và sẽ được khởi động lại sau bảo trì.
- Network external được nhiều Compose project dùng chung nhưng hiện chưa có container nào kết nối.
- Swarm service đang scale về 0 hoặc đang trong giai đoạn rollout.
- Pipeline tạo network trước rồi mới triển khai workload.
- Network được giữ để rollback hoặc cho một đợt triển khai đã lên lịch.

Vì vậy, cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Không có endpoint | Hiện không có container endpoint gắn vào network |
| Không được container sử dụng | Docker xem network là unused theo trạng thái endpoint hiện tại |
| Không còn được stack quản lý | Project hoặc stack không còn sở hữu network theo cấu hình |
| Có thể thu hồi an toàn | Đã xác nhận không có workload, stack, automation hoặc kế hoạch nào cần network |

Docker có thể xác định trạng thái sử dụng hiện tại, nhưng không biết ý định vận hành trong tương lai của tổ chức.

## 2. Xác nhận đúng Docker daemon trước khi cleanup

Các lệnh Docker tác động lên daemon/context đang được chọn. Trên máy có nhiều context, Docker Desktop, remote Engine hoặc môi trường CI, một lệnh prune có thể tác động tới host khác với host người vận hành đang nghĩ tới.

Kiểm tra context:

~~~bash
docker context show
docker context ls
docker info --format '{{.Name}} {{.DockerRootDir}}'
~~~

Trước khi dọn, xác nhận:

- Context đang trỏ tới đúng host/environment.
- Daemon là development, staging hay production.
- Người thực hiện có quyền quản trị tài nguyên trên daemon đó.
- Không có phiên deploy hoặc bảo trì khác đang thay đổi network.

Nếu cần dùng context cụ thể, chỉ định rõ:

~~~bash
docker --context production-engine network ls
~~~

Tên context trong ví dụ chỉ minh họa. Không chuyển context hoặc chạy lệnh cleanup trước khi xác nhận endpoint của context.

## 3. Liệt kê network hiện có

Xem danh sách:

~~~bash
docker network ls
~~~

Xem các network được xem là dangling:

~~~bash
docker network ls --filter dangling=true
~~~

Network dangling thường là network không có container endpoint gắn vào. Đây là danh sách ứng viên để điều tra, chưa phải danh sách được phép xóa.

Có thể lọc theo driver hoặc scope:

~~~bash
docker network ls --filter driver=bridge
docker network ls --filter driver=overlay
docker network ls --filter scope=local
docker network ls --filter scope=swarm
~~~

Các network mặc định thường thấy:

| Network | Vai trò |
|---|---|
| bridge | Bridge mặc định của Docker Engine |
| host | Container dùng network namespace của host theo chế độ hỗ trợ |
| none | Container không được kết nối network mặc định |
| ingress | Network ingress do Swarm sử dụng khi có routing mesh |

Không xóa hoặc thay đổi network hệ thống như một phần của cleanup thông thường. Không dùng tùy chọn mở rộng phạm vi prune chỉ để làm danh sách network ngắn hơn.

## 4. Inspect network trước khi quyết định

Xem cấu hình chi tiết:

~~~bash
docker network inspect app-net
~~~

Các trường cần đọc:

- `Name`, `Id`: tên và định danh network.
- `Driver`: bridge, overlay, macvlan, ipvlan hoặc driver khác.
- `Scope`: local hay swarm.
- `Internal`: network có bị giới hạn kết nối bên ngoài theo cấu hình hay không.
- `Attachable`: khả năng cho container độc lập tham gia overlay network.
- `IPAM`: subnet, gateway và cấu hình cấp phát IP.
- `Labels`: metadata về project, owner và lifecycle.
- `Containers`: endpoint container hiện đang gắn.

Chỉ in phần endpoint:

~~~bash
docker network inspect \
  --format '{{range .Containers}}{{println .Name .IPv4Address .IPv6Address}}{{end}}' \
  app-net
~~~

Nếu không có endpoint, output có thể rỗng. Vẫn phải kiểm tra service/stack reference và cấu hình deployment trước khi xóa.

## 5. Kiểm tra container đang kết nối vào network

Liệt kê tất cả container có tham chiếu network:

~~~bash
docker ps -a --filter network=app-net
~~~

Dùng `-a` để bao gồm cả container đã dừng. Container stopped vẫn có thể giữ endpoint và khiến network chưa thể xóa.

Kiểm tra từng container:

~~~bash
docker inspect \
  --format '{{.Name}} {{json .NetworkSettings.Networks}}' \
  api
~~~

Không ngắt kết nối container đang phục vụ chỉ để làm network trở thành dangling. Nếu endpoint còn tồn tại, trước tiên xác định container thuộc service/project nào và vì sao nó cần network.

Lệnh xóa network đang được sử dụng thường bị Docker từ chối. Đây là lớp bảo vệ hữu ích, nhưng không bảo vệ network đang tạm thời không có endpoint mà một stack dự kiến sẽ dùng lại.

## 6. Nhận diện network do Docker Compose tạo

Compose thường tạo network mặc định cho mỗi project. Ví dụ project tên `payments` có thể tạo network:

~~~text
payments_default
~~~

Compose gắn metadata để nhận diện project và network logic. Xem labels:

~~~bash
docker network inspect \
  --format '{{json .Labels}}' \
  payments_default
~~~

Các label thường gặp:

- `com.docker.compose.project`: tên project Compose.
- `com.docker.compose.network`: tên network logic trong file Compose.
- `com.docker.compose.version`: phiên bản Compose tạo tài nguyên, nếu được ghi.

Label cụ thể có thể thay đổi theo phiên bản. Hãy inspect network thực tế thay vì chỉ dựa vào cách suy ra tên từ folder.

Liệt kê project Compose:

~~~bash
docker compose ls --all
~~~

Lệnh này hỗ trợ nhận diện project đang được Compose quản lý. Một project có thể đang dừng hoặc không còn container; kiểm tra danh sách project và hồ sơ vận hành trước khi coi network của nó là rác.

## 7. Kiểm tra network thuộc một Compose project

Nếu biết project name, truy vấn network theo label:

~~~bash
docker network ls \
  --filter label=com.docker.compose.project=payments
~~~

Kiểm tra service/container của đúng project:

~~~bash
docker compose -p payments ps -a
~~~

Nếu file Compose không nằm trong thư mục hiện tại, chỉ định file cấu hình đã biết bằng `-f`. Không đoán project name từ tên thư mục; project có thể được đặt tên qua `-p`, `COMPOSE_PROJECT_NAME` hoặc cấu hình Compose.

Trước khi xóa network:

1. Xác nhận project name và đúng daemon.
2. Xác định project còn được sử dụng hoặc có kế hoạch chạy lại không.
3. Kiểm tra container endpoints.
4. Kiểm tra network có được khai báo là external hay không.
5. Xác nhận network không được stack/project khác dùng chung.

## 8. Phân biệt network riêng và external network của Compose

Network riêng do Compose tạo thường có vòng đời gắn với project. Khi chạy `docker compose down` đúng project, Compose có thể xóa container và network do project quản lý.

Ví dụ network riêng:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - backend

  db:
    image: postgres:16
    networks:
      - backend

networks:
  backend:
~~~

External network được tạo và quản lý bên ngoài project:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - shared-backend

networks:
  shared-backend:
    external: true
    name: platform-backend
~~~

Với `external: true`, Compose sử dụng network đã tồn tại và không chịu trách nhiệm tạo/xóa network đó trong vòng đời project.

Điều này không có nghĩa Docker Engine sẽ bảo vệ external network khỏi `docker network prune`. Prune là thao tác ở cấp daemon; nếu external network hiện không có endpoint và khớp điều kiện prune, nó vẫn có thể bị xóa. Các stack khác sẽ lỗi khi khởi động lại nếu network dùng chung đã biến mất.

Vì vậy, network external cần owner rõ ràng, label lifecycle và quy trình quản trị tập trung.

## 9. Đặt label để phân biệt network dùng tạm và network dùng chung

Khi tạo network thủ công, gắn label về owner và lifecycle:

~~~bash
docker network create \
  --driver bridge \
  --label org.example.owner=payments-team \
  --label org.example.lifecycle=ephemeral \
  --label org.example.environment=development \
  payments-test-net
~~~

Với network cần giữ:

~~~bash
docker network create \
  --driver bridge \
  --label org.example.owner=platform-team \
  --label org.example.lifecycle=persistent \
  --label org.example.environment=shared \
  platform-backend
~~~

Các giá trị label là convention do tổ chức định nghĩa. Nên thống nhất:

| Label | Mục đích |
|---|---|
| `org.example.owner` | Nhóm chịu trách nhiệm |
| `org.example.lifecycle` | ephemeral, persistent hoặc managed |
| `org.example.environment` | development, staging, production hoặc shared |
| `org.example.expiry` | Ngày dự kiến hết hạn theo định dạng thống nhất |
| `org.example.stack` | Stack hoặc sản phẩm sở hữu |

Label chỉ là metadata, không tự ngăn xóa. Muốn bảo vệ network dùng chung, quy trình cleanup cần chỉ chọn network có nhãn cho phép thu hồi, ví dụ `lifecycle=ephemeral`.

Với network do Compose tự tạo, có thể khai báo label trong phần network không external:

~~~yaml
networks:
  backend:
    labels:
      org.example.owner: payments-team
      org.example.lifecycle: ephemeral
      org.example.environment: development
~~~

Với external network, tạo và gắn label trước bằng công cụ quản trị network; Compose chỉ tham chiếu network đó.

## 10. Preview ứng viên trước khi xóa

Docker network prune không có chế độ dry-run đảm bảo liệt kê chính xác toàn bộ tác động mà không xóa. Hãy tạo bước preview bằng các lệnh read-only:

~~~bash
docker network ls --filter dangling=true
~~~

Nếu chỉ quản lý network ephemeral bằng label:

~~~bash
docker network ls \
  --filter dangling=true \
  --filter label=org.example.lifecycle=ephemeral
~~~

Inspect từng ứng viên:

~~~bash
docker network inspect payments-test-net
docker ps -a --filter network=payments-test-net
~~~

Ghi lại tên, ID, driver, scope, labels, project owner và lý do thu hồi. Với môi trường quan trọng, yêu cầu owner xác nhận network không nằm trong kế hoạch rollback hoặc triển khai sắp tới.

Không coi `dangling=true` là một phê duyệt tự động. Nó chỉ mô tả tình trạng endpoint tại thời điểm truy vấn.

## 11. Xóa một network cụ thể

Khi đã xác nhận network không còn được dùng và có thể thu hồi, xóa theo tên hoặc ID:

~~~bash
docker network rm payments-test-net
~~~

Xóa nhiều network đã được duyệt:

~~~bash
docker network rm payments-test-net old-demo-net
~~~

Sau đó xác minh:

~~~bash
docker network inspect payments-test-net
~~~

Lệnh inspect phải báo network không tồn tại. Đồng thời kiểm tra các stack liên quan vẫn hoạt động.

Xóa từng network cụ thể giúp phạm vi thay đổi rõ ràng hơn prune toàn daemon. Tuy nhiên, phải dùng đúng ID/tên đã review; không lấy danh sách rồi truyền tự động vào lệnh xóa mà bỏ qua bước xác nhận owner.

## 12. Khi nào dùng docker network prune?

`docker network prune` xóa các network được Docker xem là không sử dụng theo điều kiện hiện tại. Mặc định lệnh tập trung vào network custom không được container sử dụng; tùy chọn mở rộng như `-a` làm phạm vi rộng hơn.

Lệnh cơ bản:

~~~bash
docker network prune
~~~

Không chạy lệnh này trên daemon dùng chung nếu chưa kiểm kê. Network của một stack đang tạm dừng có thể bị xóa dù stack dự kiến chạy lại.

Nếu tổ chức đã gắn label cho network chỉ được phép thu hồi:

~~~bash
docker network prune \
  --filter label=org.example.lifecycle=ephemeral
~~~

Có thể kết hợp bộ lọc tuổi:

~~~bash
docker network prune \
  --filter label=org.example.lifecycle=ephemeral \
  --filter until=168h
~~~

Filter `until` dựa trên thời điểm tạo network theo semantics của Docker CLI, không chứng minh network đã không được sử dụng trong toàn bộ khoảng thời gian đó. Kết hợp filter vẫn không thay thế bước preview và xác nhận owner.

Kiểm tra `docker network prune --help` trên phiên bản Engine đang vận hành để xác nhận filter được hỗ trợ. Không dùng `-a` như cách cleanup định kỳ trên host chia sẻ vì nó mở rộng phạm vi network có thể bị thu hồi.

## 13. Vì sao prune có thể làm gián đoạn stack khác?

Một tình huống điển hình:

1. Project A và project B cùng tham chiếu external network `platform-backend`.
2. Cả hai project đang dừng để bảo trì nên network không có endpoint.
3. Người vận hành chạy `docker network prune` trên daemon.
4. Network dùng chung bị xóa vì hiện không có container gắn vào.
5. Project A hoặc B khởi động lại và không tìm thấy external network.

Compose external network phải được tạo trước khi project dùng nó. Vì thế stack không thể khởi động nếu network đã bị prune.

Một network cũng có thể được dùng bởi service ở môi trường khác hoặc một job chạy theo lịch. Dữ liệu endpoint tại thời điểm cleanup không phản ánh mọi kế hoạch sử dụng trong tương lai.

## 14. Kiểm tra network trong Docker Swarm

Swarm có network scope `swarm`, thường dùng overlay driver để kết nối service giữa các node. Không áp dụng quy trình chỉ dựa vào container local của một node.

Liệt kê overlay network:

~~~bash
docker network ls --filter driver=overlay
docker network ls --filter scope=swarm
~~~

Xem stack và service:

~~~bash
docker stack ls
docker service ls
docker stack services payments
~~~

Kiểm tra network trong service spec:

~~~bash
docker service inspect \
  --format '{{json .Spec.TaskTemplate.Networks}}' \
  payments_api
~~~

Tên service trong ví dụ phải thay bằng tên thực tế. Kiểm tra task/container trên các node và network endpoint trước khi dọn. Một service có thể tham chiếu network ngay cả khi số task đang bằng 0.

Không xóa các network hệ thống như ingress hoặc network đang được stack/service tham chiếu. Việc cleanup overlay network nên được thực hiện trên manager theo quy trình Swarm, có xác nhận từ owner của stack.

## 15. Network driver và tác động khi xóa

| Driver | Mục đích thường gặp | Điều cần xác nhận |
|---|---|---|
| bridge | Container giao tiếp trên một Docker host | Container endpoint, port publishing và project |
| overlay | Kết nối container/service qua nhiều Swarm node | Service spec, stack, task trên các node |
| macvlan | Container xuất hiện như thiết bị trên mạng vật lý | IP/MAC được cấp và thiết bị mạng phụ thuộc |
| ipvlan | Kết nối container qua interface cha theo chế độ IPvlan | Network policy và IPAM của hạ tầng |
| host | Dùng network namespace của host | Network hệ thống, không phải network custom để prune thông thường |
| none | Không kết nối network mặc định | Network hệ thống, giữ nguyên trong cleanup thường lệ |

Xóa network macvlan/ipvlan có thể ảnh hưởng tới thiết kế IP bên ngoài Docker. Xác nhận với nhóm quản trị mạng trước khi thu hồi tài nguyên gắn với hạ tầng vật lý.

## 16. Thứ tự dọn dẹp một Compose project đã ngừng

Nếu mục tiêu là gỡ một project cụ thể, dùng Compose với project name chính xác:

~~~bash
docker compose -p demo-stack ps -a
docker compose -p demo-stack down
~~~

`down` dừng và xóa container cùng network do project quản lý theo hành vi Compose. Nó không xóa external network. Không thêm tùy chọn xóa volume nếu chưa có quyết định riêng về dữ liệu.

Sau khi down:

~~~bash
docker network ls --filter label=com.docker.compose.project=demo-stack
~~~

Network riêng của project thường đã được Compose xóa nếu không còn được sử dụng và thuộc quyền quản lý của project. Nếu còn network, inspect để biết endpoint hoặc resource nào đang giữ.

Không chạy `docker compose down` trong một thư mục ngẫu nhiên với project name mặc định khi mục tiêu là một stack cụ thể. Luôn chỉ rõ project/file phù hợp để tránh dừng nhầm workload.

## 17. Không ngắt kết nối container đang chạy để ép network thành unused

Docker có lệnh:

~~~bash
docker network disconnect app-net api
~~~

Lệnh này tháo endpoint của container khỏi network. Nếu `api` đang phục vụ traffic qua network đó, kết nối sẽ bị gián đoạn ngay cả khi process vẫn chạy.

Chỉ disconnect khi:

- Container thuộc workload đã được decommission hoặc đang trong cửa sổ bảo trì.
- Owner xác nhận endpoint không còn cần.
- Có phương án kết nối thay thế và rollback.
- Đã kiểm tra service discovery, IP và route phụ thuộc.

Không disconnect container đang hoạt động chỉ để `docker network prune` có thể xóa network. Xóa network không phải mục tiêu ưu tiên hơn tính liên tục của stack.

## 18. Bảo vệ network dùng chung bằng ownership

Một host nhiều project nên có inventory network với tối thiểu:

| Trường | Ví dụ |
|---|---|
| Network name | platform-backend |
| Owner | platform-team |
| Stack/project | payments, billing |
| Environment | staging |
| Driver/scope | bridge/local |
| Lifecycle | persistent |
| External/shared | yes |
| Expiry/review date | 2026-12-31 |
| Cleanup approval | ticket/change reference |

Quy ước đề xuất:

- Network shared/persistent phải có owner và không nằm trong nhóm prune tự động.
- Network ephemeral phải có owner, môi trường và thời điểm hết hạn.
- Network do Compose quản lý cần giữ label project.
- Network external cần được quản lý tập trung ngoài lifecycle của một project.
- Network không rõ owner phải được điều tra trước khi xóa.

Label giúp lọc và tự động hóa, nhưng inventory hoặc change record mới thể hiện ý định quản trị và xác nhận của owner.

## 19. Tạo quy trình cleanup có kiểm soát

Một quy trình định kỳ an toàn có thể gồm:

1. Chọn Docker context/daemon cần kiểm tra.
2. Liệt kê network và lọc dangling.
3. Thu thập driver, scope, labels và endpoint.
4. Đối chiếu Compose project, Swarm stack/service và inventory.
5. Loại trừ network hệ thống, external/shared, persistent và network không rõ owner.
6. Gửi danh sách ứng viên cho owner xác nhận nếu môi trường yêu cầu.
7. Xóa network cụ thể hoặc prune theo label ephemeral đã được phê duyệt.
8. Xác minh network mục tiêu đã biến mất.
9. Kiểm tra trạng thái các stack liên quan và smoke test kết nối.
10. Ghi lại danh sách đã xóa, thời điểm, context và người thực hiện.

Không chạy prune toàn daemon như một bước mặc định trong mọi pipeline build. CI job có thể chia sẻ Docker host với workload khác; cleanup cần giới hạn theo builder/project hoặc runner riêng.

## 20. Ví dụ: preview rồi xóa network ephemeral

Tạo network lab có label:

~~~bash
docker network create \
  --driver bridge \
  --label org.example.owner=training-team \
  --label org.example.lifecycle=ephemeral \
  --label org.example.environment=development \
  lab-old-net
~~~

Liệt kê ứng viên:

~~~bash
docker network ls \
  --filter dangling=true \
  --filter label=org.example.lifecycle=ephemeral
~~~

Inspect network:

~~~bash
docker network inspect lab-old-net
docker ps -a --filter network=lab-old-net
~~~

Nếu xác nhận không có endpoint và network chỉ thuộc lab:

~~~bash
docker network rm lab-old-net
~~~

Xác minh:

~~~bash
docker network ls --filter name=lab-old-net
~~~

Nếu network không xuất hiện, cleanup đã hoàn tất. Nếu Docker báo network đang được sử dụng, dừng lại và kiểm tra endpoint thay vì cố xóa cưỡng bức.

## 21. Ví dụ: giữ network shared khi dọn project

Giả sử project `payments` và `billing` cùng dùng external network `platform-backend`. Compose file của mỗi project khai báo:

~~~yaml
networks:
  backend:
    external: true
    name: platform-backend
~~~

Kiểm tra owner và endpoint:

~~~bash
docker network inspect platform-backend
docker ps -a --filter network=platform-backend
docker network inspect \
  --format '{{json .Labels}}' \
  platform-backend
~~~

Khi decommission riêng project payments:

~~~bash
docker compose -p payments down
~~~

Sau đó kiểm tra:

~~~bash
docker network inspect platform-backend
docker ps -a --filter network=platform-backend
~~~

Network external vẫn phải được giữ cho project billing. Không chạy prune không lọc trên daemon trong khi network shared đang tạm thời không có endpoint; Compose không quản lý việc xóa external network đó.

## 22. Xác minh stack sau khi cleanup

Sau khi xóa network, kiểm tra project liên quan:

~~~bash
docker compose -p payments ps
docker compose -p billing ps
docker network ls
~~~

Với service có healthcheck, xem trạng thái:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Networks}}'
~~~

Thực hiện smoke test:

- API có phân giải service name và kết nối database không?
- Worker có kết nối broker không?
- Reverse proxy có truy cập được upstream không?
- Service discovery có trả về endpoint mong đợi không?
- Container mới có thể tham gia network sau deploy không?

Nếu phát hiện lỗi, đối chiếu change record và network ID đã xóa. Tạo lại network từ cấu hình/inventory đã lưu nếu cần; lưu ý network mới có thể có ID, subnet hoặc IP khác. Không giả định việc tạo lại cùng tên sẽ khôi phục mọi endpoint và địa chỉ cũ.

## 23. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `docker network rm` báo network đang được sử dụng | Còn container endpoint gắn vào | Inspect network và container, xác định owner trước |
| Network xuất hiện trong dangling list | Không có endpoint tại thời điểm truy vấn | Kiểm tra stack, external reference và kế hoạch sử dụng |
| Compose không khởi động sau cleanup | External network đã bị prune | Tạo lại network theo cấu hình/IPAM và kiểm tra các project dùng chung |
| Prune xóa network của project khác | Cleanup chạy ở cấp daemon, network tạm không có endpoint | Dùng label ephemeral và quy trình owner approval |
| Network overlay vẫn được service tham chiếu | Service spec/task còn phụ thuộc | Kiểm tra Swarm stack/service trước khi xóa |
| Container stopped giữ network endpoint | Container cũ chưa được xóa hoặc disconnect | Xác định dữ liệu/lifecycle container; không xóa tùy tiện |
| Network name không như dự đoán | Compose project name hoặc network name tùy chỉnh | Inspect labels và Compose project metadata |
| Không tìm thấy network sau khi chuyển host | Docker context khác | Xác nhận `docker context show` |
| Stack lỗi DNS sau cleanup | Network/service discovery đã thay đổi | Kiểm tra network chung, alias và DNS resolution |
| Network macvlan/ipvlan gây ảnh hưởng ngoài host | Có dependency ở hạ tầng vật lý | Phối hợp network owner và kiểm tra IP/MAC mapping |

## 24. Checklist trước khi xóa network

- [ ] Đã xác nhận đúng Docker context và daemon.
- [ ] Đã liệt kê network và inspect driver, scope, IPAM, labels.
- [ ] Đã kiểm tra endpoint bằng network inspect và `docker ps -a --filter network`.
- [ ] Đã nhận diện Compose project hoặc Swarm service sở hữu.
- [ ] Đã xác định network là private, external hay shared.
- [ ] Đã loại trừ bridge/host/none/ingress và network hệ thống.
- [ ] Đã xác nhận network không được dùng cho rollback hoặc lịch deploy sắp tới.
- [ ] Đã có owner và approval phù hợp với môi trường.
- [ ] Đã preview ứng viên; không xem dangling là phê duyệt xóa.
- [ ] Đã chọn xóa network cụ thể hoặc prune theo label ephemeral.
- [ ] Không disconnect workload đang chạy chỉ để làm network unused.
- [ ] Đã xác minh stack khác và smoke test sau cleanup.
- [ ] Đã ghi lại network ID, context, thời điểm và kết quả.

## 25. Ghi nhớ

- Network không có endpoint hiện tại chưa chắc không còn cần trong tương lai.
- Docker context quyết định daemon mà lệnh cleanup tác động tới.
- `docker network ls --filter dangling=true` chỉ tạo danh sách ứng viên.
- `docker network inspect` và `docker ps -a --filter network=...` giúp xác định endpoint.
- Compose network riêng và external network có lifecycle khác nhau.
- External network không được Compose down xóa, nhưng vẫn có thể bị daemon-wide prune.
- Swarm overlay network phải được kiểm tra qua stack, service và task.
- `docker network rm` theo tên/ID cụ thể giúp giới hạn phạm vi.
- `docker network prune` tác động ở cấp daemon; label ephemeral giúp giới hạn ứng viên.
- Filter `until` phản ánh tuổi network theo thời điểm tạo, không phải thời gian không hoạt động.
- Không dùng prune rộng trên host chia sẻ hoặc xóa network hệ thống.
- Xác minh stack và kết nối sau cleanup để phát hiện tác động ngoài dự kiến.

Cleanup network an toàn bắt đầu từ ownership và dependency. Khi xác định đúng daemon, kiểm tra endpoint cùng stack reference, chỉ chọn network ephemeral đã được xác nhận và kiểm tra lại các service sau thao tác, người vận hành có thể giảm tài nguyên thừa mà vẫn giữ nguyên kết nối của những stack khác.
