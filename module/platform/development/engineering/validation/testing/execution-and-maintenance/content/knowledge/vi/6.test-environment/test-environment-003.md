# Container và môi trường tạm thời theo từng lần chạy

Một bộ kiểm thử có thể phụ thuộc vào ứng dụng, cơ sở dữ liệu, hàng đợi thông điệp, dịch vụ xác thực và nhiều cấu hình môi trường. Nếu các thành phần này được cài đặt thủ công trên một máy dùng chung, kết quả dễ bị ảnh hưởng bởi phiên bản phần mềm, dữ liệu còn sót lại hoặc thay đổi do một nhóm khác thực hiện. Việc dựng lại môi trường sau một lần chạy cũng có thể tốn nhiều thời gian.

**Container và môi trường tạm thời (ephemeral environment)** giúp tạo một ngữ cảnh kiểm thử có thể dựng lên, sử dụng và hủy bỏ theo vòng đời của test run hoặc pull request. Container đóng gói tiến trình cùng các phụ thuộc cần thiết; môi trường tạm thời kết hợp nhiều container, cấu hình, mạng và dữ liệu để tạo thành hệ thống đủ cho một đợt kiểm thử. Mỗi run có thể nhận một namespace riêng, nhờ đó các lần chạy song song ít va chạm và có thể tái lập điều kiện thực thi.

## 1. Phân biệt image, container và môi trường tạm thời

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

- **Container image:** gói bất biến ở góc nhìn sử dụng, chứa filesystem, thư viện, runtime và cấu hình mặc định để khởi chạy một tiến trình. Image được build một lần và có thể dùng cho nhiều lần chạy.
- **Container:** một phiên bản đang chạy của image, có tiến trình, mạng, filesystem ghi tạm và giới hạn tài nguyên riêng. Container có thể bị dừng hoặc xóa mà không làm thay đổi image gốc.
- **Môi trường kiểm thử tạm thời:** tập hợp tài nguyên phối hợp với nhau, ví dụ container ứng dụng, database, cache, message broker, cấu hình, dữ liệu seed và mạng nội bộ. Môi trường được tạo cho một mục đích hoặc một run rồi thu hồi.

Ví dụ, image `orders-api` có thể được khởi chạy thành một container cho run `ci-8421`. Cùng run đó còn có container PostgreSQL và Redis, tất cả nối vào một mạng riêng. Tập hợp này mới là môi trường kiểm thử của run. Một run khác có namespace khác sẽ có container, volume và dữ liệu riêng.

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Image | Chạy phần mềm nào, với phiên bản và phụ thuộc nào? |
| Container | Tiến trình nào đang chạy từ image đó, với cấu hình và giới hạn nào? |
| Môi trường tạm thời | Các dịch vụ, mạng, dữ liệu và cấu hình nào cùng tạo nên điều kiện kiểm thử? |
| Test run | Bộ test nào chạy trong môi trường đó, trên build nào và tạo ra kết quả gì? |

Container giúp đóng gói và cô lập tiến trình, nhưng bản thân một container chưa phải môi trường hoàn chỉnh. Nếu test cần database, dịch vụ phụ thuộc và dữ liệu, chúng phải được khai báo và quản lý cùng vòng đời.

## 2. Vì sao nên tạo môi trường theo từng lần chạy?

Môi trường tạm thời giải quyết các vấn đề thường gặp khi nhiều developer hoặc CI job dùng chung một hệ thống:

- **Giảm sai khác giữa máy:** image xác định runtime và dependency, hạn chế tình trạng máy này có thư viện hoặc phiên bản khác máy kia.
- **Cô lập dữ liệu:** mỗi run dùng database, schema, volume hoặc namespace riêng; dữ liệu của run này không làm thay đổi kết quả run khác.
- **Chạy song song:** nhiều pull request hoặc worker có thể dựng môi trường riêng mà không tranh chấp cùng container và cổng dịch vụ.
- **Tái lập lỗi:** nhóm có thể dựng lại cùng image, cấu hình và phiên bản fixture để kiểm tra một lỗi đã phát hiện.
- **Thu hồi tài nguyên:** sau khi thu thập log và kết quả, hệ thống có thể hủy container, network, volume và namespace để tránh tích lũy tài nguyên cũ.
- **Kiểm tra tích hợp thực tế hơn:** test có thể dùng database, cache, broker hoặc dịch vụ giả lập thật trong phạm vi được kiểm soát thay vì phụ thuộc một hệ thống dùng chung.

Môi trường tạm thời đặc biệt hữu ích cho integration test, contract test, end-to-end test, kiểm thử migration và các test có phụ thuộc trạng thái. Với unit test thuần, việc khởi chạy cả một stack thường không cần thiết; chỉ dùng container cho phụ thuộc mà unit test thực sự cần.

## 3. Chọn mức cô lập phù hợp

Không phải lúc nào cũng cần dựng cả một bản sao của hệ thống. Chọn mức nhỏ nhất nhưng vẫn tái hiện được rủi ro cần kiểm tra.

| Mức môi trường | Cách tổ chức | Khi phù hợp |
|---|---|---|
| Container đơn | Một container cho database, broker hoặc service giả lập. | Test cần một phụ thuộc cụ thể; phần còn lại chạy trong tiến trình test. |
| Compose stack | Nhiều container và network được khai báo trong một file Compose. | Integration hoặc end-to-end test cần một nhóm dịch vụ phối hợp. |
| Testcontainers | Test code tạo và hủy dependency container trong fixture hoặc lifecycle của framework. | Test cần dependency động, cổng ngẫu nhiên và vòng đời gắn trực tiếp với test suite. |
| Namespace Kubernetes | Tạo namespace riêng với deployment, service, config và dữ liệu cho một run hoặc pull request. | Hệ thống triển khai trên Kubernetes và cần kiểm tra gần với cấu hình cluster. |
| Preview environment | Mỗi pull request có URL và deployment riêng, thường kết hợp namespace hoặc hạ tầng tạm thời. | Cần kiểm thử UI, luồng tích hợp hoặc cho reviewer xác minh bản thay đổi. |

Mức cô lập càng rộng thì chi phí khởi tạo, tài nguyên và thời gian dọn dẹp càng cao. Một stack Compose cho integration test thường nhanh và đơn giản hơn việc dựng một cluster đầy đủ. Ngược lại, nếu lỗi phụ thuộc vào ingress, service mesh, policy hoặc controller của Kubernetes, chạy mọi thứ trong một container đơn có thể không tái hiện được vấn đề.

## 4. Thiết kế image có thể tái lập

Chất lượng môi trường bắt đầu từ image. Nếu image thay đổi ngoài kiểm soát, cùng một test run có thể cho kết quả khác nhau dù mã test không đổi.

Khi xây dựng image cho kiểm thử, nên:

1. **Chọn base image có phiên bản rõ ràng:** tránh dùng tag trôi nổi như `latest` trong pipeline cần tái lập.
2. **Khóa dependency:** dùng lockfile hoặc phiên bản dependency cụ thể; cài đặt theo lockfile trong bước build.
3. **Build từ source đã xác định:** gắn commit SHA, build ID hoặc version vào metadata của image.
4. **Ưu tiên image bất biến:** trong pipeline phát hành hoặc kiểm thử cần truy vết chặt, ghi lại digest image đã dùng, không chỉ tên tag.
5. **Giảm nội dung không cần thiết:** chỉ cài runtime và công cụ cần cho ứng dụng hoặc test runner để giảm kích thước và bề mặt tấn công.
6. **Chạy bằng user ít quyền:** tránh chạy ứng dụng và test runner bằng root nếu không có lý do kỹ thuật.
7. **Không đóng gói secret:** credential được cấp lúc chạy từ secret store; không đưa vào Dockerfile, build argument, layer, image history hoặc artifact.
8. **Kiểm tra image trước khi dùng:** quét lỗ hổng và cập nhật base image theo chính sách của nhóm.

Ví dụ Dockerfile tối giản cho một ứng dụng Python:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=10001:10001 . ./
USER 10001:10001

EXPOSE 8080
CMD ["python", "-m", "orders_api"]
```

Đây là ví dụ minh họa. Trong pipeline thực tế, nên khóa base image bằng digest, dùng lockfile phù hợp và build trong context tối thiểu. Không truyền password hoặc token qua `ARG` hay ghi chúng vào layer. Nếu cần chứng chỉ hoặc secret lúc chạy, mount từ secret store với quyền đọc tối thiểu và vòng đời ngắn.

## 5. Dựng một stack tạm thời bằng Docker Compose

Docker Compose phù hợp khi test cần nhiều dịch vụ phối hợp. File Compose mô tả các service, network, volume, health check và dependency; runner cung cấp namespace riêng cho mỗi lần chạy.

Ví dụ sau dựng API và PostgreSQL:

```yaml
services:
  db:
    image: postgres:16.4
    environment:
      POSTGRES_DB: orders_test
      POSTGRES_USER: orders_test
      POSTGRES_PASSWORD: local-only-test-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_test -d orders_test"]
      interval: 3s
      timeout: 2s
      retries: 20
    volumes:
      - db_data:/var/lib/postgresql/data

  api:
    image: ${ORDERS_API_IMAGE:?ORDERS_API_IMAGE must be set}
    environment:
      DATABASE_URL: postgresql://orders_test:local-only-test-password@db:5432/orders_test
      APP_ENV: test
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"]
      interval: 5s
      timeout: 3s
      retries: 20
    ports:
      - "127.0.0.1::8080"

volumes:
  db_data:
```

Password trong ví dụ chỉ là giá trị giả dành cho database dùng cục bộ trong môi trường tạm thời. Với CI hoặc môi trường chia sẻ, hãy dùng secret injection phù hợp và không dùng credential có quyền truy cập hệ thống thật. Trong hệ thống cần tái lập chặt, pin image PostgreSQL bằng digest thay vì chỉ tag phiên bản.

Để chạy một stack riêng, tạo tên project từ run ID đã được chuẩn hóa:

```bash
export RUN_NAMESPACE="test-${CI_PIPELINE_ID}-${CI_JOB_ID}"
export ORDERS_API_IMAGE="registry.example.test/orders-api@sha256:replace-with-approved-digest"

docker compose -p "$RUN_NAMESPACE" up -d --wait
pytest tests/integration
docker compose -p "$RUN_NAMESPACE" logs --no-color > "${RUN_NAMESPACE}-logs.txt"
docker compose -p "$RUN_NAMESPACE" down --volumes --remove-orphans
```

Đây là trình tự minh họa cho shell kiểu POSIX; thay biến pipeline và image digest bằng giá trị thực của CI. `-p` tạo project namespace để tên container, network và volume được tách theo run. Lệnh `down --volumes` xóa dữ liệu của project đó, vì vậy chỉ dùng khi tên project được tạo riêng và đã được xác minh. Trong pipeline thật, đặt bước dọn dẹp trong cơ chế `finally`/`always` để vẫn chạy khi test thất bại hoặc bị hủy.

Không dùng một project name cố định cho nhiều run song song. Nếu hai job cùng gọi `up` hoặc `down` trên một project, chúng có thể dùng chung database hoặc job này xóa container của job kia.

## 6. Sẵn sàng của dịch vụ và thứ tự khởi tạo

Một container ở trạng thái `running` chưa chắc ứng dụng đã sẵn sàng nhận request. Tiến trình có thể đang chạy migration, nạp dữ liệu, chờ database hoặc khởi động cache. Nếu test bắt đầu quá sớm, kết quả sẽ chập chờn và thường bị nhầm là lỗi sản phẩm.

Nên thiết kế readiness theo các tín hiệu có thể kiểm chứng:

- **Health check của dependency:** database chấp nhận kết nối, broker sẵn sàng nhận client, cache phản hồi ping.
- **Readiness của ứng dụng:** endpoint health trả trạng thái sẵn sàng sau khi dependency và migration cần thiết hoàn tất.
- **Initialization hoàn tất:** schema đã được migrate, fixture đã seed, tài khoản test đã được tạo và trạng thái cần thiết đã được xác nhận.
- **Timeout hữu hạn:** chờ trong giới hạn rõ ràng; khi hết thời gian, báo dịch vụ nào chưa sẵn sàng cùng log liên quan.

Tránh dùng `sleep 30` như cơ chế duy nhất để đợi dịch vụ. Thời gian cố định có thể quá dài trên máy nhanh và vẫn quá ngắn khi CI bận. Hãy polling health endpoint hoặc trạng thái readiness với khoảng chờ tăng dần và timeout tối đa. Nếu service fail health check, thu thập log trước khi teardown để tìm nguyên nhân.

Thứ tự thường gặp là: tạo network và dependency → chờ dependency healthy → chạy migration → seed dữ liệu → khởi động hoặc xác nhận ứng dụng ready → chạy test. Có thể khởi động app và database đồng thời nếu orchestration hỗ trợ readiness dependency; điều quan trọng là test chỉ bắt đầu khi toàn bộ điều kiện tiên quyết đã đạt.

## 7. Tạo môi trường riêng cho mỗi run và worker

Mỗi lần chạy cần có định danh duy nhất. Có thể tạo namespace từ pipeline ID, job ID, pull request number hoặc run UUID. Tên nên ngắn, hợp lệ với nền tảng và không chứa dữ liệu nhạy cảm.

Ví dụ:

```text
test-pr-481-job-2
test-pipeline-8421-shard-0
test-run-7f3a91
```

Namespace cần được áp dụng đồng bộ cho:

- Tên Compose project hoặc Kubernetes namespace.
- Container, network, volume, database/schema và queue/topic.
- Tenant, bucket hoặc thư mục dữ liệu do test tạo.
- Tên artifact, log và báo cáo gắn với run.
- Lock hoặc lease quản lý tài nguyên nếu có.

Khi một run chia thành nhiều shard, cần quyết định tài nguyên nào dùng chung và tài nguyên nào riêng theo shard. Ví dụ, một image ứng dụng có thể dùng chung vì bất biến; database và dữ liệu nghiệp vụ nên tách theo shard nếu test có thao tác ghi. Nếu cần một database dùng chung, phải phân vùng schema hoặc namespace dữ liệu, tránh các test cập nhật cùng bản ghi.

Không nên chỉ đặt tên container riêng nhưng lại dùng chung database hoặc tài khoản có trạng thái thay đổi. Cô lập phải bao phủ cả các tài nguyên có thể ảnh hưởng kết quả, không chỉ tiến trình ứng dụng.

## 8. Dùng Testcontainers để quản lý dependency từ test code

Testcontainers cho phép test khởi chạy dependency trong container và tự quản lý vòng đời của chúng. Cách này hữu ích khi mỗi test suite cần một phiên bản database hoặc service cụ thể và muốn tránh yêu cầu developer cài đặt thủ công.

Ví dụ với Java, JUnit và PostgreSQL:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class OrderRepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16.4")
            .withDatabaseName("orders_test")
            .withUsername("orders_test")
            .withPassword("local-only-test-password");

    @Test
    void databaseStartsAndAcceptsConnections() {
        assertTrue(database.isRunning());
        // Khởi tạo datasource từ database.getJdbcUrl(),
        // database.getUsername() và database.getPassword().
    }
}
```

Ví dụ tập trung minh họa vòng đời container. Dự án cần thêm dependency Testcontainers phù hợp với phiên bản JUnit và driver PostgreSQL, đồng thời dùng phiên bản image được tổ chức phê duyệt. `@Container` ở cấp static thường chia sẻ container trong phạm vi class; nếu test cần trạng thái sạch cho từng method, hãy reset schema/dữ liệu hoặc chọn vòng đời container phù hợp.

Testcontainers thường tự chọn cổng host khả dụng và cung cấp JDBC URL đã ánh xạ. Hãy lấy URL từ container đang chạy thay vì ghi cứng cổng. Điều này tránh xung đột khi nhiều suite chạy song song trên cùng máy.

## 9. Quản lý dữ liệu và trạng thái trong môi trường tạm thời

Container mới không tự động bảo đảm dữ liệu mới. Nếu dùng named volume tồn tại lâu, database có thể giữ dữ liệu từ lần chạy trước. Nếu test gọi dịch vụ ngoài hoặc database dùng chung, trạng thái vẫn có thể tồn tại sau khi container bị xóa.

Để bảo đảm tính độc lập:

1. Dùng volume riêng cho mỗi project hoặc run; chỉ tái sử dụng volume khi có chủ đích và có cơ chế reset.
2. Chạy migration từ đúng phiên bản ứng dụng hoặc schema cần kiểm thử.
3. Seed dữ liệu tối thiểu, có định danh và có thể tái tạo.
4. Tạo account và tenant thử nghiệm theo run hoặc worker nếu test có thay đổi trạng thái.
5. Dọn dữ liệu theo namespace của run; không xóa dữ liệu ngoài phạm vi sở hữu.
6. Kiểm tra cleanup kể cả khi test fail, timeout hoặc runner bị hủy.

Với test migration, cần có dữ liệu đại diện cho trạng thái trước migration, rồi xác minh dữ liệu và schema sau khi nâng cấp. Nếu mỗi lần chỉ tạo database rỗng mới, nhóm có thể bỏ sót lỗi chỉ xuất hiện khi nâng cấp dữ liệu đang tồn tại.

Không đưa dữ liệu production hoặc bản sao chứa thông tin cá nhân chưa được xử lý vào image hay volume dùng chung. Ưu tiên dữ liệu tổng hợp. Nếu cần dữ liệu đã ẩn danh, tuân thủ quy trình quản lý dữ liệu và quyền truy cập của tổ chức.

## 10. Thu thập bằng chứng trước khi hủy môi trường

Môi trường tạm thời được thiết kế để hủy bỏ, nhưng bằng chứng kiểm thử cần được giữ lại theo chính sách. Nếu teardown diễn ra trước khi thu thập log, trace hoặc báo cáo, nhóm có thể mất dữ liệu quan trọng để điều tra.

Trước khi xóa tài nguyên, thu thập những thông tin cần thiết:

- Test report, trạng thái từng case và run ID.
- Log stdout/stderr của ứng dụng và dependency.
- Build ID, commit SHA, image tag và image digest.
- Phiên bản cấu hình, schema/migration và seed data.
- Thông tin health check, thời điểm readiness và lỗi khởi động.
- Screenshot, trace hoặc request/response đã loại bỏ secret khi cần.
- Danh sách tài nguyên được tạo và trạng thái cleanup.

Không lưu password, token, cookie, private key hoặc header xác thực trong artifact. Trước khi upload, làm sạch log và kiểm tra báo cáo đã che giá trị nhạy cảm. Giữ bằng chứng theo thời hạn lưu trữ của dự án, không giữ toàn bộ filesystem hoặc volume của môi trường nếu không có nhu cầu rõ ràng.

## 11. Tự động dọn dẹp và xử lý môi trường bị bỏ quên

Teardown nên là một phần bắt buộc của workflow, không phụ thuộc vào việc test pass. Một run có thể bị hủy do timeout, mất runner hoặc lỗi pipeline; vì vậy cần cả cleanup chủ động và cơ chế thu hồi dự phòng.

Một quy trình vòng đời thường gồm:

1. **Allocate:** tạo namespace và gắn owner, run ID, thời điểm tạo, TTL.
2. **Provision:** khởi chạy image, network, volume, dependency và cấu hình.
3. **Ready:** xác minh health, migration, seed và account.
4. **Execute:** chạy test, lưu result và bằng chứng.
5. **Collect:** tải report và log đã làm sạch trước khi hủy tài nguyên.
6. **Destroy:** xóa container, network, volume, namespace và tài nguyên tạm do run sở hữu.
7. **Verify cleanup:** xác nhận không còn tài nguyên ngoài dự kiến; ghi lỗi cleanup nếu có.

Nên gắn nhãn hoặc annotation cho tài nguyên tạm như `owner=ci`, `run_id=...`, `created_at=...` và `expires_at=...`. Một janitor job có thể tìm các tài nguyên đã quá TTL và thu hồi chúng theo chính sách. Janitor phải kiểm tra owner, trạng thái và phạm vi trước khi xóa; không dùng quy tắc xóa theo tên chung có thể đụng tới môi trường dùng chung.

Nếu cleanup thất bại, ghi lại tài nguyên còn sót, lý do và hành động tiếp theo. Không đánh dấu run là đã dọn sạch khi chỉ có lệnh teardown được gọi mà chưa xác minh kết quả.

## 12. Tích hợp môi trường tạm thời vào CI/CD

Trong pipeline, môi trường nên được tạo sau khi xác định build và cấu hình mục tiêu, rồi gắn với run ID. Một luồng khái niệm:

```mermaid
flowchart TD
    A[Pull request hoặc pipeline bắt đầu] --> B[Xác định commit và image digest]
    B --> C[Tạo run ID và namespace riêng]
    C --> D[Khởi chạy container và dependency]
    D --> E{Health và readiness đạt?}
    E -->|Không| F[Thu log khởi động và đánh dấu lỗi môi trường]
    E -->|Có| G[Migration và seed dữ liệu]
    G --> H[Chạy test suite]
    H --> I[Thu report, log và trace đã làm sạch]
    F --> I
    I --> J[Teardown và xác minh cleanup]
    J --> K[Publish kết quả cùng metadata run]
```

Pipeline cần phân biệt lỗi môi trường với lỗi sản phẩm. Nếu database không ready, test chưa được thực thi; kết quả nên thể hiện blocked hoặc environment setup failure theo quy ước, không tạo hàng loạt defect sản phẩm từ các test không thể bắt đầu.

Đối với preview environment theo pull request, nên:

- Tạo deployment từ commit của pull request và gắn liên kết tới PR.
- Dùng namespace, hostname và dữ liệu riêng cho PR.
- Chỉ cấp secret cần thiết cho job đáng tin cậy; pull request từ nguồn không tin cậy không được tùy ý đọc secret có quyền cao.
- Đặt TTL cho môi trường preview và hủy khi PR đóng hoặc hết hạn.
- Ghi lại image digest và config revision để có thể dựng lại bản đã kiểm thử.
- Bảo vệ endpoint preview bằng cơ chế xác thực phù hợp, tránh để dữ liệu test hoặc dịch vụ nội bộ mở công khai.

## 13. Ví dụ vòng đời một run

Giả sử pipeline cần kiểm tra thay đổi ở dịch vụ đặt hàng. Test cần API, PostgreSQL và Redis. Mỗi pipeline job tạo một môi trường tạm thời riêng.

1. Pipeline nhận commit `a13b7c2`, build image API và ghi digest vào metadata.
2. Runner tạo namespace `test-pipeline-8421-job-2` và dùng Compose khởi chạy PostgreSQL, Redis cùng API.
3. Health check xác nhận database và Redis sẵn sàng; API báo readiness sau khi migration hoàn tất.
4. Fixture tạo tenant, tài khoản operator và một số sản phẩm với định danh theo run.
5. Test suite chạy các luồng tạo đơn, cập nhật trạng thái và xử lý lỗi khi kho không đủ hàng.
6. Runner thu test report, log dịch vụ và commit/image/config metadata; các log được làm sạch secret.
7. Teardown xóa container, network và volume của namespace. Runner xác minh tài nguyên đã được thu hồi.
8. Pipeline lưu report cùng run ID để người review có thể truy lại kết quả của đúng commit.

Nếu hai pull request chạy cùng lúc, chúng có namespace, volume và dữ liệu riêng. Một run thất bại không làm thay đổi database của run còn lại. Nếu lỗi chỉ xuất hiện trên CI, nhóm có thể dựng lại image và cấu hình tương ứng để kiểm tra mà không phụ thuộc trạng thái còn sót trên máy runner cũ.

## 14. Giới hạn và rủi ro cần hiểu

Container giúp chuẩn hóa môi trường nhưng không giải quyết mọi khác biệt giữa local và production:

- **Khác biệt kernel và nền tảng:** container dùng kernel của host; hành vi có thể khác giữa Linux, Windows, kiến trúc CPU hoặc runtime container.
- **Khác biệt hạ tầng:** DNS, load balancer, ingress, TLS termination, service mesh, IAM và network policy có thể không được tái hiện trong Compose.
- **Phụ thuộc bên ngoài:** dịch vụ sandbox hoặc mock không nhất thiết có hành vi, giới hạn và độ trễ giống nhà cung cấp thật.
- **Tài nguyên:** giới hạn CPU, RAM, disk và số container có thể khiến test timeout hoặc bị OOM nếu không được cấu hình hợp lý.
- **Thời gian khởi động:** image pull, build, migration và seed có thể làm pipeline chậm; cache image và dependency có thể cải thiện thời gian nhưng phải giữ tính toàn vẹn.
- **Bảo mật:** container chia sẻ kernel host, vì vậy không nên xem container thông thường là ranh giới bảo mật mạnh để chạy mã không tin cậy. Cần giới hạn quyền, capabilities, mount, network và dùng sandbox/VM phù hợp khi mức cô lập cao hơn được yêu cầu.
- **Dữ liệu tồn tại ngoài container:** database dùng chung, object storage hoặc dịch vụ SaaS có thể giữ dữ liệu sau teardown; cần namespace và cleanup riêng.

Nếu mục tiêu là kiểm tra tính tương thích với production, hãy xác định phần nào cần mô phỏng chính xác và phần nào có thể giả lập. Với rủi ro liên quan đến hạ tầng, cần kiểm thử trên môi trường gần với kiến trúc triển khai thật thay vì suy luận từ một stack container đơn giản.

## 15. Theo dõi chi phí và hiệu quả môi trường

Môi trường tạm thời tiêu thụ CPU, RAM, disk, image storage và thời gian pipeline. Theo dõi một số chỉ số giúp chọn mức cô lập hợp lý:

| Chỉ số | Ý nghĩa vận hành |
|---|---|
| Provisioning time | Thời gian từ lúc yêu cầu môi trường đến khi readiness đạt. |
| Test execution time | Thời gian chạy test sau khi môi trường sẵn sàng. |
| Cleanup time | Thời gian thu hồi tài nguyên sau khi thu thập bằng chứng. |
| Environment failure rate | Tỷ lệ run không bắt đầu được test do lỗi dựng hoặc readiness. |
| Leaked resource count | Số container, volume, namespace hoặc tài nguyên quá TTL còn tồn tại. |
| Resource utilization | CPU, RAM, disk và network tiêu thụ theo run hoặc worker. |
| Reproducibility rate | Tỷ lệ run có thể dựng lại từ image/config/data revision đã lưu. |

Nếu thời gian provisioning chiếm phần lớn pipeline, cân nhắc cache image, dùng registry gần runner, khởi động dependency song song hoặc chuyển sang Testcontainers cho các test chỉ cần một vài dịch vụ. Nếu tài nguyên bị rò rỉ, cải thiện teardown và janitor trước khi tăng số worker song song.

## 16. Những sai lầm thường gặp

- **Dùng tag image trôi nổi:** cùng tên tag có thể trỏ tới nội dung khác nhau theo thời gian; hãy pin phiên bản và ghi digest khi cần truy vết.
- **Dùng namespace chung cho nhiều run:** container hoặc volume của các job có thể bị chia sẻ hay xóa nhầm.
- **Chỉ kiểm tra container đang chạy:** tiến trình chưa chắc đã sẵn sàng; cần health check và readiness có timeout.
- **Dùng `sleep` cố định thay cho readiness:** tạo thời gian chờ không ổn định và che giấu dependency chưa sẵn sàng.
- **Dùng chung database hoặc tài khoản có trạng thái thay đổi:** test song song có thể ghi đè dữ liệu và tạo flaky test.
- **Hủy môi trường trước khi thu bằng chứng:** log và trace cần cho điều tra có thể bị mất.
- **Không cleanup khi pipeline thất bại:** tài nguyên tồn đọng làm tăng chi phí và gây xung đột ở run sau.
- **Xóa volume hoặc namespace không kiểm tra owner:** có thể phá hủy môi trường dùng chung hoặc dữ liệu ngoài phạm vi run.
- **Đóng gói secret vào image:** credential có thể tồn tại trong layer, history hoặc registry lâu sau khi test kết thúc.
- **Coi container là bản sao đầy đủ của production:** khác biệt network, IAM, kernel và hạ tầng vẫn có thể làm kết quả khác nhau.
- **Tăng concurrency mà không tính quota:** runner có thể thiếu RAM, disk hoặc cổng và tạo lỗi môi trường hàng loạt.

## 17. Checklist cho môi trường tạm thời

**Trước khi chạy**

- [ ] Xác định run ID, owner và namespace duy nhất.
- [ ] Chọn image có phiên bản rõ ràng; ghi digest khi cần tái lập.
- [ ] Khai báo đầy đủ service, network, volume, dependency và cấu hình.
- [ ] Kiểm tra secret được cấp lúc chạy, không nằm trong image hoặc repository.
- [ ] Xác định quota CPU, RAM, disk và giới hạn concurrency.
- [ ] Xác định dữ liệu seed, account và namespace cần cô lập.
- [ ] Cấu hình health check, readiness và timeout hữu hạn.

**Trong khi chạy**

- [ ] Chỉ bắt đầu test sau khi dependency và ứng dụng ready.
- [ ] Theo dõi trạng thái container, resource utilization và lỗi khởi động.
- [ ] Giữ image, config và namespace bất biến trong cùng run.
- [ ] Gắn result và log với đúng run ID, build và worker.
- [ ] Che secret và dữ liệu nhạy cảm trong log, report và artifact.

**Sau khi chạy**

- [ ] Thu report, log, trace và metadata trước teardown.
- [ ] Chạy cleanup kể cả khi test fail hoặc bị hủy.
- [ ] Xóa đúng container, network, volume và namespace thuộc run.
- [ ] Xác minh cleanup và ghi lại tài nguyên còn sót nếu có.
- [ ] Đặt TTL và janitor cho tài nguyên bị bỏ quên.
- [ ] Lưu image digest, config revision, seed version và run ID để tái lập.

Khi container và môi trường tạm thời được quản lý theo vòng đời của từng run, nhóm có thể dựng lại phụ thuộc, cô lập dữ liệu, chạy kiểm thử song song và thu hồi tài nguyên có kiểm soát. Điều kiện quan trọng là image và cấu hình phải được định danh rõ, dịch vụ phải đạt readiness trước khi test bắt đầu, bằng chứng phải được thu trước teardown và mọi tài nguyên phải gắn với một owner cùng namespace cụ thể. Nhờ vậy, kết quả kiểm thử dễ tái lập và truy vết hơn trong quy trình CI/CD.
