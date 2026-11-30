# Kiểm thử tích hợp bằng môi trường cô lập và dọn tài nguyên

Một chức năng Java có thể vượt qua toàn bộ unit test nhưng vẫn thất bại khi chạy trên Alibaba Cloud: quyền RAM không đúng, OSS dùng nhầm Region, kết nối RDS bị chặn bởi security group, ứng dụng trong ACK không truy cập được endpoint hoặc một thông điệp bị xử lý hai lần. Kiểm thử tích hợp (*integration testing*) nhằm phát hiện những vấn đề này bằng cách chạy nhiều thành phần cùng nhau. Khi phép thử tạo ra bucket, object, ECS, database, queue hay tài nguyên mạng thật, bài toán khó hơn là **kiểm thử mà không ảnh hưởng môi trường đang phục vụ khách hàng và thu hồi đầy đủ tài nguyên sau đó**.

Bài học thuộc chương **Tích hợp dịch vụ trong Java** của module **CLOUD_PROVIDERS_ALIBABA**. Trong phạm vi module tìm hiểu tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện trên Alibaba Cloud, nội dung này hướng dẫn thiết kế môi trường thử nghiệm cô lập, tổ chức test Java/Spring Boot, ghi nhận tài nguyên được tạo và triển khai cơ chế dọn tài nguyên tin cậy. Những kỹ thuật đó vừa hỗ trợ hệ thống an toàn, có khả năng mở rộng, vừa giới hạn chi phí tài nguyên thử nghiệm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt unit test, contract test, kiểm thử tích hợp cục bộ, kiểm thử tích hợp trên Alibaba Cloud và end-to-end test; chọn đúng mức độ kiểm chứng.
2. Thiết kế **sandbox cô lập** theo tài khoản, RAM, VPC, Region, dữ liệu và giới hạn ngân sách, thay vì cho test dùng tài nguyên production.
3. Tạo **test run ID** và gắn nhãn/tiền tố vào tài nguyên để truy vết chính xác chủ sở hữu, thời gian hết hạn và dependencies.
4. Viết JUnit 5 test Java làm việc với OSS bucket private dùng chung cho phép thử và **chỉ xóa object mà test đã tạo**.
5. Đánh giá lựa chọn Testcontainers đối với RDS/Redis và thử nghiệm thực với ECS/OSS/ACK/Function Compute/RocketMQ/EventBridge.
6. Triển khai cleanup bằng `try/finally` và `@AfterEach`, cùng cơ chế quét độc lập để xử lý trường hợp test runner bị tắt đột ngột.
7. Thiết lập tiêu chí hoàn tất: kiểm thử đúng, rollback/dọn đúng thứ tự, xác minh không còn tài nguyên tính phí và có báo cáo kiểm chứng.

## 2. Vì sao kiểm thử tích hợp cần môi trường cô lập?

Xét ứng dụng Spring Boot nhận một PDF từ người dùng, đưa vào OSS, ghi metadata ở RDS và phát sự kiện cho một worker xử lý. Một unit test thường mock OSS và repository nên không thể xác minh toàn bộ những điều sau:

- Credentials của workload thực sự lấy được từ RAM role hoặc STS.
- SDK Java ký request bằng đúng endpoint, Region và phiên bản chữ ký.
- Bucket policy cho phép `PutObject` và `GetObject` trong prefix được cấp, đồng thời chặn đường dẫn ngoài phạm vi.
- Kết nối từ Pod ACK hoặc ECS tới RDS qua VPC/security group hoạt động.
- Transaction ghi metadata và việc phát message có cách xử lý khi một bước thất bại.
- Worker xử lý duplicate/retry mà không tạo record hoặc object trùng.
- Hoàn tất test có thực sự giải phóng object, queue subscription, database/test schema và resource phát sinh hay không.

Ngược lại, gọi trực tiếp hạ tầng production để “test nhanh” có thể gây ghi đè dữ liệu, phát thông báo thật, tốn ngân sách hoặc ngắt dịch vụ. **Sandbox** là vùng tài nguyên có danh tính, network, dữ liệu, hạn mức và trách nhiệm vận hành riêng. Cô lập chỉ bằng tên biến môi trường `TEST=true` là không đủ, vì SDK vẫn có thể dùng credential trỏ đến production.

### 2.1. Các mức độ kiểm thử nên phối hợp

| Mức kiểm thử | Phụ thuộc | Xác minh tốt nhất | Giới hạn |
|---|---|---|---|
| **Unit test** | Mockito/stub, không cần cloud | Luật nghiệp vụ, phân quyền, mapping lỗi, retry decision | Không kiểm tra hợp đồng SDK/network thật |
| **Contract test** | HTTP fake server/WireMock hoặc hợp đồng API được mô phỏng | Request/response, header, serialization, các mã lỗi | Stub có thể khác dịch vụ thật khi API thay đổi |
| **Local integration** | Testcontainers PostgreSQL/MySQL/Redis, Spring context | Repository, migration, transaction, cache, lifecycle local | Container không mô phỏng đầy đủ RDS, OSS, RAM, VPC |
| **Cloud sandbox integration** | Tài nguyên Alibaba Cloud riêng cho test | Credentials, RAM policy, endpoint, network, SDK, lỗi thực tế | Có chi phí, network latency, quota và rủi ro orphan |
| **End-to-end trong staging** | Toàn bộ hệ thống staging | Luồng người dùng, service-to-service, sự kiện bất đồng bộ | Khó định vị lỗi; dọn dữ liệu/tài nguyên phức tạp |

**Nguyên tắc:** test rẻ, nhanh và xác định nên chạy mỗi lần commit; test cloud thật chạy khi cần xác minh ranh giới tích hợp, theo lịch hoặc trước phát hành. Không dùng mọi lần gọi API cloud làm unit test. Cũng không khẳng định một trình giả lập S3 hoặc HTTP stub sẽ kiểm chứng chính xác chính sách RAM và chữ ký của **Alibaba Cloud OSS**.

## 3. Thiết kế ranh giới cô lập

Một môi trường thử nghiệm đáng tin cậy cần nhiều lớp:

| Ranh giới | Cách triển khai | Rủi ro nếu bỏ qua |
|---|---|---|
| **Tài khoản** | Tài khoản/subaccount hoặc phạm vi quản trị sandbox riêng | Nhầm quyền, truy cập tài nguyên production |
| **RAM/STS** | Role dành cho CI có policy tối thiểu, token có hạn, condition theo môi trường | Test có khả năng xóa hoặc đọc dữ liệu thật |
| **Network/VPC** | VPC, vSwitch, security group riêng; route/endpoint được duyệt | Test gọi nhầm database nội bộ/địa chỉ production |
| **Namespace/prefix** | `runId` duy nhất, OSS object prefix, namespace ACK, DB schema riêng | Các test chạy song song dẫm dữ liệu của nhau |
| **Dữ liệu** | Fixture giả lập, dữ liệu đã khử định danh, tên tenant test | Lộ thông tin khách hàng và vi phạm quy định lưu trữ |
| **Ngân sách/quotas** | Resource quota, instance size nhỏ, cảnh báo chi phí, TTL/lease | ECS/EIP/NAT/RDS tồn tại lâu và phát sinh phí |
| **Quan sát** | Tag, log, trace và ledger từng lần chạy | Không biết tài nguyên nào thuộc test nào |
| **Dọn dẹp** | Teardown tại chỗ và sweeper độc lập, xác minh sau xóa | Runner chết để lại tài nguyên bị tính tiền |

**Ưu tiên tài khoản Alibaba Cloud riêng cho sandbox** khi có thể. Trong cùng tài khoản, cần ít nhất tách project/resource group, VPC, identity, bucket, namespace và nguồn dữ liệu. Resource group hỗ trợ quản lý nhưng **không tự trở thành ranh giới an ninh**; IAM/RAM policy và network policy mới quyết định quyền thực.

### 3.1. Sơ đồ luồng từ CI đến cleanup

~~~mermaid
flowchart TD
    A["CI / Người chạy test"] --> B["Tạo runId + kiểm tra sandbox"]
    B --> C["Nhận STS / RAM role giới hạn quyền"]
    C --> D["Provision tài nguyên nền nếu cần"]
    D --> E["Ghi resource ledger"]
    E --> F["Chạy Java JUnit / Spring Boot integration tests"]
    F --> G["Tổng hợp kết quả test + trace + chi phí ước tính"]
    G --> H["Teardown theo thứ tự phụ thuộc"]
    H --> I["Xác minh tài nguyên đã mất / không còn tính phí"]
    I --> J{"Còn residual?"}
    J -- "Không" --> K["Kết thúc PASS/CLEAN"]
    J -- "Có" --> L["Báo residual + chạy sweeper có kiểm soát"]
    L --> I
    F -. "Runner bị kill / timeout" .-> M["TTL sweeper độc lập"]
    E -. "Ledger + tags" .-> M
    M --> H
~~~

Luồng này có hai đường dọn: **teardown khi kết thúc test** và **sweeper độc lập có lịch**. Chỉ dùng `finally` không đủ: process có thể bị kill, máy CI có thể mất điện, session bị hủy hoặc request xóa có thể thất bại giữa chừng.

## 4. Chọn tài nguyên nền dùng chung và tài nguyên tạo theo run

Không phải tài nguyên nào cũng nên tạo mới cho từng bài test. Thường nên phân tách:

- **Nền sandbox được quản lý lâu hơn:** tài khoản test, VPC cơ sở, security group kiểm soát, OSS bucket private, một RDS test instance nhỏ, monitoring/cảnh báo. Có owner và chi phí thường trực.
- **Tài nguyên theo test run:** object trong prefix riêng, database schema riêng, tenant giả lập, ECS instance/Function Compute test tạm thời, message group hoặc subscription riêng nếu test cần.
- **Tài nguyên theo test case:** object cụ thể, record DB, idempotency token, test message có unique key.

Ví dụ quy ước:

~~~text
Environment: sandbox-java-integration
Region:      cn-hangzhou
Run ID:      it-20261129-build172-8f4d
OSS bucket:  myapp-integration-sandbox
OSS keys:    integration-tests/it-20261129-build172-8f4d/<case>/<uuid>
DB schema:   it_20261129_172_8f4d
ACK NS:      it-build172-8f4d
ECS name:    it-build172-8f4d-demo
Tag owner:   learning-platform-java
Tag purpose: integration-test
Tag run-id:  it-20261129-build172-8f4d
Tag expires-at: 2026-11-29T09:00:00Z
~~~

Đây là **quy ước nội bộ minh họa**, không phải tên field chung mà mọi API Alibaba Cloud đều hỗ trợ. Một số tài nguyên không hỗ trợ tag/metadata giống nhau, nên cần kết hợp namespace/prefix với **resource ledger**.

### 4.1. Mã định danh và các rào chắn

`runId` phải đủ duy nhất giữa các lần chạy song song; có thể ghép build number với UUID. Chỉ cho phép ký tự hợp lệ với từng dịch vụ và giới hạn độ dài. Không dùng mỗi `test` hoặc `latest` vì test khác sẽ đè dữ liệu.

Một tài nguyên do test tạo cần có:

1. **Định danh cloud** được SDK trả về, ví dụ instanceId hoặc objectKey.
2. **Owner/runId** và mục đích thử nghiệm.
3. **Thời gian tạo/hết hạn** có định dạng rõ ràng.
4. **Quan hệ phụ thuộc** để biết thứ tự xóa.
5. **Tình trạng cleanup** (pending, requested, verified, failed) và lần retry gần nhất.

Không dựng cleanup kiểu “xóa mọi object có tên bắt đầu bằng `temp` trên tài khoản” hoặc “xóa tất cả ECS đang stopped”. Đây là dấu hiệu không đủ nhận diện chủ sở hữu.

## 5. Chuẩn bị sandbox Alibaba Cloud an toàn

### 5.1. Checklist trước khi chạy cloud test

1. Xác nhận account/resource group/Region/endpoint thuộc **sandbox được cho phép**, và runner có thể truy cập network phù hợp.
2. Kiểm tra cấu hình riêng, không reuse `application-prod.yml`, production JDBC URL hay credential quản trị.
3. Chọn bucket **private**; chỉ cho phép thao tác trên prefix `integration-tests/*`.
4. Dùng RAM role/STS của CI, secret manager hoặc identity provider đáng tin. Không hardcode AccessKey trong mã test/repository và không đưa token vào log.
5. Giới hạn ECS instance family, vCPU, số lượng instance; hạn chế public IP/EIP và NAT nếu bài test không cần.
6. Đặt ngưỡng thời gian chạy tối đa, ngân sách/alert và quy trình hủy chạy khi tài nguyên vượt hạn mức.
7. Có lối thoát cho trường hợp cleanup thất bại: người/nhóm chịu trách nhiệm, runId, tài nguyên còn lại và hướng đối soát.
8. Sử dụng dữ liệu giả lập; không sao chép bản đầy đủ dữ liệu production vào RDS/OSS thử nghiệm.

### 5.2. Ví dụ RAM policy cho phép thử OSS

Role tạo object trong **một prefix test cụ thể** cần các thao tác theo hợp đồng test. Ví dụ policy đơn giản cho bucket được xác định sẵn:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject",
        "oss:GetObject",
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:myapp-integration-sandbox/integration-tests/*"
      ]
    }
  ]
}
~~~

Policy minh họa không cấp phép `oss:ListBucket`, quản lý bucket, sửa ACL hay đọc prefix khác. Nếu test cần list, phải bổ sung action/resource và conditions phù hợp theo tài liệu OSS. Cũng cần đánh giá **bucket policy có Deny**, khóa KMS, versioning và chính sách tổ chức. RAM permissions **không thay thế** bước kiểm tra sandbox account/Region phía chương trình.

Không mở rộng quyền đến `oss:*` hoặc `*:*` chỉ để làm test chạy qua. Mỗi bài test nên được thiết kế đủ để chạy với quyền hẹp hơn; bài test xác minh quyền bị từ chối có thể cần **một identity khác** dành riêng cho negative test.

### 5.3. VPC và kết nối

Đối với RDS/Redis/ACK/ECS:

- Xác định runner chạy ngoài cloud, trên ECS trong VPC hay Pod ACK; chọn public/internal endpoint theo vị trí thực.
- Mở security group/whitelist **đúng nguồn kết nối**, tránh `0.0.0.0/0` cho DB test.
- Ràng buộc subnet/routing của sandbox; không peering sang production chỉ vì test bị timeout.
- Khi dùng private endpoint cho OSS, nhớ browser/mobile ngoài VPC không truy cập được private endpoint, nhưng test backend bên trong VPC có thể dùng.
- Network policy và secret/service account của ACK phải được xác minh riêng; namespace chỉ là lớp tổ chức, chưa bảo đảm cách ly network/permission.

## 6. Thiết kế bài test: xác định rõ dữ liệu và quyền sở hữu

Bài test tích hợp nên mô tả ít nhất:

| Thành phần | Nội dung ví dụ |
|---|---|
| **Given** | Có bucket sandbox private, RAM role với quyền tối thiểu, object key riêng theo run |
| **When** | Java SDK `putObject` rồi `getObject` |
| **Then** | Byte trả về đúng và metadata/chữ ký phù hợp |
| **Cleanup** | Xóa đúng objectKey vừa tạo, kiểm tra không còn object/version không mong muốn |
| **Failure modes** | Thiếu quyền, sai endpoint, network timeout, SDK trả lỗi 403/404/5xx |
| **Time limit** | Kết nối/đọc và test suite có timeout riêng |
| **Observation** | `runId`, operation, region, requestId/correlationId, elapsed time; không log secret |

Hãy tách **lỗi của hệ thống đang kiểm thử** khỏi **lỗi của hạ tầng test**. Ví dụ, nếu quá quota do các run trước chưa cleanup thì kết quả test phải nói rõ sandbox đang hỏng, không kết luận mã ứng dụng quản lý file có bug.

### 6.1. Data fixtures phải xác định được

Fixture nên do test tự tạo, không phụ thuộc một record “ngẫu nhiên có sẵn” trên sandbox. Ví dụ:

~~~json
{
  "tenantId": "tenant-it-8f4d",
  "objectKey": "integration-tests/it-20261129-build172-8f4d/report/report-a.pdf",
  "contentType": "application/pdf",
  "expectedChecksum": "fixture-sha256-in-test-code",
  "createdBy": "java-integration-suite",
  "purpose": "verify upload-read"
}
~~~

Trường checksum phía trên là chuỗi minh họa, không phải giá trị băm hợp lệ của một file thực. Trong code, tính checksum từ bytes fixture để xác minh chính xác nội dung tải về. Không dùng `ETag` như SHA-256 mặc định; ETag phụ thuộc kiểu upload và cách OSS lưu object, nhất là multipart upload.

## 7. Chuẩn bị dự án Java/Spring Boot và công cụ test

Một cách triển khai thông dụng:

| Thành phần | Mục đích | Ghi chú |
|---|---|---|
| JUnit Jupiter 5 | Test case và lifecycle hook | `@Test`, `@BeforeEach`, `@AfterEach`, `@Tag` |
| AssertJ/JUnit Assertions | Assert dữ liệu và lỗi | Chọn thư viện thống nhất |
| Spring Boot Test | Load application context, test repository/controller | Có thể mock cloud adapter ở local stage |
| Testcontainers | Khởi tạo PostgreSQL/MySQL/Redis giả lập self-hosted | Không mô phỏng RAM/OSS/RDS managed semantics |
| Mockito/WireMock | Stub SDK boundaries/HTTP failure | Nên dùng cho lỗi hiếm và luồng negative |
| OSS SDK for Java V1 | Integration thật với OSS | Ví dụ bên dưới dùng `com.aliyun.oss:aliyun-sdk-oss` |
| Docker/CI agent | Chạy containers và tests | Runner cần Docker cho Testcontainers |
| Observability | Log/trace/metrics và pipeline artifact | Không ghi raw credentials, signed URLs, connection strings nhạy cảm |

Ví dụ dependency Maven tối thiểu (version là **minh họa**, dự án cần đồng bộ BOM/phiên bản đã kiểm thử):

~~~xml
<dependencies>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.3</version>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.aliyun.oss</groupId>
    <artifactId>aliyun-sdk-oss</artifactId>
    <version>3.18.4</version>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Với dự án Spring Boot, thường để Spring Boot dependency management quản lý JUnit Jupiter; không cần tự gắn version nếu BOM đã có. Cấu hình Maven Surefire/Failsafe và quy tắc chọn `*Test`/`*IT` nên nhất quán để cloud integration test **không chạy vô tình** trong giai đoạn unit test. SDK V1 của OSS khác OSS SDK Java V2 và các Java OpenAPI SDK V2.0 cho ECS/RDS; không trộn API/ngoại lệ giữa những dòng thư viện đó.

## 8. Ví dụ kiểm thử tích hợp thật với OSS trong sandbox

### 8.1. Quyết định của ví dụ

- Dùng **bucket sandbox đã được tạo và quản lý riêng**; test **không** tạo/xóa bucket.
- Object đặt dưới `integration-tests/<runId>/<uuid>/`; mỗi case có prefix duy nhất.
- Danh sách object cần xóa được đăng ký **trước khi PUT**. Nếu SDK timeout sau khi OSS đã lưu object, cleanup vẫn biết key phải xóa.
- Dùng OSS Signature V4 của Java SDK V1.
- Chỉ chạy khi biến `ALI_OSS_IT_ENABLED=true`; nếu không, JUnit bỏ qua class.
- Trước khi chạy phải truyền endpoint, region, bucket và credentials **của sandbox**.
- Test so sánh nội dung bytes sau upload/download; `@AfterEach` cố gắng xóa mọi key đã đăng ký và đóng OSS client.
- Không chạy `deleteBucket` hoặc list/xóa toàn bộ bucket.
- Đây là ví dụ test với **object không bật versioning** và không dùng multipart; phiên bản object và multipart cần cleanup riêng.

### 8.2. Cấu hình môi trường

~~~text
ALI_OSS_IT_ENABLED=true
ALI_OSS_TEST_REGION=cn-hangzhou
ALI_OSS_TEST_ENDPOINT=https://oss-cn-hangzhou.aliyuncs.com
ALI_OSS_TEST_BUCKET=myapp-integration-sandbox
ALI_TEST_RUN_ID=build172-8f4d

# Nếu dùng provider biến môi trường của OSS SDK V1 cho local demo:
OSS_ACCESS_KEY_ID=<sandbox-temporary-access-key-id>
OSS_ACCESS_KEY_SECRET=<sandbox-temporary-access-key-secret>
OSS_SESSION_TOKEN=<sandbox-sts-session-token-if-used>
~~~

Các biến chứa secret chỉ có mặt trong secret store hoặc môi trường runtime, **không được commit**. Với STS/RAM role trên CI, hãy cấu hình provider đúng theo loại identity và tài liệu của SDK đang dùng; không mặc định mọi dòng SDK đọc cùng tên biến và tự refresh token. Thời hạn STS phải dài đủ cho thời gian test, nhưng không kéo dài quá mức cần thiết.

### 8.3. JUnit 5 test minh họa

~~~java
package example.integration;

import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.comm.SignVersion;
import com.aliyun.oss.model.OSSObject;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

@Tag("cloud-integration")
@EnabledIfEnvironmentVariable(
        named = "ALI_OSS_IT_ENABLED", matches = "true")
class OssSandboxIT {

    private OSS oss;
    private String bucket;
    private String prefix;

    // Danh sách KEY do test run tạo, KHÔNG list toàn bucket để xóa.
    private final List<String> createdKeys = new ArrayList<>();

    @BeforeEach
    void setUp() {
        String region = required("ALI_OSS_TEST_REGION");
        String endpoint = required("ALI_OSS_TEST_ENDPOINT");
        bucket = required("ALI_OSS_TEST_BUCKET");

        // Gate bổ sung: không thể chỉ dựa vào cờ ENABLED.
        if (!bucket.endsWith("-sandbox")) {
            throw new IllegalStateException(
                    "Bucket name chưa được chấp thuận cho sandbox");
        }

        String runId = required("ALI_TEST_RUN_ID")
                .replaceAll("[^A-Za-z0-9_-]", "-");

        prefix = "integration-tests/"
                + runId + "/" + UUID.randomUUID() + "/";

        ClientBuilderConfiguration configuration =
                new ClientBuilderConfiguration();
        configuration.setSignatureVersion(SignVersion.V4);

        oss = OSSClientBuilder.create()
                .endpoint(endpoint)
                .region(region)
                .credentialsProvider(
                        CredentialsProviderFactory
                                .newEnvironmentVariableCredentialsProvider())
                .clientConfiguration(configuration)
                .build();
    }

    @Test
    void uploadThenDownloadPreservesBytes() throws Exception {
        String key = prefix + "hello.txt";

        // Đăng ký TRƯỚC khi PUT: timeout vẫn có thể đã tạo object.
        createdKeys.add(key);

        byte[] expected =
                "Integration test on Alibaba Cloud OSS!"
                        .getBytes(StandardCharsets.UTF_8);

        oss.putObject(
                bucket, key, new ByteArrayInputStream(expected));

        OSSObject downloaded = oss.getObject(bucket, key);
        try (InputStream in = downloaded.getObjectContent()) {
            byte[] actual = in.readAllBytes();
            assertArrayEquals(expected, actual);
        }
    }

    @AfterEach
    void deleteOwnedObjectsAndCloseClient() {
        RuntimeException cleanupProblem = null;

        try {
            if (oss != null) {
                for (String key : createdKeys) {
                    try {
                        oss.deleteObject(bucket, key);
                    } catch (Exception ex) {
                        if (cleanupProblem == null) {
                            cleanupProblem = new IllegalStateException(
                                    "Không xóa được object test: " + key, ex);
                        } else {
                            cleanupProblem.addSuppressed(ex);
                        }
                    }
                }
            }
        } finally {
            createdKeys.clear();
            if (oss != null) {
                oss.shutdown();
                oss = null;
            }
        }

        if (cleanupProblem != null) {
            throw cleanupProblem; // CI phải thấy cleanup FAIL.
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing sandbox configuration: " + key);
        }
        return value.trim();
    }
}
~~~

**Các giả định cần lưu ý:**

- Tên bucket hậu tố `-sandbox` trong code là **guard minh họa**, không phải bằng chứng tuyệt đối rằng account thực sự là sandbox. Cần xác minh **account ID/resource group/STS role** qua cơ chế cấu hình tin cậy của pipeline hoặc API xác thực đã định trước; không chỉ tin tên bucket.
- Đoạn mã thử **single-part object** không bật bucket versioning. Nếu có versioning, `deleteObject` có thể tạo delete marker thay vì xóa mọi phiên bản; cần một bộ cleanup chuyên cho `versionId` và quyền thích hợp.
- Nếu test upload multipart, có thể còn **incomplete multipart uploads**; cần API abort multipart upload và lifecycle rule phù hợp.
- `@AfterEach` chỉ chạy nếu test framework có thể thực thi teardown. Khi runner bị kill mất kết nối, chỉ một sweeper độc lập và ledger bền vững mới thu hồi được orphan.
- `oss.shutdown()` đóng client; trong ứng dụng Spring Boot production nên dùng bean singleton có vòng đời do Spring quản lý. Không xóa bucket test nền trong teardown.
- Đoạn code chủ yếu kiểm chứng đường đi upload/download và cleanup; để kiểm chứng negative test 403 hoặc lỗi network cần test riêng, tránh cố ý làm mất kết nối production.

### 8.4. Vì sao đăng ký resource trước khi tạo?

Một lời gọi `putObject` có thể timeout ở phía Java sau khi server đã nhận request. Nếu test chỉ thêm key vào danh sách sau khi nhận response thành công, object **có thể đã tồn tại nhưng không có trong danh sách cleanup**. Đăng ký trước giúp tối ưu khả năng dọn đúng tài nguyên.

Tương tự với ECS `RunInstances`, lệnh tạo database hoặc Function Compute deployment: nên ghi **intent** vào ledger trước, sử dụng client token/idempotency token khi API hỗ trợ, rồi cập nhật ID thực tế sau khi nhận response. Nếu mất response, cần đối soát bằng token/tag hoặc truy vấn tài nguyên theo phạm vi test trước khi thử tạo lại.

## 9. Kiểm thử Spring Boot và database bằng Testcontainers

Không nhất thiết phải tạo RDS instance mới cho từng commit. Ở tầng repository/transaction, có thể dùng PostgreSQL/MySQL Testcontainers để chạy cùng database engine/version tương thích với ứng dụng. Ví dụ sau dùng Spring Boot 3.1+ và Testcontainers cho PostgreSQL:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@Testcontainers
class DatabaseLocalIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    javax.sql.DataSource dataSource;

    @Test
    void canConnectAndApplyMigrations() throws Exception {
        try (var connection = dataSource.getConnection()) {
            assertTrue(connection.isValid(3));
        }
        // Dự án thực cần assert schema/migration và nghiệp vụ repository.
    }
}
~~~

Cần khai báo `spring-boot-testcontainers`, `testcontainers`/`testcontainers-junit-jupiter`, JDBC driver và migration tools theo cấu hình ứng dụng. Đây là ví dụ **test local**, không kiểm chứng endpoint riêng, bảo mật mạng, HA, failover hay backup của **Alibaba Cloud RDS**.

Để kiểm thử RDS thật trong sandbox:

- Dùng **instance RDS dành riêng cho test** với schema/database/test user riêng theo run.
- Chạy migration trong schema đó, thêm fixture giả, xác minh kết nối TLS/timeout, query, transaction, isolation và rollback/compensation.
- Xóa schema/database do run tạo sau khi các worker đã ngừng kết nối, rồi xác minh không còn object phụ thuộc.
- Không dựa hoàn toàn vào `@Transactional` rollback khi luồng có commit ở thread/connection khác, transaction event listener, queue consumer hoặc job bất đồng bộ.
- Nếu cần test provisioning RDS, thực hiện trong một suite đặc biệt với budget/quota và cleanup toàn bộ instance **sau** khi xóa tài nguyên phụ thuộc.

### 9.1. Chiến lược dữ liệu trong RDS

| Cách cô lập | Lợi ích | Rủi ro/điều kiện |
|---|---|---|
| Transaction rollback từng test | Nhanh, ít cleanup | Không bao phủ nhiều connection/process hoặc external side effects |
| Schema riêng theo run | Các run song song ít xung đột | Phải dọn schema và các connection/job đang dùng |
| Database riêng trong một RDS test instance | Cô lập rõ hơn | Cần quản lý user/grants và dọn DB |
| RDS instance riêng theo suite | Kiểm chứng provisioning/configuration | Chi phí cao, tạo/xóa chậm, có thể phát sinh resource phụ |
| Snapshot/restore fixture | Khởi tạo dữ liệu nhất quán | Tốn thời gian và phí lưu trữ; chú ý dữ liệu nhạy cảm |

Trong mọi trường hợp, **không chạy `DROP DATABASE` hoặc lệnh xóa diện rộng chỉ vì biến môi trường nói là test**. Cần khớp identity, account, tên database có runId, allowlist và quyền giới hạn.

## 10. Tích hợp sự kiện, cache và xử lý bất đồng bộ

Khi luồng có Redis/Tair, RocketMQ, EventBridge, Function Compute hoặc webhook, một test thành công có thể để lại message, cache key, subscription hoặc trigger. Test cũng có thể bị nhiễu bởi message từ run trước.

### 10.1. Cô lập ID và tiêu chí kết thúc

- Gắn `runId` vào `correlationId`, message key, idempotency key hoặc payload nghiệp vụ.
- Nếu có consumer group riêng, tạo group theo run; đừng dùng group production.
- Dùng topic/queue thử nghiệm đã được cấp trước; xem tài liệu của từng sản phẩm để quyết định có cần tạo group/consumer/subscription riêng hay không.
- Kiểm tra **kết quả cuối cùng** bằng polling có deadline thay vì `Thread.sleep` cố định; xử lý eventual consistency.
- Khẳng định *idempotency* bằng cách gửi lại cùng event id trong test và xác minh chỉ sinh một kết quả nghiệp vụ.
- Sau test, vô hiệu hóa publisher/trigger, đợi consumer xử lý xong, xóa subscription/group/queue riêng và dọn kết quả phụ như object, DB records, cache keys.

Ví dụ polling ở tầng test:

~~~java
long deadline = System.nanoTime()
        + java.util.concurrent.TimeUnit.SECONDS.toNanos(30);

boolean completed = false;
while (System.nanoTime() < deadline) {
    if (repository.hasProcessedEvent(testEventId)) {
        completed = true;
        break;
    }
    Thread.sleep(250);
}

org.junit.jupiter.api.Assertions.assertTrue(
        completed, "Event processing chưa hoàn tất trong 30 giây");
~~~

Đây là minh họa với repository của ứng dụng; test cần chọn polling interval và timeout theo SLO thực. Một lần nhận message thành công không có nghĩa mọi side effect đã hoàn tất. Khi test về retry, duplicate hoặc dead-letter queue, phải xác minh các tác vụ đã được xử lý và dọn đúng namespace sau test.

### 10.2. Tránh side effect ra ngoài sandbox

Cần đặc biệt kiểm soát:

- Email/SMS/notification/webhook gửi cho người thật.
- Payment hoặc dịch vụ ngoài có phí.
- EventBridge rule/Function Compute trigger có khả năng gọi endpoint production.
- Endpoint callback trong cấu hình test chứa domain production.
- Cache key prefix giống production hoặc dùng Redis/Tair cluster chung.

Sử dụng sink giả lập/email sandbox, endpoint test, policy hạn chế egress khi phù hợp. Một message test mang `isTest=true` vẫn có thể gây tác dụng thật nếu consumer không tôn trọng flag; **giới hạn bằng hạ tầng và quyền** an toàn hơn dựa hoàn toàn vào flag nghiệp vụ.

## 11. Tài nguyên tạo tạm trên ECS, ACK và network

Bài test tạo hạ tầng khác với bài test chỉ thao tác dữ liệu. Khi tạo ECS, VPC/vSwitch, security group, EIP, SLB/ALB, ACK namespace, disk, snapshot hoặc RDS, hãy coi chúng là một **đồ thị phụ thuộc**.

~~~mermaid
flowchart LR
    VPC["VPC / vSwitch (sandbox)"] --> SG["Security group"]
    SG --> ECS["ECS instance thử nghiệm"]
    ECS --> DISK["Data disk / snapshot tùy cấu hình"]
    ECS --> EIP["EIP / public IP tùy cấu hình"]
    ACK["ACK cluster sandbox"] --> NS["Namespace theo run"]
    NS --> POD["Workloads/Jobs"]
    NS --> LB["LoadBalancer Service / ALB tài nguyên phụ"]
    RDS["RDS sandbox"] --> SCHEMA["Database/schema theo run"]
    OSS["OSS bucket sandbox"] --> PREFIX["Object prefix theo run"]
~~~

Sơ đồ thể hiện quan hệ phụ thuộc theo ví dụ, **không** phải tất cả quan hệ sở hữu/xóa của Alibaba Cloud. Nếu test tạo resource có dependencies, thường phải dọn **child trước, parent sau** và chờ trạng thái giải phóng thực sự.

| Tài nguyên | Tên định danh theo run | Cleanup đúng phạm vi | Cạm bẫy |
|---|---|---|---|
| OSS object | Prefix + UUID | Xóa key/versions do run tạo; abort multipart nếu có | Versioning/delete marker; lifecycle rule không xóa tức thì |
| RDS schema/DB | `it_<runId>` | Dừng kết nối/job, xóa đúng schema/DB | Transaction ngoài test, user/grant còn lại |
| ECS instance | Tag/runId + instanceId | Release instance sau khi workload kết thúc | **Stop không đồng nghĩa release**; disks/EIP/snapshot còn phí |
| EIP/NAT/LB | ID + tag run | Unbind, release đúng thứ tự | Tài nguyên mạng có thể tồn tại ngoài vòng đời ECS |
| ACK namespace | Namespace + label | Delete workload/service/PVC tùy storage policy rồi namespace | Cloud LoadBalancer/PV có thể tồn tại; finalizer kẹt |
| Function Compute | Service/function/alias riêng | Tắt trigger rồi xóa resources test | Triggers vẫn có thể phát sự kiện nếu chưa dọn |
| RocketMQ/EventBridge | Consumer/subscription/rule riêng | Tắt producer/trigger, chờ consumer, xóa riêng | Message tồn đọng và retry sau khi test kết thúc |
| Log/monitoring | Resource/tag run | Retention ngắn và giới hạn ingestion | Log/trace vẫn tính phí sau khi compute đã xóa |

Với ECS, thao tác stop khác với release. Với managed instance hay tài nguyên có deletion protection, phải hiểu rõ trạng thái và API xóa thực tế. **Không tắt deletion protection của tài nguyên ngoài run** để ép test cleanup chạy qua. Đối với ACK cluster nền, test thường tạo namespace/workloads riêng và **không xóa cluster** ở cuối mỗi run.

## 12. Resource ledger: ghi lại cái gì phải được dọn

`@AfterEach` xử lý tốt một object nhưng chưa đủ cho một workflow nhiều tài nguyên. Resource ledger có thể lưu trong database test control plane, object store riêng hoặc artifact/metadata service của CI với chính sách tồn tại và truy cập phù hợp.

Ví dụ một record manifest:

~~~json
{
  "runId": "it-20261129-build172-8f4d",
  "environment": "sandbox-java-integration",
  "accountAlias": "sandbox-account",
  "region": "cn-hangzhou",
  "startedAt": "2026-11-29T08:00:00Z",
  "expiresAt": "2026-11-29T10:00:00Z",
  "status": "TEARDOWN_PENDING",
  "resources": [
    {
      "type": "OSS_OBJECT",
      "resourceId": "myapp-integration-sandbox/integration-tests/it-20261129-build172-8f4d/report-a.pdf",
      "createdByRun": true,
      "cleanupState": "PENDING"
    },
    {
      "type": "ECS_INSTANCE",
      "resourceId": "i-example-only-abc123",
      "createdByRun": true,
      "cleanupState": "PENDING"
    }
  ]
}
~~~

Đây là schema **nội bộ gợi ý**, không phải JSON API chính thức của Alibaba Cloud. ID `i-example-only-abc123` là dữ liệu minh họa.

**Nguyên tắc then chốt:** ghi **ý định tạo tài nguyên** và runId trước khi gọi API, cập nhật resourceId sau response. Nếu request mất response, cần có cách đối soát bằng idempotency token, tag, prefix và thời điểm. Đồng bộ ledger với các thao tác của nhiều worker; đừng để hai process cùng xóa hoặc cùng “đánh dấu đã xóa” mà không kiểm tra trạng thái.

### 12.1. Vòng đời cleanup

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> CREATED
    PLANNED --> UNCERTAIN: Timeout sau create
    UNCERTAIN --> CREATED: Đối soát thấy resource
    UNCERTAIN --> VERIFIED_GONE: Đối soát không thấy resource
    CREATED --> DELETE_REQUESTED
    DELETE_REQUESTED --> VERIFYING
    VERIFYING --> VERIFIED_GONE: API báo không còn tài nguyên
    VERIFYING --> RETRYABLE_FAILURE: Vẫn tồn tại / tạm lỗi
    RETRYABLE_FAILURE --> DELETE_REQUESTED: Backoff trong giới hạn
    RETRYABLE_FAILURE --> NEEDS_OPERATOR: Hết attempts / permission
    VERIFIED_GONE --> [*]
    NEEDS_OPERATOR --> [*]
~~~

Điều quan trọng là tách `DELETE_REQUESTED` khỏi `VERIFIED_GONE`. API xóa ECS/RDS/ACK resource có thể trả thành công khi quá trình xóa **mới được chấp nhận**; phải poll trạng thái phù hợp với loại tài nguyên cho tới khi biến mất, đạt terminal state hoặc hết deadline.

## 13. Thuật toán cleanup an toàn và có thể chạy lại

Một cleanup đáng tin phải **idempotent**, có thể chạy lại sau crash và không vượt quyền sở hữu. Quy trình đề xuất:

1. **Chốt run:** không cho test worker tạo tài nguyên mới trong run đã kết thúc hoặc hết lease. Tắt publishers, triggers và background jobs trước.
2. **Tải ledger + kiểm chứng sandbox:** xác định account/Region/resource group, owner/runId, các resource được ghi nhận; từ chối thao tác nếu lệch.
3. **Đối soát:** tìm resource thực tế bằng ID đã ghi, bằng tag/prefix có giới hạn nếu trước đó timeout; không scan rồi xóa rộng tài khoản.
4. **Sắp xếp thứ tự xóa:** child trước parent, phụ thuộc dịch vụ. Ví dụ giải phóng load balancer/PV của namespace trước khi hạ VPC sandbox do suite tạo.
5. **Gọi delete một cách lặp lại an toàn:** xử lý trường hợp “đã không tồn tại” là kết quả đạt được; với throttling hoặc 5xx, backoff có jitter và attempts giới hạn.
6. **Chờ xóa hoàn tất:** poll API mô tả trạng thái với deadline, phân biệt resource còn xóa dở và lỗi thực.
7. **Ghi kết quả:** `VERIFIED_GONE`, `RETRYABLE_FAILURE`, `NEEDS_OPERATOR`, số lần gọi và message đã lọc secret.
8. **Báo residual:** CI fail hoặc cảnh báo nếu còn tài nguyên tính phí. Không tự ghi `CLEAN` khi chưa xác minh.
9. **Giữ ledger/log cleanup** đủ lâu để audit, kể cả sau khi tài nguyên đã bị xóa.

### 13.1. Pseudocode của sweeper

~~~text
function sweep(expiredRuns):
    for run in expiredRuns:
        if run.environment != ALLOWLISTED_SANDBOX:
            report_blocked(run, "wrong environment")
            continue

        if run.owner != EXPECTED_TEST_OWNER:
            report_blocked(run, "wrong owner")
            continue

        if not verifyAccountAndRegion(run):
            report_blocked(run, "account/region mismatch")
            continue

        stopBackgroundWritersAndTriggers(run)

        for resource in reverseDependencyOrder(run.resources):
            if not matchesExplicitOwnedIdOrPrefix(resource, run):
                report_blocked(resource, "ownership uncertain")
                continue

            if resource.protected or resource.sharedBaseline:
                report_blocked(resource, "protected/shared")
                continue

            deleteWithBoundedRetryAndBackoff(resource)
            verifyDeletionWithDeadline(resource)
            persistCleanupState(resource)

        reportResiduals(run)
~~~

Sweeper trên chỉ là **mô hình thuật toán**, chưa phải script có thể gọi API. Khi triển khai thực tế, dùng API/SDK của từng dịch vụ (ECS, OSS, RDS, SLB, Function Compute...), xác thực đúng account và mapping trạng thái xóa từng resource type.

### 13.2. Hai tầng cleanup là bắt buộc

| Tầng | Kích hoạt | Ưu điểm | Không giải quyết được |
|---|---|---|---|
| Teardown trong JUnit/CI | Sau test (kể cả assertion fail thông thường) | Có ngữ cảnh và danh sách object chính xác | Runner bị kill, mất mạng, crash, credential hết hạn |
| TTL sweeper độc lập | Lịch định kỳ theo ledger/lease | Thu hồi orphan và xử lý retry | Không thể suy ra chính xác quyền sở hữu nếu ledger/tag không tồn tại |

Vì vậy, **thời gian hết hạn** trong tag/ledger là cơ sở cho sweeper, còn **lifecycle rule** của OSS là lớp phòng vệ bổ sung. Lifecycle rules có thể xóa object sau một số ngày theo prefix/tags tùy khả năng sản phẩm, nhưng thường không đáp ứng nhu cầu dọn ngay, và có thể cần quy tắc riêng cho noncurrent versions và incomplete multipart upload.

## 14. Thứ tự cleanup khi workflow có nhiều dịch vụ

Giả sử test thực hiện:

1. Upload report vào OSS.
2. Tạo metadata record trong RDS.
3. Publish event sang RocketMQ/EventBridge.
4. Trigger Function Compute hoặc ACK worker.
5. Worker tạo thumbnail vào OSS.
6. Trả trạng thái `COMPLETED`.

Khi kết thúc, không thể xóa report trước khi worker dừng: worker có thể tiếp tục đọc hoặc ghi lại object sau khi cleanup đã chạy.

Thứ tự mẫu:

~~~mermaid
flowchart TD
    A["Ngừng API tạo việc và producer test"] --> B["Disable trigger / consumer / cron"]
    B --> C["Đợi in-flight jobs kết thúc hoặc timeout"]
    C --> D["Thu hồi tài nguyên con: thumbnails, temp objects, cache keys"]
    D --> E["Xóa metadata test và bản ghi event/outbox"]
    E --> F["Xóa object gốc / versions / multipart"]
    F --> G["Xóa group/namespace/function test khi an toàn"]
    G --> H["Xác minh DB/OSS/queue/network không còn residual"]
    H --> I["Đóng ledger + báo cost"]
~~~

Đây là thứ tự **theo một workflow giả định**, có thể điều chỉnh khi nghiệp vụ sở hữu dữ liệu khác. Trong kiến trúc event-driven, đôi khi cần xóa metadata **sau** object để tránh consumer tái tạo dữ liệu; phải dựa trên side effects thật và ngăn producer/consumer trước tiên.

Không được “cleanup thành công” chỉ vì không còn record DB. OSS object, log stream, event subscription, ECS instance, EIP, snapshots và RDS temporary database có vòng đời riêng.

## 15. Kiểm thử failure path của chính quy trình dọn

Một hệ thống cleanup chỉ thử theo luồng thành công rất dễ tạo orphan khi chạy thật. Tối thiểu hãy kiểm tra:

| Tình huống cố ý mô phỏng | Điều cần chứng minh |
|---|---|
| Unit test assertion fail giữa chừng | `@AfterEach` vẫn được gọi và xóa object đã đăng ký |
| PUT OSS timeout sau khi server lưu object | Ledger đã có key trước PUT; cleanup vẫn tìm/xóa được |
| Delete OSS trả throttling/5xx | Retry có giới hạn, ghi nhận attempts và trạng thái cuối |
| Resource đã bị xóa bởi một worker khác | Cleanup lặp lại được; không coi “not found” là lỗi nghiêm trọng |
| Một resource bị 403 trong lúc xóa | Không nuốt lỗi; residual cần hỗ trợ quyền hoặc nhân sự |
| Runner bị kill trước teardown | TTL sweeper tìm run quá hạn và tiếp tục cleanup |
| Mất kết nối trong lúc release ECS | Đối soát instanceId và trạng thái, tránh tạo/xóa mù quáng |
| ACK namespace còn finalizer/PV/LB | Báo tài nguyên phụ còn tồn tại, không đánh dấu CLEAN |
| OSS versioning bật | Kiểm thử delete marker, noncurrent versions và quyền xóa phiên bản |
| Multipart upload bị bỏ dở | Abort multipart hoặc lifecycle cho incomplete multipart |
| Hai CI runs chạy song song | Prefix/runId độc lập; cleanup run A không chạm dữ liệu run B |
| Sai account/Region do config | Gate chặn trước mọi thao tác tạo/xóa; báo lỗi cấu hình |
| Job chạy quá ngân sách/thời gian | Scheduler ngắt phù hợp; cleanup vẫn thực thi qua đường độc lập |
| Test gửi duplicate event | Chỉ có một kết quả nghiệp vụ hoặc hành vi idempotent đã định nghĩa |

**Lưu ý về timeout:** Không nên dùng test failure injection có thể ảnh hưởng mạng production hoặc tạo chi phí lớn. Với những lỗi khó tái hiện, dùng fake adapter/WireMock để kiểm thử retry logic và dùng một số cloud integration test có kiểm soát để xác minh thực.

## 16. Tổ chức CI/CD nhiều tầng

Một pipeline gợi ý:

~~~mermaid
flowchart LR
    A["Commit/PR"] --> B["Unit + contract tests"]
    B --> C["Local integration: Testcontainers"]
    C --> D{"Merge / Release / Lịch?"}
    D -- "Có" --> E["Cloud sandbox IT"]
    D -- "Không" --> J["Kết quả kiểm tra nhanh"]
    E --> F["Thu log + test report"]
    F --> G["Teardown + verify"]
    G --> H{"Residual = 0?"}
    H -- "Có" --> I["Kết quả kiểm thử đã xác minh"]
    H -- "Không" --> K["Block / alert + sweeper"]
~~~

Các biến trong pipeline nên tách theo nhóm:

| Nhóm | Ví dụ | Nguồn |
|---|---|---|
| Gate | `ALI_OSS_IT_ENABLED`, `CI_ENV=sandbox` | CI configuration đã bảo vệ |
| Identity | Workload role/STS/OIDC integration | Identity của CI, không dùng secret trong repo |
| Location | `ALI_OSS_TEST_REGION`, `ALI_OSS_TEST_ENDPOINT` | Cấu hình sandbox đã duyệt |
| Resource | `ALI_OSS_TEST_BUCKET`, `ALI_TEST_RUN_ID` | Inventory sandbox và ID run |
| Limits | `MAX_TEST_MINUTES`, `MAX_ECS_INSTANCES` | Quota/cost policy |
| Tracing | `CI_BUILD_ID`, `CORRELATION_ID` | Pipeline metadata |
| Cleanup | `RESOURCE_LEDGER_URI`, `LEASE_EXPIRES_AT` | Hệ thống quản lý test run |

Không cho runner public/PR không tin cậy nhận credential cloud có quyền ghi/xóa. Cloud IT có thể là job được phê duyệt riêng, dùng branch/repository có trust boundary phù hợp và các guard tại phía sandbox. Một tài khoản chỉ có test data vẫn cần chống bị lạm dụng tính phí.

### 16.1. Test report phải cho biết điều gì?

Ví dụ minh họa:

~~~text
Suite: AlibabaCloudJavaIntegration
Run: it-20261129-build172-8f4d
Account: sandbox-account (alias)
Region: cn-hangzhou
Tests: 18 pass / 1 fail / 1 skipped
Cloud resources created: 7
Cloud resources deletion requested: 7
Cloud resources verified gone: 6
Residual: 1 (EIP eip-example, cleanup status=NEEDS_OPERATOR)
Exit: FAILED_CLEANUP
Evidence: JUnit XML + sanitized trace + resource ledger
~~~

Kết quả này **không được báo thành công** chỉ vì 18 test đã pass. Teardown là một phần của chất lượng tích hợp và chi phí vận hành, nên residual phải hiển thị ở CI/dashboard.

Một suite có thể dùng hai trạng thái riêng: `TEST_RESULT` và `CLEANUP_RESULT`. Chỉ khi cả hai đúng mới tuyên bố `PASS_CLEAN`; nếu test fail nhưng cleanup clean thì giữ đúng `FAIL_CLEAN`, giúp điều tra mà không để lại nợ tài nguyên.

## 17. Observability, chi phí và trách nhiệm vận hành

### 17.1. Log và trace

Mỗi lời gọi cloud quan trọng nên có `runId`, `testCase`, `operation`, `product`, `region`, `resourceId` (khi an toàn), HTTP status/service error code/RequestId nếu nhận được, latency và retry count. Với thao tác tạo/xóa, ghi thêm trạng thái `PLANNED`, `CREATED`, `DELETE_REQUESTED`, `VERIFIED_GONE`.

Không đưa AccessKey, STS token, presigned URL, credential header, nội dung dữ liệu thử nghiệm nhạy cảm hay connection string có password vào log. Với metric tổng hợp, tránh gắn `runId` và `resourceId` có cardinality cao thành labels trừ khi hệ thống observability được thiết kế cho số lượng series đó; có thể dùng trace/log để tra cứu từng run.

### 17.2. Chi phí không tự bằng 0 khi test dừng

Một số nguồn phí cần theo dõi:

- **ECS/RDS/ACK:** compute, storage, cluster/node, reserved resources hoặc instance tối thiểu.
- **OSS:** dung lượng còn lại, request PUT/GET/LIST, truyền dữ liệu ra Internet, noncurrent versions, incomplete multipart.
- **VPC/network:** EIP, NAT Gateway, ALB/SLB, data transfer; stop ECS chưa chắc giải phóng các tài nguyên này.
- **Event/logging:** RocketMQ/Message Queue, Function Compute invocation, EventBridge rules, SLS/logging/CloudMonitor phát sinh dung lượng/lượt gọi.
- **Backup/snapshot:** dữ liệu và snapshot có thể tiếp tục tồn tại sau khi xóa instance gốc.

Dùng budget alert, quota và tự động quét resource quá hạn. **Cảnh báo ngân sách không phải cơ chế chặn phí tức thì**. Khi bài test tạo instance tính phí theo giờ hoặc có thời gian provisioning lâu, xem xét chạy theo lịch thay vì mỗi commit.

### 17.3. Mức ưu tiên xử lý residual

| Mức | Ví dụ | Xử lý |
|---|---|---|
| P0 | Resource test có quyền truy cập production hoặc lộ credential | Chặn test, cô lập identity/network, xử lý sự cố |
| P1 | ECS/EIP/RDS/ALB tính phí còn tồn tại sau deadline | Báo ngay owner, dùng quy trình delete có kiểm soát |
| P2 | OSS object/DB schema/message tồn đọng nhưng không nhạy cảm | Sweeper với TTL và báo nếu cleanup lặp lỗi |
| P3 | Log/trace/metadata hết hạn retention | Điều chỉnh vòng đời, kiểm tra chi phí |

Không xóa thủ công theo phán đoán mơ hồ khi chỉ có ID giống tên test. Cần đối chiếu account, runId, tag/prefix, dependency và quyền sở hữu trước.

## 18. Bài thực hành hoàn chỉnh

**Bối cảnh:** nhóm Java đang xây chức năng tạo hóa đơn và tải PDF qua OSS, lưu metadata trong RDS, phát message tới worker để tạo thumbnail. Nhóm muốn test từ CI mà không gây ảnh hưởng đến khách hàng.

### Nhiệm vụ A — Tạo môi trường an toàn

1. Chọn sandbox account/Region, một private OSS bucket và cơ chế credential có quyền tối thiểu chỉ cho `integration-tests/*`.
2. Xác định test data, quyền RAM, đường mạng, deadline, quota và người chịu trách nhiệm dọn.
3. Đặt quy tắc `runId`, tên tenant giả và prefix cho object, schema DB, message key.
4. Tạo ledger cho các resource theo run và thiết lập TTL sweeper độc lập.

### Nhiệm vụ B — Kiểm thử tích hợp Java

1. Viết JUnit 5 test dùng OSS SDK upload file text nhỏ, tải lại, so sánh byte và cleanup bằng `@AfterEach`.
2. Viết Spring Boot/Testcontainers test khởi chạy PostgreSQL và thực hiện một transaction repository.
3. Thêm cloud integration test vào staging để xác minh đường kết nối RDS thật, RAM role và endpoint nội bộ.
4. Mô phỏng một event có cùng id gửi hai lần và xác minh worker xử lý idempotent.
5. Thực hiện negative test: credentials thiếu quyền đọc object, tên bucket sai, file không tồn tại, object key ngoài prefix đã cấp.

### Nhiệm vụ C — Cố tình phá luồng kiểm thử

1. Cho test fail sau khi upload thành công để quan sát cleanup.
2. Mô phỏng timeout của lệnh tạo resource qua fake adapter; chứng minh intent/ledger đã được ghi trước.
3. Cố tình làm cleanup nhận lỗi 403 giả lập; kiểm tra CI báo `FAILED_CLEANUP`, không nuốt lỗi.
4. Dừng test runner thử nghiệm có kiểm soát; xác minh sweeper xử lý run hết hạn.
5. Đo request/egress và xác minh không có object, DB schema, queue/consumer group hoặc compute resource của run còn tồn tại ngoài TTL.

**Tiêu chí đạt:** test suite có bằng chứng JUnit và trace, không dùng quyền production, không lộ secret, không có cross-run cleanup, resource ledger khớp thực tế, mọi resource tính phí được release hoặc có residual rõ ràng để xử lý. Test pass mà cleanup fail **chưa đạt**.

## 19. Những sai lầm thường gặp

1. **Chỉ đổi endpoint bằng biến môi trường rồi gọi đó là sandbox.** Credential, RAM, VPC và dữ liệu vẫn có thể trỏ production.
2. **Tạo tài nguyên mới trong mỗi test nhưng không đặt thời hạn/xóa.** Orphan tăng theo số build và sinh phí.
3. **Xóa theo tên chung `test-*`.** Dễ đụng tài nguyên do worker khác tạo hoặc môi trường chia sẻ.
4. **Chỉ teardown khi test pass.** Khi assertion fail, các resource đã tạo vẫn phải dọn.
5. **Không xử lý mất response khi tạo.** Request cloud có thể thành công dù client timeout; ledger cần ghi intent trước.
6. **Cho rằng `@AfterEach` luôn chạy.** Runner có thể bị kill; cần sweeper độc lập.
7. **Dùng transaction rollback để dọn mọi side effect.** OSS, queue, worker, email và thread khác không nằm trong transaction DB hiện tại.
8. **Dùng MinIO/S3 emulator làm bằng chứng OSS RAM/V4 tương thích.** Emulator không thay kiểm thử với Alibaba Cloud OSS thực.
9. **Giải phóng ECS là xóa xong mọi resource.** EIP, disk, snapshot, LB, log, VPC/NAT có thể vẫn tồn tại.
10. **Xóa parent trước child.** API có thể từ chối hoặc để cloud resource phát sinh còn sót.
11. **Che giấu lỗi cleanup trong block `catch (Exception ignored)`.** Pipeline phải biết tài nguyên nào chưa xóa được.
12. **Giữ credential quyền rộng trong CI không tin cậy.** PR hoặc job lạ có thể dùng secret để tạo/xóa resource.
13. **Dùng thông tin khách hàng làm fixture.** Khi test fail, log/object tạm có thể giữ dữ liệu ngoài chính sách.
14. **Tin budget alert là công tắc ngắt phí.** Cần quota, deadline và cleanup chủ động.

## 20. Checklist trước khi đưa vào CI

- [ ] Có account, Region, RAM role và network sandbox được kiểm chứng độc lập.
- [ ] Không có endpoint/secret/database credential production trong cấu hình test.
- [ ] Tài nguyên tạo theo test run có runId/owner/TTL; resource shared baseline được đánh dấu bảo vệ.
- [ ] Test ghi intent/ledger trước tạo, cập nhật ID và trạng thái sau khi API phản hồi.
- [ ] JUnit/Spring test chỉ tạo dữ liệu giả và có assertions về dữ liệu, quyền, lỗi, trạng thái cuối.
- [ ] Teardown chạy sau test fail, giới hạn xóa theo ID/prefix đã sở hữu và đóng client/connection.
- [ ] Có retry/backoff, verify deletion và báo residual rõ ràng.
- [ ] Có sweeper ngoài process để xử lý runner bị kill và tài nguyên quá TTL.
- [ ] Có giới hạn concurrency/QPS, instance type/quota và cảnh báo chi phí.
- [ ] Logs/trace không lộ AccessKey, STS token, signed URL và dữ liệu nhạy cảm.
- [ ] Pipeline phân biệt `TEST_RESULT`, `CLEANUP_RESULT` và chỉ công nhận `PASS_CLEAN` khi đều đạt.
- [ ] Có owner/on-call và quy trình xử lý `NEEDS_OPERATOR` cho resource còn tính phí.

## 21. Câu hỏi tự kiểm tra

1. Vì sao test với Testcontainers PostgreSQL chưa đủ để khẳng định kết nối với Alibaba Cloud RDS sẽ thành công?
2. Những yếu tố nào cần kiểm tra ngoài `ENV=TEST` để chứng minh một cloud test không thể truy cập production?
3. Nếu `putObject` timeout nhưng object đã được lưu, cách dọn nào tránh bỏ sót?
4. Khi nào `@AfterEach` không chạy và cơ chế bổ sung nào xử lý được?
5. Tại sao bật versioning làm thay đổi ý nghĩa của `deleteObject`?
6. Vì sao stopped ECS và deleted ECS không đồng nghĩa về mặt chi phí?
7. Resource ledger phải lưu những gì để đối soát sau khi runner chết?
8. Cleanup có thể gọi lặp nhiều lần an toàn cần tuân thủ điều kiện nào?
9. Khi hai CI run cùng dùng một sandbox bucket, điều gì ngăn run A xóa object của run B?
10. Khi test 100% pass nhưng một EIP vẫn còn tính phí, pipeline nên báo gì?

## 22. Tài liệu tham khảo

Tài liệu chính thức cần đối chiếu với **đúng phiên bản SDK, API, Region và sản phẩm** trong dự án:

- [Alibaba Cloud OSS documentation](https://www.alibabacloud.com/help/en/oss/) — bucket/object lifecycle, xóa object, versioning, multipart upload, OSS Java SDK và RAM permissions.
- [Alibaba Cloud OSS SDK for Java V1 (GitHub)](https://github.com/aliyun/aliyun-oss-java-sdk) — ví dụ `putObject`, `getObject`, `deleteObject`, client lifecycle.
- [Alibaba Cloud OSS SDK for Java V2 (GitHub)](https://github.com/aliyun/alibabacloud-oss-java-sdk-v2) — sử dụng API V2 khác V1 và cấu hình client tương ứng.
- [Alibaba Cloud RAM documentation](https://www.alibabacloud.com/help/en/ram/) — RAM identities, roles, policies, STS và nguyên tắc least privilege.
- [Alibaba Cloud ECS documentation](https://www.alibabacloud.com/help/en/ecs/) — instance lifecycle, stop/release và phụ thuộc networking/storage.
- [Alibaba Cloud RDS documentation](https://www.alibabacloud.com/help/en/rds/) — database access, network allowlist, backup, xóa instance và chi phí.
- [Alibaba Cloud Container Service for Kubernetes documentation](https://www.alibabacloud.com/help/en/ack/) — workload/namespace, PVC, cluster resources và quản lý vòng đời.
- [Alibaba Cloud User Center documentation](https://www.alibabacloud.com/help/en/user-center/) — billing, budget, chi phí và công cụ kiểm soát tài nguyên.
- [Testcontainers for Java documentation](https://java.testcontainers.org/) — ví dụ PostgreSQL/MySQL, JUnit Jupiter, container lifecycle.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — `@BeforeEach`, `@AfterEach`, conditions và test tags.

**Ghi nhớ:** một phép kiểm thử tích hợp trên Alibaba Cloud chỉ hoàn tất khi cả **chức năng được kiểm chứng** lẫn **vòng đời tài nguyên thử nghiệm** đều được xác minh. Sandbox, quyền tối thiểu, runId, resource ledger, teardown và TTL sweeper phải được thiết kế ngay từ đầu, vì tài nguyên cloud có thể tiếp tục tồn tại và tính phí dù tiến trình Java đã kết thúc.
