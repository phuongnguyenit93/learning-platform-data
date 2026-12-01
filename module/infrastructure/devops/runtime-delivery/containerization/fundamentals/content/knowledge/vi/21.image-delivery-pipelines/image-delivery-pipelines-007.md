# Chạy smoke test trên image vừa build trước khi phát hành

Trong chương **Đưa image vào quy trình tích hợp và phân phối liên tục**, bài học này trình bày cách chạy smoke test trên image vừa được build để xác nhận artifact có thể khởi động và thực hiện được luồng cơ bản trước khi phát hành. Smoke test giúp phát hiện sớm lỗi đóng gói, sai entrypoint, thiếu file, cấu hình runtime không phù hợp, cổng không hoạt động hoặc ứng dụng không phản hồi. Bài kiểm tra cần chạy trên chính image candidate sẽ được phát hành để kết quả phản ánh đúng artifact, thay vì chỉ phản ánh source code hoặc môi trường build.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Smoke test nối bước build image với phát hành: nó kiểm tra image trong điều kiện chạy gần thực tế, tạo một cổng chất lượng nhanh trước khi image được gắn nhãn release, ký, đẩy lên registry hoặc triển khai rộng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và giới hạn của smoke test đối với container image.
- Phân biệt smoke test với unit test, integration test, end-to-end test và vulnerability scan.
- Xác định đúng image candidate và bảo đảm test chạy trên artifact sẽ phát hành.
- Khởi chạy container tạm thời từ image vừa build.
- Kiểm tra process, exit code, startup, health endpoint, port và hành vi cơ bản.
- Chuẩn bị dependency tối thiểu bằng network hoặc Compose test environment.
- Kiểm tra cấu hình runtime như user, filesystem, environment và entrypoint.
- Thu thập log, trạng thái và thông tin chẩn đoán khi test thất bại.
- Dọn dẹp container, network và dữ liệu thử nghiệm an toàn.
- Đưa smoke test thành quality gate trong CI/CD.
- Ghi nhận image ID/digest và kết quả test để truy xuất artifact đã được kiểm tra.

## 1. Smoke test kiểm tra điều gì?

Smoke test là nhóm kiểm tra ngắn, tập trung vào những điều kiện tối thiểu để xác nhận một build có thể chạy và thực hiện một vài thao tác thiết yếu. Tên gọi xuất phát từ cách kiểm tra nhanh xem hệ thống có khởi động mà không xuất hiện lỗi nghiêm trọng ngay lập tức hay không.

Với container image, smoke test thường trả lời các câu hỏi:

- Image có được runtime nhận diện và tạo container không?
- Entrypoint và command có chạy được không?
- Process chính có khởi động và tiếp tục chạy đúng dự kiến không?
- Ứng dụng có mở cổng hoặc endpoint cần thiết không?
- Một request đơn giản có nhận được phản hồi mong đợi không?
- File cấu hình, thư viện và tài nguyên thiết yếu có nằm trong image không?
- Ứng dụng có chạy với user và quyền đã định nghĩa không?
- Container có thoát ngay vì lỗi runtime, thiếu biến môi trường hoặc sai đường dẫn không?

Smoke test nên nhanh, ổn định và dễ diễn giải. Nó không chứng minh mọi chức năng của ứng dụng đúng, không thay thế test nghiệp vụ sâu và cũng không chứng minh image không có lỗ hổng bảo mật.

## 2. Vị trí smoke test trong pipeline

Một pipeline image điển hình có thể gồm:

~~~mermaid
flowchart TD
    A["Checkout source"] --> B["Build image candidate"]
    B --> C["Ghi nhận image ID"]
    C --> D["Smoke test trên image candidate"]
    D --> E{"Smoke test pass?"}
    E -->|Không| F["Thu thập log và đánh dấu build failed"]
    E -->|Có| G["Unit / integration / security gates"]
    G --> H{"Các gate đạt?"}
    H -->|Không| F
    H -->|Có| I["Gắn release tag / ký image"]
    I --> J["Push registry"]
    J --> K["Triển khai theo digest"]
~~~

Thứ tự chính xác phụ thuộc quy trình của tổ chức. Một số pipeline chạy unit test trước khi build image; một số chạy scan trước hoặc sau smoke test. Điều quan trọng là smoke test phải kiểm tra đúng image candidate và kết quả phải trở thành điều kiện cho bước phát hành.

Một quy trình phổ biến:

1. Build image với tag candidate duy nhất cho pipeline.
2. Ghi lại image ID và metadata build.
3. Khởi chạy container từ image đó trong môi trường thử nghiệm.
4. Chờ ứng dụng hoàn tất startup trong một khoảng thời gian có giới hạn.
5. Gửi request hoặc thực hiện thao tác tối thiểu.
6. Kiểm tra status code, response và trạng thái process.
7. Thu thập log nếu thất bại.
8. Dừng và xóa tài nguyên thử nghiệm.
9. Chỉ cho phép bước phát hành chạy khi smoke test thành công.

Không gắn tag release hoặc cập nhật tag production trước khi gate hoàn tất. Nếu quy trình phải push image candidate trước để test trên registry, hãy dùng repository/tag riêng và chỉ promote digest đã kiểm tra.

## 3. Phân biệt smoke test với các loại kiểm thử khác

| Loại kiểm thử | Phạm vi | Ví dụ | Câu hỏi chính |
|---|---|---|---|
| Unit test | Hàm hoặc thành phần nhỏ | Kiểm tra parser, service method | Logic đơn vị có đúng không? |
| Integration test | Tương tác giữa thành phần | API kết nối database hoặc broker | Các thành phần có phối hợp đúng không? |
| Smoke test | Luồng tối thiểu trên artifact | Chạy image, gọi endpoint health | Image có khởi động và hoạt động cơ bản không? |
| End-to-end test | Luồng người dùng hoặc nghiệp vụ đầy đủ | Tạo đơn hàng qua nhiều service | Hệ thống hoàn thành nghiệp vụ không? |
| Security scan | Thành phần và cấu hình có rủi ro đã biết | Quét CVE, secret, misconfiguration | Có finding cần xử lý không? |
| Performance test | Tải và hiệu năng | Load test, stress test | Hệ thống đáp ứng mục tiêu tải không? |

Smoke test thường không cần dữ liệu phức tạp hoặc nhiều service. Nó có thể phát hiện lỗi mà unit test không nhìn thấy, chẳng hạn image thiếu file cấu hình, runtime binary không có quyền execute hoặc container listen sai port.

Ngược lại, smoke test có thể pass trong khi một chức năng nghiệp vụ quan trọng vẫn lỗi. Vì vậy, nó là một gate nhanh trong tập hợp kiểm thử, không phải bằng chứng duy nhất để phát hành.

## 4. Kiểm tra đúng image candidate

Điểm quan trọng nhất là test đúng artifact. Nếu pipeline build image A, test image A, rồi build lại image B để push, kết quả smoke test không còn chứng minh image B đã được kiểm tra.

Một cách thực hiện là dùng tag candidate duy nhất:

~~~bash
IMAGE_REPO=registry.example.com/team/orders-api
IMAGE_TAG=ci-4821
IMAGE_REF="$IMAGE_REPO:$IMAGE_TAG"

docker build --pull -t "$IMAGE_REF" .
docker image inspect "$IMAGE_REF"
~~~

Sau build, ghi lại image ID:

~~~bash
IMAGE_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
printf 'IMAGE_REF=%s\nIMAGE_ID=%s\n' "$IMAGE_REF" "$IMAGE_ID"
~~~

Image ID nhận diện image config/content trong local engine. Tag có thể được di chuyển sang image khác, vì vậy không chỉ dựa vào tên tag để chứng minh artifact không thay đổi.

Sau khi test, kiểm tra tag vẫn trỏ tới image ID đã ghi:

~~~bash
CURRENT_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
test "$CURRENT_ID" = "$IMAGE_ID"
~~~

Nếu kết quả khác, pipeline đã kiểm tra một image nhưng chuẩn bị phát hành image khác. Cần dừng promotion và điều tra bước build/tag.

### Tag candidate cần tránh xung đột

Không dùng một tag dùng chung như test cho nhiều pipeline chạy song song. Hai job có thể ghi đè tag của nhau. Dùng tag duy nhất theo build number, commit SHA hoặc run ID; sau đó ghi lại digest của artifact đã phát hành.

Tag duy nhất giúp định vị dễ hơn, nhưng digest mới là tham chiếu nội dung phù hợp cho việc triển khai bất biến.

## 5. Khởi chạy container tạm thời

Ví dụ image là một HTTP API lắng nghe cổng 8080. Chạy container ở chế độ detached để pipeline có thể đợi ứng dụng sẵn sàng rồi gửi request:

~~~bash
docker run -d \
  --name smoke-orders-api \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE_REF"
~~~

Ý nghĩa:

- -d chạy container ở chế độ nền.
- --name đặt tên dễ dùng trong log và lệnh cleanup.
- -p publish cổng container ra loopback host.
- IMAGE_REF là image candidate vừa build.

Bind vào 127.0.0.1 giới hạn truy cập qua loopback của host trong cấu hình Docker phù hợp. Không publish lên mọi interface nếu test chỉ cần chạy cục bộ.

Kiểm tra trạng thái:

~~~bash
docker ps --filter name=smoke-orders-api
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' smoke-orders-api
~~~

Nếu container thoát ngay, xem log:

~~~bash
docker logs smoke-orders-api
~~~

Có thể kiểm tra exit code sau khi container dừng:

~~~bash
docker inspect --format '{{.State.ExitCode}}' smoke-orders-api
~~~

Với image chạy batch job, process có thể kết thúc thành công theo thiết kế. Trong trường hợp đó, smoke test cần kiểm tra exit code và output thay vì chờ HTTP listener.

## 6. Chờ startup có giới hạn

Không nên gửi request ngay sau docker run rồi kết luận image lỗi nếu ứng dụng cần thời gian khởi động. Ngược lại, không nên đợi vô hạn khi ứng dụng bị treo.

Một vòng chờ đơn giản trong shell:

~~~bash
ATTEMPTS=30
READY=0

for attempt in $(seq 1 "$ATTEMPTS"); do
  if curl --fail --silent --show-error \
      --connect-timeout 2 --max-time 5 \
      http://127.0.0.1:18080/health/ready; then
    READY=1
    break
  fi

  if [ "$(docker inspect --format '{{.State.Running}}' smoke-orders-api)" != "true" ]; then
    echo "Container đã dừng trước khi ready"
    docker logs smoke-orders-api
    exit 1
  fi

  sleep 2
done

if [ "$READY" -ne 1 ]; then
  echo "Ứng dụng không ready trong thời gian cho phép"
  docker logs smoke-orders-api
  exit 1
fi
~~~

Ví dụ trên chờ tối đa khoảng một phút, chưa tính thời gian mỗi request. Cần điều chỉnh số lần thử và timeout theo startup duration đo được.

Một số lưu ý:

- Dùng timeout cho mỗi request để một lần curl không treo vô hạn.
- Kiểm tra process vẫn còn chạy trong lúc chờ.
- Ghi log cuối cùng nếu hết thời gian.
- Phân biệt startup timeout với lỗi endpoint trả status không thành công.
- Không tăng thời gian chờ quá dài chỉ để che lỗi khởi động.

## 7. Kiểm tra endpoint và response

Một smoke test HTTP nên xác minh ít nhất:

- Kết nối tới đúng host và port.
- Endpoint trả status code được mong đợi.
- Response có cấu trúc tối thiểu hợp lệ.
- Nội dung quan trọng phản ánh đúng phiên bản hoặc trạng thái.
- Request không cần quyền truy cập ngoài dự kiến.

Ví dụ:

~~~bash
HTTP_CODE=$(curl --silent --output response.json \
  --write-out '%{http_code}' \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:18080/health/ready)

test "$HTTP_CODE" = "200"
~~~

Nếu API trả JSON, có thể kiểm tra một field quan trọng bằng công cụ có sẵn trong runner:

~~~bash
jq -e '.status == "UP"' response.json
~~~

Không chỉ kiểm tra rằng curl kết thúc với exit code 0. Nếu ứng dụng trả HTTP 500 nhưng kết nối thành công, test cần thất bại.

### Health endpoint và endpoint nghiệp vụ tối thiểu

Health endpoint hữu ích để kiểm tra ứng dụng đã sẵn sàng. Một smoke test có thể thêm một thao tác nghiệp vụ an toàn, chẳng hạn:

- Đọc phiên bản hoặc metadata của service.
- Gửi request tính toán thuần không thay đổi dữ liệu.
- Tạo và xóa một record thử nghiệm trong database dùng riêng cho CI.
- Kiểm tra một route quan trọng trả response schema tối thiểu.

Không dùng endpoint có side effect lên dữ liệu production. Nếu cần tạo dữ liệu, hãy dùng database hoặc namespace thử nghiệm được tạo riêng cho job.

## 8. Kiểm tra entrypoint, command và process

Image có thể build thành công nhưng không chạy do entrypoint sai, file không tồn tại hoặc quyền execute không đúng.

Kiểm tra cấu hình image:

~~~bash
docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{.Config.User}} Workdir={{.Config.WorkingDir}}' \
  "$IMAGE_REF"
~~~

Smoke test cần xác minh:

- Entrypoint có tồn tại trong filesystem không?
- Binary/script có quyền execute không?
- Working directory có đúng không?
- Command mặc định có khởi chạy service không?
- Process chính có ở foreground không?
- Signal dừng có được chuyển tới ứng dụng không?
- Container có thoát ngay do shell/script kết thúc không?

Một image chạy shell wrapper cần xử lý signal đúng. Dùng exec trong shell script để thay shell bằng process chính khi thích hợp:

~~~sh
#!/bin/sh
set -eu
exec java -jar /app/app.jar
~~~

Nếu script khởi chạy ứng dụng ở background rồi kết thúc, PID 1 có thể thoát và container dừng dù process con vẫn còn. Smoke test phát hiện được loại lỗi này khi container không duy trì trạng thái như mong đợi.

## 9. Kiểm tra port và network

Một container có thể chạy nhưng ứng dụng bind vào 127.0.0.1 bên trong container thay vì 0.0.0.0, khiến port publishing từ host không truy cập được.

Với service cần nhận kết nối từ network namespace bên ngoài, ứng dụng thường phải bind vào địa chỉ phù hợp như 0.0.0.0 hoặc interface cụ thể đã thiết kế.

Kiểm tra mapping:

~~~bash
docker port smoke-orders-api
~~~

Kiểm tra socket trong container nếu image có công cụ:

~~~bash
docker exec smoke-orders-api sh -c 'ss -lnt'
~~~

Image tối giản có thể không có shell hoặc ss. Không nên cài thêm package chỉ để smoke test nếu việc đó làm thay đổi image candidate. Có thể kiểm tra từ host qua port đã publish.

Khi test service-to-service, tạo network riêng:

~~~bash
docker network create smoke-net
docker run -d --name smoke-api --network smoke-net "$IMAGE_REF"
~~~

Container test client có thể được kết nối vào network đó để gọi service qua tên container hoặc alias. Dùng network riêng giúp tránh phụ thuộc network của developer hoặc service khác đang chạy trên host.

## 10. Dependency và môi trường test

Một API thực tế có thể phụ thuộc database, cache hoặc message broker. Smoke test nên chỉ khởi tạo những dependency cần thiết cho luồng tối thiểu đang kiểm tra.

Có thể dùng Docker Compose với project name riêng:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: smoke
      POSTGRES_PASSWORD: smoke-only
      POSTGRES_DB: smoke
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U smoke -d smoke"]
      interval: 3s
      timeout: 2s
      retries: 20

  api:
    image: example/orders-api:smoke
    environment:
      DATABASE_URL: jdbc:postgresql://db:5432/smoke
      DATABASE_USER: smoke
      DATABASE_PASSWORD: smoke-only
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:8080"
~~~

Ví dụ minh họa môi trường thử nghiệm; cần điều chỉnh tên biến theo ứng dụng. Không dùng mật khẩu mẫu này ngoài network/job thử nghiệm. Với dữ liệu nhạy cảm, dùng secret injection thay vì ghi credential vào file được commit.

Chạy Compose:

~~~bash
docker compose -p smoke-4821 up -d
docker compose -p smoke-4821 ps
docker compose -p smoke-4821 logs --no-color
~~~

Sau khi test, dọn project riêng:

~~~bash
docker compose -p smoke-4821 down --volumes --remove-orphans
~~~

Chỉ dùng --volumes khi project sở hữu hoàn toàn volume thử nghiệm và không chứa dữ liệu cần giữ. Không chạy cleanup trên project name dùng chung hoặc môi trường có dữ liệu thật.

### Kiểm tra dependency ở mức phù hợp

Smoke test không cần tái tạo toàn bộ production cluster. Cần xác định dependency nào là điều kiện để kiểm tra luồng tối thiểu:

- Database dùng schema nhỏ, dữ liệu seed tối thiểu.
- Broker dùng topic hoặc queue riêng cho job.
- Cache dùng namespace/key prefix riêng.
- External API được thay bằng mock hoặc sandbox nếu phù hợp.
- Không phụ thuộc dịch vụ ngoài không cần thiết chỉ để kiểm tra image có khởi động.

Nếu test phụ thuộc một hệ thống bên ngoài đang chập chờn, kết quả có thể flaky và không còn chỉ phản ánh chất lượng image.

## 11. Kiểm tra cấu hình runtime và quyền

Smoke test nên chạy container với các thiết lập gần production, nhất là user và filesystem permissions.

Ví dụ kiểm tra user mặc định:

~~~bash
docker image inspect --format '{{.Config.User}}' "$IMAGE_REF"
~~~

Nếu policy yêu cầu non-root, có thể xác minh UID thực tế bằng endpoint hoặc command test phù hợp. Không override user thành root chỉ để làm test pass nếu production sẽ chạy non-root.

Một số kiểm tra hữu ích:

- Ứng dụng có đọc được file cấu hình được mount không?
- Thư mục ghi dữ liệu có quyền đúng không?
- Root filesystem có thể chạy ở chế độ read-only nếu policy yêu cầu không?
- Ứng dụng có ghi nhầm vào thư mục không writable không?
- Container có cần capability ngoài danh sách tối thiểu không?
- Environment bắt buộc có được truyền đúng không?
- Timezone, CA certificate và locale có sẵn khi ứng dụng cần không?

Có thể thử một số ràng buộc production:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  "$IMAGE_REF" \
  --smoke-check
~~~

Lệnh chỉ là mẫu; không phải ứng dụng nào cũng có command --smoke-check hoặc chạy được với toàn bộ ràng buộc này. Hãy dùng chính sách runtime thực tế và cấp writable path/capability có lý do rõ ràng. Smoke test có thể chạy nhiều profile, nhưng phải phân biệt profile cơ bản với profile production-hardening.

## 12. Kiểm tra biến môi trường và secret

Một image không nên chứa secret build-time hoặc runtime. Smoke test xác minh ứng dụng xử lý đúng khi thiếu biến bắt buộc và nhận cấu hình qua cơ chế được phê duyệt.

Ví dụ truyền biến không nhạy cảm:

~~~bash
docker run -d \
  --name smoke-api \
  -e APP_PROFILE=smoke \
  -e LOG_LEVEL=INFO \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE_REF"
~~~

Không đặt password, token hoặc private key trực tiếp trong lệnh được in ra log CI. Dùng secret store của nền tảng, file secret có quyền hạn chế hoặc cơ chế injection phù hợp.

Một smoke test tốt có thể kiểm tra:

- Thiếu biến bắt buộc khiến ứng dụng fail fast với thông báo rõ.
- Giá trị cấu hình hợp lệ cho phép startup.
- Secret không bị in ra stdout/stderr.
- Secret không được bake vào image layer.
- Ứng dụng không dùng giá trị mặc định nguy hiểm khi thiếu credential.

Không đưa giá trị secret thật vào artifact test report.

## 13. Smoke test cho image chạy tác vụ ngắn hạn

Không phải image nào cũng chạy HTTP server. Với worker, migration tool hoặc batch job, smoke test cần kiểm tra hành vi process:

- Container bắt đầu và kết thúc đúng.
- Exit code bằng 0 khi đầu vào hợp lệ.
- Output hoặc artifact kết quả xuất hiện.
- Lỗi đầu vào trả exit code khác 0.
- Process không treo vô hạn.
- Tác vụ không sửa dữ liệu ngoài phạm vi test.

Ví dụ:

~~~bash
docker run --rm \
  --name smoke-migration \
  "$IMAGE_REF" \
  --validate-only
~~~

Kiểm tra exit code:

~~~bash
docker run --rm "$IMAGE_REF" --validate-only
STATUS=$?
test "$STATUS" -eq 0
~~~

Với tác vụ có thời gian chạy dài, dùng timeout của runner hoặc wrapper để giới hạn thời gian. Khi timeout, thu thập log trước khi dừng container nếu còn có thể.

Không giả định mọi container cần ở trạng thái running sau smoke test. Với batch image, hoàn tất và thoát thành công có thể chính là kết quả mong đợi.

## 14. Script smoke test có cleanup

Một script có trap giúp dọn container khi test pass, fail hoặc bị ngắt. Ví dụ Bash:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

IMAGE_REF="$1"
if [ -z "$IMAGE_REF" ]; then
  echo "Usage: smoke-test.sh IMAGE_REF" >&2
  exit 2
fi

CONTAINER_NAME="smoke-api-$$"
HOST_PORT=18080
BASE_URL="http://127.0.0.1:$HOST_PORT"

cleanup() {
  docker logs "$CONTAINER_NAME" 2>/dev/null || true
  docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
}

trap cleanup EXIT

docker run -d \
  --name "$CONTAINER_NAME" \
  -p "127.0.0.1:$HOST_PORT:8080" \
  "$IMAGE_REF"

ready=0
for attempt in $(seq 1 30); do
  if curl --connect-timeout 2 --max-time 5 \
      --fail --silent "$BASE_URL/health/ready" >/dev/null; then
    ready=1
    break
  fi

  running=$(docker inspect --format '{{.State.Running}}' "$CONTAINER_NAME")
  if [ "$running" != "true" ]; then
    echo "Container exited before becoming ready" >&2
    exit 1
  fi

  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "Readiness timeout" >&2
  exit 1
fi

curl --fail --silent --show-error "$BASE_URL/api/version"
echo "Smoke test passed for $IMAGE_REF"
~~~

Script này minh họa cho Bash runner có Docker CLI, curl và quyền truy cập daemon. Nó giả định ứng dụng lắng nghe cổng 8080 và có hai endpoint đã nêu. Cần thay bằng contract của ứng dụng thực tế.

Lưu ý về cleanup:

- Tên container có PID giúp giảm xung đột giữa job song song trên cùng daemon.
- Trap chạy cleanup khi script thoát bình thường hoặc do lỗi shell.
- Log được thu thập trước khi xóa container.
- docker rm -f chỉ tác động container có tên riêng của job.
- Nếu cần giữ log hoặc container để điều tra, có thể thêm chế độ preserve-on-failure có kiểm soát.

Nếu runner bị kill cứng hoặc máy host mất điện, trap có thể không chạy. Vì vậy, nên dùng tên tài nguyên có nhãn job và có job cleanup định kỳ cho tài nguyên thử nghiệm mồ côi.

## 15. Một smoke test cần kiểm tra bao nhiêu?

Bộ smoke test nên nhỏ nhưng có ý nghĩa. Với một API, có thể gồm:

1. Container được tạo thành công.
2. Process vẫn chạy sau startup.
3. Readiness endpoint trả thành công.
4. Endpoint version trả đúng version/build metadata.
5. Một request read-only quan trọng trả response schema tối thiểu.
6. Container dừng theo tín hiệu nếu test cần kiểm tra shutdown.

Không nên đưa toàn bộ regression suite vào smoke test. Nếu test kéo dài hàng chục phút và cần nhiều dependency, đó có thể là integration hoặc end-to-end test.

Một tiêu chí hữu ích là: khi smoke test thất bại, người đọc có thể nhanh chóng hiểu image có vấn đề ở bước khởi động, cấu hình, port hay request tối thiểu nào.

## 16. Chạy smoke test trong CI/CD

Pipeline cần dùng tag riêng cho từng lần chạy và truyền image reference cho script test.

Ví dụ shell:

~~~bash
set -euo pipefail

IMAGE_REPO=registry.example.com/team/orders-api
IMAGE_TAG="ci-$CI_PIPELINE_ID"
IMAGE_REF="$IMAGE_REPO:$IMAGE_TAG"

docker build --pull -t "$IMAGE_REF" .

IMAGE_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
printf 'Built image ID: %s\n' "$IMAGE_ID"

./ci/smoke-test.sh "$IMAGE_REF"

CURRENT_ID=$(docker image inspect --format '{{.Id}}' "$IMAGE_REF")
test "$CURRENT_ID" = "$IMAGE_ID"

echo "Smoke test passed for image ID $IMAGE_ID"
~~~

Tên biến CI_PIPELINE_ID phụ thuộc nền tảng. Nếu runner dùng PowerShell hoặc shell khác, cú pháp cần điều chỉnh. Pipeline cần bảo đảm Docker daemon, network và port test không xung đột với job khác.

Sau smoke test thành công, pipeline có thể:

- Chạy scanner và policy gate.
- Ký image hoặc tạo attestation.
- Push candidate lên registry.
- Promote cùng digest sang repository/tag release.
- Lưu image ID, digest, commit SHA và test report.
- Chỉ deploy artifact đã được phê duyệt.

Không build lại image ở bước release nếu mục tiêu là phát hành đúng artifact đã test. Nếu buộc phải rebuild, phải xem đó là artifact mới và chạy lại các gate cần thiết.

## 17. Test image local và test image sau khi push

Smoke test local kiểm tra image vừa build trong local engine. Nó hữu ích để phát hiện lỗi nhanh trước khi push. Tuy nhiên, đường phân phối sau push có thể có các khác biệt:

- Registry manifest hoặc layer bị lỗi.
- Credential/pull policy của môi trường runtime không đúng.
- Image được mirror hoặc promote nhầm digest.
- Multi-platform manifest không chứa kiến trúc cần triển khai.
- Runtime production dùng daemon, network hoặc security policy khác.

Vì vậy, pipeline có thể có hai lớp:

**Local smoke test:** chạy image vừa build bằng image ID hoặc tag candidate local.

**Registry smoke test:** push image candidate tới registry staging, pull lại bằng digest, rồi chạy smoke test trên artifact đã phân phối.

Registry smoke test xác minh thêm đường pull và tính toàn vẹn artifact qua registry. Nếu quy trình có nhiều kiến trúc, cần test từng platform hoặc ít nhất kiểm tra manifest và test platform quan trọng.

## 18. Kiểm tra multi-platform image

Image có thể được build cho linux/amd64 và linux/arm64. Một smoke test trên máy amd64 không chứng minh biến thể arm64 chạy được.

Với Buildx, có thể build nhiều platform và push manifest list:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:ci-4821 \
  --push .
~~~

Sau đó kiểm tra manifest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:ci-4821
~~~

Để smoke test từng platform, cần runner native tương ứng hoặc môi trường emulation đã được cấu hình và chấp nhận. Emulation có thể có khác biệt hiệu năng và không thay thế hoàn toàn kiểm thử trên phần cứng mục tiêu.

Ghi lại platform đã test. Không đánh dấu toàn bộ multi-platform artifact là đã smoke test nếu mới chỉ chạy một architecture mà không có kiểm tra bổ sung.

## 19. Smoke test trong môi trường gần production

Smoke test cần đủ gần môi trường triển khai để phát hiện lỗi cấu hình quan trọng, nhưng vẫn cô lập để không ảnh hưởng hệ thống thật.

Các thuộc tính nên cân nhắc:

- Cùng user mặc định và security options.
- Cùng port/container command.
- Cùng loại filesystem và writable path.
- Cùng cách truyền environment/config.
- Cùng resource limits cơ bản nếu chúng ảnh hưởng startup.
- Network policy và DNS tương tự ở mức cần thiết.
- Dependency dùng sandbox/test instance.
- Không có quyền truy cập production secret hoặc production data.

Không nhất thiết sao chép toàn bộ production environment. Càng nhiều dependency ngoài, test càng dễ flaky và tốn thời gian. Chỉ đưa vào những điều kiện có ảnh hưởng trực tiếp tới mục tiêu smoke test.

## 20. Chẩn đoán khi smoke test thất bại

Khi test fail, cần giữ lại bằng chứng đủ để xác định nguyên nhân:

~~~bash
docker ps -a --filter name=smoke-api
docker inspect smoke-api
docker logs --timestamps smoke-api
docker image inspect "$IMAGE_REF"
~~~

Các nhóm lỗi thường gặp:

| Biểu hiện | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Container tạo không được | Image reference sai, platform hoặc runtime error | Kiểm tra build output và inspect |
| Container thoát ngay | Entrypoint lỗi, thiếu file, cấu hình sai | Đọc exit code và logs |
| Container chạy nhưng endpoint không truy cập được | Sai port, bind address hoặc app chưa ready | Kiểm tra port mapping và listener |
| Health endpoint trả 500 | Dependency/config/application startup chưa đạt | Đọc app log và trạng thái dependency |
| Request timeout | Deadlock, dependency chậm, route sai | Kiểm tra logs, timeout và network |
| Permission denied | User không có quyền đọc/ghi file | Kiểm tra owner, mode và mount |
| Chạy local được nhưng CI fail | Port conflict, thiếu secret, network hoặc Docker context khác | So sánh môi trường runner |
| amd64 pass nhưng arm64 fail | Image platform hoặc binary không tương thích | Kiểm tra manifest và native dependency |
| Test pass nhưng deploy fail | Khác biệt cấu hình/runtime/registry | Đối chiếu digest và deployment settings |

Không sửa test để bỏ qua lỗi chỉ nhằm làm pipeline xanh. Nếu smoke test không còn phản ánh contract thực tế, hãy sửa test và giải thích thay đổi.

## 21. Flaky smoke test và cách giảm nhiễu

Một smoke test lúc pass lúc fail dù image không thay đổi thường có nguyên nhân ở môi trường hoặc cách kiểm tra:

- Startup time biến động do CPU contention.
- Port host bị job khác chiếm.
- Dependency test khởi động chưa xong.
- DNS hoặc registry tạm thời lỗi.
- Health endpoint phụ thuộc hệ thống bên ngoài.
- Test dùng sleep cố định thay vì đợi trạng thái.
- Cleanup không hoàn tất khiến tài nguyên cũ còn lại.
- Test data dùng chung giữa job song song.

Cách giảm flaky:

- Dùng port động hoặc dải port riêng theo job.
- Dùng tên container/network/project duy nhất.
- Chờ readiness bằng polling có timeout thay vì sleep cố định.
- Dùng dependency cô lập và health check riêng.
- Giữ test idempotent và dữ liệu riêng.
- Đặt timeout tổng cho job.
- Thu thập log khi thất bại.
- Giới hạn retry; retry không được che lỗi lặp lại có tính hệ thống.
- Theo dõi tỷ lệ flaky và nguyên nhân theo thời gian.

Nếu phải retry, ghi nhận lần đầu thất bại và lý do retry. Một pipeline chỉ báo pass sau nhiều lần thử có thể che sự không ổn định thực tế.

## 22. Bảo mật trong smoke test

Smoke test chạy image candidate, vì vậy cần giả định image có thể chứa lỗi hoặc hành vi ngoài mong muốn. Môi trường test phải giới hạn quyền và dữ liệu.

Nguyên tắc:

- Không mount Docker socket vào container được test.
- Không cấp privileged nếu ứng dụng không cần.
- Không dùng production credential hoặc dữ liệu thật.
- Dùng network riêng và chỉ mở port cần thiết.
- Giới hạn CPU, memory và thời gian chạy.
- Dùng user không đặc quyền theo policy.
- Thu hồi secret và xóa resource sau test.
- Không in token hoặc environment nhạy cảm vào report.
- Chạy image không rõ nguồn trong runner cô lập, không có quyền truy cập hạ tầng nhạy cảm.

Smoke test không phải sandbox bảo mật hoàn chỉnh. Nếu image bị nghi ngờ độc hại, cần môi trường phân tích riêng với quyền hạn chặt chẽ.

## 23. Ghi nhận kết quả và truy xuất artifact

Một kết quả smoke test hữu ích cần chỉ ra chính xác image nào được test và test nào đã chạy.

Metadata đề xuất:

| Trường | Mục đích |
|---|---|
| Repository và candidate tag | Định vị image dễ đọc |
| Image ID | Xác nhận image local đã chạy |
| Registry digest | Định danh artifact được phân phối |
| Commit SHA | Liên kết image với source |
| Build/run ID | Truy xuất pipeline |
| Platform | Xác định architecture đã test |
| Test suite/version | Biết chính xác bộ smoke test |
| Thời điểm và runner | Điều tra khác biệt môi trường |
| Kết quả và thời lượng | Đánh giá pass/fail và độ ổn định |
| Log/artifact report | Bằng chứng điều tra |

Ví dụ report:

~~~text
IMAGE=registry.example.com/team/orders-api:ci-4821
IMAGE_ID=sha256:...
SOURCE_COMMIT=...
PLATFORM=linux/amd64
SMOKE_TEST=PASS
TESTED_ENDPOINTS=/health/ready,/api/version
DURATION_SECONDS=18
RUN_ID=4821
~~~

Không ghi secret, token hoặc nội dung dữ liệu cá nhân vào report. Sau khi push, bổ sung registry digest để liên kết kết quả smoke test với artifact đã được promote.

## 24. Checklist trước khi phát hành image

- [ ] Build image candidate với tag riêng cho pipeline.
- [ ] Ghi lại image ID và source commit.
- [ ] Bảo đảm test dùng đúng image candidate.
- [ ] Khởi chạy container với command và user gần production.
- [ ] Đặt timeout tổng và startup timeout.
- [ ] Xác nhận process không thoát ngoài dự kiến.
- [ ] Kiểm tra readiness/health endpoint.
- [ ] Gửi ít nhất một request hoặc thao tác tối thiểu có ý nghĩa.
- [ ] Kiểm tra status code và response cần thiết.
- [ ] Kiểm tra port, network và dependency tối thiểu.
- [ ] Kiểm tra file/config/runtime permission quan trọng.
- [ ] Không cấp production secret hoặc quyền quá mức.
- [ ] Thu thập log khi thất bại.
- [ ] Cleanup container, network và volume thử nghiệm an toàn.
- [ ] Xác minh tag vẫn trỏ tới image ID đã test.
- [ ] Nếu test registry artifact, pull lại bằng digest và kiểm tra.
- [ ] Ghi kết quả cùng image ID/digest, commit và platform.
- [ ] Chặn release nếu smoke test thất bại.
- [ ] Chỉ promote đúng artifact đã qua các quality gate.

## Những nhầm lẫn thường gặp

### Build thành công nghĩa là image chạy được

Build chỉ xác nhận các bước tạo image hoàn tất. Entrypoint, runtime file, permission và cấu hình vẫn có thể sai khi container khởi chạy.

### Test source code là đủ, không cần test image

Unit test không phát hiện mọi lỗi đóng gói. Smoke test chạy artifact thực tế để kiểm tra những gì runtime sẽ nhận.

### Container ở trạng thái running nghĩa là API sẵn sàng

Process có thể còn chạy trong khi ứng dụng đang warm-up hoặc chưa mở endpoint. Cần đợi readiness và kiểm tra response.

### Chỉ cần curl trả exit code 0

Curl có thể kết nối thành công nhưng server trả HTTP 500. Dùng chế độ fail theo HTTP status và kiểm tra nội dung response khi cần.

### Test một tag rồi build lại để release vẫn là cùng artifact

Build lại có thể tạo image khác do dependency, timestamp hoặc build input thay đổi. Phát hành đúng image ID/digest đã test hoặc chạy lại gate cho artifact mới.

### Smoke test phải kiểm tra toàn bộ nghiệp vụ

Smoke test cần ngắn và tập trung vào luồng tối thiểu. Regression và end-to-end test có phạm vi sâu hơn.

### Docker HEALTHCHECK tự động thay thế smoke test

HEALTHCHECK đánh giá trạng thái health khi container chạy. Smoke test là quy trình kiểm tra artifact trong pipeline, có thể gồm nhiều assertion và cleanup.

### Smoke test pass chứng minh image an toàn

Smoke test kiểm tra khả năng hoạt động cơ bản. Cần các gate riêng cho vulnerability, secret, signature, provenance và policy.

### Dùng sleep cố định là đủ để đợi ứng dụng

Startup duration có thể thay đổi. Polling readiness với timeout giúp tránh test quá sớm hoặc chờ lâu không cần thiết.

### Cleanup không quan trọng vì container chỉ dùng tạm

Container, network và volume còn sót có thể chiếm tài nguyên, xung đột tên/port và ảnh hưởng job tiếp theo. Cleanup phải là một phần của test lifecycle.

## Tự kiểm tra

1. Smoke test trên image khác gì unit test và integration test?
2. Vì sao phải chạy smoke test trên đúng image candidate sẽ phát hành?
3. Image ID và tag có vai trò khác nhau như thế nào?
4. Một smoke test HTTP cần kiểm tra những gì ngoài việc mở được kết nối?
5. Vì sao cần chờ readiness thay vì sleep một khoảng cố định?
6. Làm thế nào kiểm tra container thoát sớm do entrypoint hoặc command lỗi?
7. Khi image chạy batch job, smoke test nên đánh giá kết quả nào?
8. Khi nào cần dựng dependency bằng Docker Compose?
9. Vì sao không nên dùng production secret hoặc dữ liệu thật trong smoke test?
10. Làm thế nào tránh xung đột port và resource giữa các CI job chạy song song?
11. Smoke test local và registry smoke test kiểm tra những khác biệt nào?
12. Vì sao test linux/amd64 không chứng minh image linux/arm64 hoạt động?
13. Cần ghi metadata nào để liên kết kết quả test với image đã phát hành?
14. Nếu smoke test thất bại, cần thu thập bằng chứng gì trước cleanup?
15. Hãy thiết kế một pipeline build, smoke test, promote và deploy sao cho image được phát hành chính là artifact đã được kiểm tra.

Khi smoke test chạy trên đúng image candidate, kiểm tra một luồng tối thiểu có timeout và cleanup rõ ràng, pipeline có thể phát hiện sớm lỗi đóng gói và chỉ chuyển tiếp artifact đã vượt qua cổng kiểm tra cơ bản.

