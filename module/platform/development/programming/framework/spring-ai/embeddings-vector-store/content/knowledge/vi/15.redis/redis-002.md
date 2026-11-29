# Cấu hình RedisVectorStore, kết nối và thông tin xác thực

Để Spring AI sử dụng Redis làm kho vector, ứng dụng cần cấu hình hai phần độc lập nhưng phối hợp với nhau: kết nối tới Redis và cấu hình RedisVectorStore. Phần kết nối xác định host, port, database, username, password, TLS và thời gian chờ. Phần vector store xác định index, prefix, số chiều vector, phép đo khoảng cách và cách khởi tạo schema. EmbeddingModel lại có thông tin xác thực riêng nếu dùng dịch vụ embedding bên ngoài.

Phân tách đúng các cấu hình này giúp ứng dụng kết nối được Redis, xác thực bằng tài khoản có quyền phù hợp và tạo được index vector. Một kết nối Redis trả về PONG chỉ chứng minh máy chủ có thể nhận lệnh cơ bản; nó chưa chứng minh tài khoản có quyền dùng Redis Search/JSON hoặc RedisVectorStore có thể tạo index và tìm kiếm.

## 1. Các lớp cấu hình trong ứng dụng

Một ứng dụng Spring AI dùng RedisVectorStore thường có các thành phần:

| Thành phần | Cấu hình chính | Mục đích |
|---|---|---|
| Redis server | Host, port, database, ACL, TLS | Cung cấp dịch vụ lưu trữ và tìm kiếm |
| Redis client của Spring Boot | Client type, timeout, pool | Quản lý kết nối từ ứng dụng Java |
| RedisVectorStore | Index name, prefix, dimensions, distance metric, algorithm | Lưu và tìm vector |
| EmbeddingModel | Provider, model, API key hoặc endpoint | Tạo vector cho tài liệu và truy vấn |
| Ingestion pipeline | Batch, retry, metadata, chunking | Đưa Document vào vector store |

Không dùng mật khẩu Redis làm API key của embedding provider. Redis credentials cho phép ứng dụng truy cập kho dữ liệu; embedding credentials cho phép ứng dụng gọi dịch vụ tạo vector. Hai loại bí mật cần được quản lý riêng và có quyền tối thiểu phù hợp.

## 2. Khai báo dependency và quản lý phiên bản

Với Maven, import Spring AI BOM để các module Spring AI dùng cùng một phiên bản. Ví dụ sau dùng Redis làm vector store và OpenAI làm embedding provider:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-redis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Thay SPRING_AI_VERSION bằng phiên bản Spring AI tương thích với phiên bản Spring Boot của dự án. Tên artifact và cách auto-configure có thể thay đổi giữa các dòng phát hành; cần dùng tài liệu đúng phiên bản BOM, không ghép các module từ nhiều phiên bản khác nhau.

Nếu dùng một embedding provider khác, thay starter model tương ứng. Redis starter chịu trách nhiệm tích hợp vector store; starter model chịu trách nhiệm tạo embedding. Với Redis integration yêu cầu Jedis, cần bảo đảm Jedis có mặt trên classpath và chọn đúng client type. Không thêm nhiều Redis client rồi để ứng dụng chọn ngẫu nhiên.

## 3. Cấu hình Redis cho môi trường local

Một cấu hình local thường dùng host và port của Redis chạy trên máy phát triển hoặc Docker:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      database: 0
      timeout: 2s
      client-type: jedis

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small

    vectorstore:
      redis:
        initialize-schema: true
        index-name: spring-ai-index
        prefix: embedding:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
~~~

Ở môi trường Redis local không bật xác thực, có thể bỏ username và password. Nếu server đã cấu hình ACL hoặc requirepass, hãy bổ sung thông tin xác thực qua biến môi trường như phần tiếp theo.

Các thuộc tính RedisVectorStore cần được thống nhất với EmbeddingModel:

- dimensions phải bằng số chiều vector thực tế mà model tạo ra.
- distance-metric phải phù hợp với model và cách đánh giá truy xuất.
- vector-algorithm chọn FLAT hoặc HNSW theo quy mô và yêu cầu tìm kiếm.
- index-name xác định tên index Search.
- prefix xác định tiền tố key do vector store quản lý.
- initialize-schema bật việc tự tạo index khi ứng dụng khởi động; chỉ bật ở môi trường được phép tự khởi tạo schema.

Không sao chép dimensions từ ví dụ mà không xác nhận model đang dùng. Nếu thay model hoặc số chiều, cần lập kế hoạch tạo lại index và embedding tương ứng.

## 4. Cấu hình username và password

Redis hỗ trợ xác thực bằng ACL username/password và cơ chế mật khẩu cho user mặc định. Với Redis 6 trở lên, ACL cho phép tạo tài khoản riêng cho ứng dụng và giới hạn quyền theo nhu cầu. Đây là cách phù hợp hơn việc dùng tài khoản quản trị cho mọi ứng dụng.

Ví dụ cấu hình trong YAML:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD}
      database: 0
      timeout: 2s
      client-type: jedis
~~~

Các placeholder được Spring Boot phân giải từ biến môi trường. Với server chỉ dùng mật khẩu của user mặc định, username có thể được bỏ qua hoặc đặt là default theo cấu hình server. Với Redis Cloud hoặc ACL user riêng, cung cấp đúng username do quản trị viên hoặc nhà cung cấp cấp.

Không đặt mật khẩu thật trực tiếp trong application.yml, file được commit vào Git, Dockerfile hoặc tài liệu triển khai. Không truyền bí mật trong tham số dòng lệnh nếu shell history hoặc process listing có thể ghi lại. Dùng secret manager, secret mount hoặc cơ chế biến môi trường được nền tảng triển khai bảo vệ.

### 4.1. Quyền ACL cần thiết

Tài khoản ứng dụng phải được phép thực hiện các thao tác mà RedisVectorStore và Redis Search cần. Tùy phiên bản Redis, cách lưu document và cách tạo index, tập lệnh cần quyền có thể khác nhau. Thường cần quyền đọc/ghi dữ liệu, thao tác JSON và các lệnh Search/Query để tạo, kiểm tra và thực hiện truy vấn index.

Không cấp quyền quản trị toàn bộ Redis chỉ để tránh lỗi ACL. Hãy:

1. Xác định chính xác command và key pattern mà phiên bản integration sử dụng.
2. Tạo ACL user riêng cho ứng dụng.
3. Chỉ cho phép command category hoặc command cụ thể cần thiết.
4. Giới hạn key pattern theo prefix mà ứng dụng quản lý khi phù hợp.
5. Kiểm tra quyền tạo index, ghi Document, tìm kiếm và xóa dữ liệu.
6. Kiểm tra lại sau khi nâng cấp Spring AI hoặc Redis vì command có thể thay đổi.

Các category như Search và JSON có thể được biểu diễn khác nhau theo phiên bản Redis và module. Dùng tài liệu ACL của phiên bản server đang chạy và thử bằng chính tài khoản ứng dụng; không sao chép một chuỗi quyền rộng mà không kiểm tra.

## 5. Kết nối Redis qua TLS

Khi Redis nằm ngoài máy local, đặc biệt trên mạng dùng chung hoặc dịch vụ quản lý, nên bật TLS theo yêu cầu hạ tầng. TLS bảo vệ dữ liệu và thông tin xác thực trên đường truyền.

Ví dụ cấu hình bật SSL/TLS trong Spring Boot:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
      timeout: 3s
      client-type: jedis
~~~

Port TLS do nhà cung cấp hoặc quản trị viên chỉ định; không mặc định rằng mọi Redis server đều dùng cùng một port. Nếu dịch vụ yêu cầu CA riêng hoặc chứng thư client, cấu hình trust material và client certificate theo hướng dẫn Spring Boot, Redis client và nhà cung cấp. Không tắt xác minh chứng thư để xử lý lỗi TLS.

Kiểm tra cả ba yếu tố: hostname khớp chứng thư, chuỗi CA được tin cậy và đồng hồ hệ thống hợp lệ. Một kết nối TCP thành công không chứng minh TLS handshake và xác thực Redis đã thành công.

## 6. Cấu hình Redis Cloud hoặc máy chủ từ xa

Với Redis Cloud hoặc Redis do tổ chức quản lý, cần nhận đủ thông tin kết nối:

- Endpoint hostname.
- Port tương ứng với kết nối TLS hoặc không TLS.
- Username ACL.
- Password hoặc secret được cấp.
- Yêu cầu TLS và CA.
- Redis database hoặc logical database nếu dịch vụ hỗ trợ.
- Các tính năng Search/Query Engine và JSON trong gói dịch vụ.

Không giả định dịch vụ quản lý hỗ trợ mọi tính năng giống Redis Stack cài cục bộ. Xác nhận gói dịch vụ có vector search, JSON, loại index và tính năng filter mà ứng dụng cần.

Ví dụ cấu hình endpoint từ biến môi trường:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
      timeout: 5s
      client-type: jedis
~~~

Không ghi endpoint chứa credentials vào log. Nếu nhà cung cấp cấp URI kết nối đầy đủ, lưu URI trong secret manager và kiểm tra quy tắc phân giải URI của Spring Boot trước khi dùng. Khi đã cấu hình URI, một số thuộc tính host/port riêng có thể bị bỏ qua theo quy tắc binding của Spring Boot; tránh khai báo hai nguồn cấu hình mâu thuẫn.

## 7. Chọn client và quản lý connection pool

Spring Boot hỗ trợ các Redis client khác nhau, phổ biến là Lettuce và Jedis. Spring AI RedisVectorStore có yêu cầu client phụ thuộc phiên bản tích hợp. Nếu integration yêu cầu JedisConnectionFactory hoặc Jedis, chọn Jedis rõ ràng thay vì để Lettuce được auto-configure theo mặc định.

Ví dụ cấu hình pool cho Jedis:

~~~yaml
spring:
  data:
    redis:
      client-type: jedis
      jedis:
        pool:
          max-active: 16
          max-idle: 8
          min-idle: 2
          max-wait: 2s
~~~

Các giá trị trên chỉ là điểm bắt đầu để thử nghiệm. Kích thước pool cần căn cứ vào số request đồng thời, thời gian truy vấn, số instance và giới hạn kết nối của Redis. Pool quá nhỏ có thể khiến request phải chờ; pool quá lớn có thể làm Redis chịu quá nhiều kết nối và tăng tài nguyên tiêu thụ.

Không cấu hình cả pool Jedis và Lettuce rồi kỳ vọng chúng cùng quản lý một client. Xác minh client thực tế bằng log auto-configuration hoặc bean được tạo.

## 8. Tách cấu hình kết nối và cấu hình vector store

Một cách tổ chức dễ quản lý là để cấu hình Redis connection ở nhóm Spring Data Redis, còn index và vector ở nhóm Spring AI:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD:}
      timeout: 3s
      client-type: jedis

  ai:
    vectorstore:
      redis:
        initialize-schema: false
        index-name: knowledge-index
        prefix: knowledge:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
~~~

Trong ví dụ này, password là placeholder tùy chọn để minh họa local không bật xác thực; với môi trường có xác thực, hãy yêu cầu secret hiện diện và không để ứng dụng âm thầm chạy bằng tài khoản không có mật khẩu. Không dùng giá trị mặc định rỗng trong production.

initialize-schema được đặt false để ứng dụng không tự thay đổi index ở mỗi lần khởi động. Trong local, có thể bật true để thử nghiệm. Trong production, nên tạo index qua bước triển khai có kiểm soát và cấp quyền schema riêng nếu cần.

## 9. Cấu hình theo profile

Local, test và production thường có endpoint, thông tin xác thực và chính sách khởi tạo index khác nhau. Dùng Spring Profiles để tách các cấu hình đó.

application.yml:

~~~yaml
spring:
  application:
    name: embedding-vector-service
  ai:
    vectorstore:
      redis:
        index-name: knowledge-index
        prefix: knowledge:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
~~~

application-local.yml:

~~~yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
      client-type: jedis
  ai:
    vectorstore:
      redis:
        initialize-schema: true
~~~

application-prod.yml:

~~~yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST}
      port: ${REDIS_PORT}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      ssl:
        enabled: true
      timeout: 5s
      client-type: jedis
  ai:
    vectorstore:
      redis:
        initialize-schema: false
~~~

Kích hoạt profile bằng cấu hình triển khai, ví dụ SPRING_PROFILES_ACTIVE=prod. Không đặt profile production làm mặc định trong môi trường phát triển nếu điều đó khiến ứng dụng kết nối nhầm dữ liệu thật. Trước khi nhận traffic, ghi nhận profile đang hoạt động và endpoint đã được chọn; không ghi password hoặc URI có credentials.

## 10. Xác minh kết nối và quyền truy cập

Nên kiểm tra theo từng lớp để xác định lỗi nằm ở mạng, xác thực, quyền lệnh hay index:

1. **DNS và mạng:** hostname phân giải được, port có thể truy cập từ môi trường chạy ứng dụng.
2. **TCP/TLS:** kết nối tới đúng port; TLS handshake và kiểm tra chứng thư thành công nếu bật TLS.
3. **Xác thực:** username/password đúng và tài khoản chưa bị khóa.
4. **Quyền lệnh:** tài khoản có thể đọc/ghi key, thao tác JSON và dùng Search/Query Engine theo nhu cầu.
5. **Index:** index tồn tại hoặc được phép khởi tạo.
6. **Vector:** một Document có thể được thêm và tìm lại bằng truy vấn.

Một kiểm tra cơ bản bằng Spring Data Redis:

~~~java
import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.stereotype.Component;

@Component
public class RedisConnectionCheck {

    private final RedisConnectionFactory connectionFactory;

    public RedisConnectionCheck(
            RedisConnectionFactory connectionFactory) {
        this.connectionFactory = connectionFactory;
    }

    public String ping() {
        try (RedisConnection connection =
                connectionFactory.getConnection()) {
            return connection.ping();
        }
    }
}
~~~

Nếu ping trả PONG, kết nối và quyền PING hoạt động. Đây chỉ là kiểm tra cơ bản. Tiếp theo cần kiểm tra các lệnh Search/JSON bằng tài khoản ứng dụng và chạy một vòng ingest/search qua RedisVectorStore.

## 11. Kiểm tra RedisVectorStore từ ứng dụng

Sau khi cấu hình kết nối và auto-configuration, có thể inject VectorStore vào một service:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RedisKnowledgeService {

    private final VectorStore vectorStore;

    public RedisKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void addSample() {
        Document document = new Document(
            "RedisVectorStore lưu vector và hỗ trợ tìm kiếm tương đồng.",
            Map.of("source", "redis-setup", "language", "vi")
        );
        vectorStore.add(List.of(document));
    }

    public List<Document> search(String question) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(3)
                .build()
        );
    }
}
~~~

Ví dụ giả định ứng dụng chỉ có một VectorStore bean. Nếu có nhiều vector store, cần định danh bean rõ ràng hoặc dùng qualifier phù hợp. Khi thêm tài liệu, Spring AI dùng EmbeddingModel để tạo vector; khi tìm kiếm, cùng model phải tạo vector truy vấn tương thích.

Để xác minh đầy đủ, gọi addSample trong môi trường test, sau đó tìm bằng một câu hỏi diễn đạt khác nhưng cùng ý nghĩa. Kiểm tra Document trả về, metadata và index. Không chạy thao tác ghi dữ liệu mẫu trên Redis production nếu chưa có kế hoạch dọn dữ liệu và ID riêng.

## 12. Kiểm tra index và quyền Search/JSON

Có thể dùng redis-cli với đúng tài khoản ứng dụng để kiểm tra các lệnh cần thiết:

~~~bash
redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" --user "$REDIS_USERNAME" --askpass PING
redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" --user "$REDIS_USERNAME" --askpass COMMAND INFO FT.SEARCH
redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" --user "$REDIS_USERNAME" --askpass COMMAND INFO JSON.SET
~~~

Ví dụ trên dành cho môi trường shell hỗ trợ biến môi trường và tùy chọn --askpass. Không đưa password trực tiếp vào command line. Với TLS, thêm tùy chọn TLS và CA phù hợp với redis-cli của môi trường.

Sau khi index được tạo, có thể xem danh sách index:

~~~bash
redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" --user "$REDIS_USERNAME" --askpass FT._LIST
~~~

Tên lệnh, quyền và cách kiểm tra có thể thay đổi theo phiên bản Redis Search. Redis 8 tích hợp Search/JSON có thể không trình bày tính năng như module ngoài; hãy kiểm tra khả năng bằng lệnh thực tế và tài liệu phiên bản.

Nếu Redis trả PONG nhưng FT.SEARCH hoặc JSON.SET bị từ chối, vấn đề thường nằm ở quyền ACL hoặc tính năng server chưa sẵn sàng. Không xử lý bằng cách cấp quyền quản trị không giới hạn trước khi xác định command bị thiếu.

## 13. Xử lý lỗi kết nối và xác thực

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Connection refused | Redis không chạy, sai host/port hoặc firewall chặn | Kiểm tra service, DNS, port và network policy |
| Connection timeout | Mạng chậm, route sai, server quá tải hoặc timeout quá thấp | Kiểm tra latency, firewall, timeout và tải Redis |
| NOAUTH Authentication required | Chưa gửi password hoặc server yêu cầu xác thực | Kiểm tra password và cấu hình Spring Data Redis |
| WRONGPASS invalid username-password pair | Sai username/password hoặc ACL user không hợp lệ | Xác minh credentials qua secret manager và ACL |
| NOPERM | Tài khoản không có quyền gọi lệnh hoặc truy cập key | Xác định command/key pattern bị từ chối và cấp quyền tối thiểu |
| SSL handshake failure | Sai port TLS, CA không tin cậy hoặc hostname không khớp | Kiểm tra TLS endpoint, trust chain và chứng thư |
| Không có JedisConnectionFactory | Client type hoặc dependency không phù hợp với integration | Kiểm tra classpath, auto-configuration và client-type |
| Index không tồn tại | Schema chưa khởi tạo hoặc index name sai | Kiểm tra initialize-schema, index-name và FT._LIST |
| Vector indexing failure | Số chiều không khớp hoặc schema vector sai | Kiểm tra dimensions và lỗi trong thông tin index |
| Search trả rỗng | Dữ liệu chưa được nạp, filter sai hoặc ngưỡng quá cao | Kiểm tra số Document, metadata filter và query |

Phân biệt lỗi xác thực với lỗi quyền. NOAUTH hoặc WRONGPASS thường chỉ ra credentials; NOPERM cho biết tài khoản đã xác thực nhưng không được phép thực hiện thao tác. Phân biệt hai loại lỗi giúp tránh thay đổi mật khẩu khi vấn đề thực tế là ACL.

## 14. Quản lý timeout, pool và khả năng phục hồi

Timeout phải phù hợp với thời gian mạng, độ trễ Redis và loại thao tác. Timeout quá thấp làm request thất bại khi server bận; timeout quá cao khiến thread và connection bị giữ lâu khi server hoặc mạng gặp sự cố.

Nên theo dõi:

- Số connection đang hoạt động và đang chờ trong pool.
- Tỷ lệ timeout, connection refused và authentication failure.
- Độ trễ PING, Search và thao tác ghi.
- Số lần retry và thời gian retry.
- Tình trạng index và tỷ lệ lỗi lập chỉ mục.
- Bộ nhớ Redis và mức sử dụng CPU.

Retry chỉ phù hợp với lỗi tạm thời như gián đoạn mạng hoặc server bận. Không retry liên tục với WRONGPASS, NOPERM, sai schema hoặc vector dimension không khớp. Với thao tác add, cần có ID ổn định và hiểu hành vi ghi lặp của backend trước khi tự động retry.

Không tăng pool size để che giấu một truy vấn quá chậm. Hãy đo thời gian thực thi Search, kiểm tra index và tối ưu filter, batch hoặc thuật toán tìm kiếm.

## 15. Khởi tạo schema và quyền triển khai

RedisVectorStore có thể tự khởi tạo index khi bật initialize-schema. Đây là tiện ích hữu ích trong local và môi trường thử nghiệm. Trong production, việc tạo index là thay đổi schema và cần được quản lý theo quy trình triển khai.

Một cách phân chia trách nhiệm:

- Tài khoản triển khai được phép tạo hoặc thay đổi index trong giai đoạn migration.
- Tài khoản runtime chỉ có quyền đọc/ghi và truy vấn các key/index cần thiết.
- Index name và prefix được quản lý như cấu hình hạ tầng.
- Thay đổi dimensions, distance metric hoặc vector algorithm được xem là thay đổi schema cần kế hoạch tái tạo index.
- Có bước xác minh index và quyền trước khi đưa ứng dụng vào nhận traffic.

Nếu integration tự tạo index khi ứng dụng khởi động, tài khoản runtime có thể cần quyền quản trị Search rộng hơn. Có thể tách giai đoạn khởi tạo khỏi runtime để giảm quyền thường trực, miễn là quy trình triển khai bảo đảm index đã tồn tại trước khi ứng dụng phục vụ request.

## 16. Bảo vệ thông tin xác thực và dữ liệu

Thông tin Redis credentials cho phép truy cập dữ liệu vector, metadata và nội dung tài liệu. Cần:

1. Tạo ACL user riêng cho từng ứng dụng hoặc workload.
2. Chỉ cấp quyền cần thiết cho key prefix và command family.
3. Lưu secret trong secret manager hoặc cơ chế quản lý bí mật của nền tảng.
4. Bật TLS khi dữ liệu đi qua mạng cần bảo vệ.
5. Không ghi credentials, connection URI có mật khẩu hoặc nội dung nhạy cảm vào log.
6. Xoay vòng password theo chính sách và kiểm tra ứng dụng sau khi xoay.
7. Giới hạn network access tới Redis bằng private network hoặc firewall.
8. Theo dõi đăng nhập thất bại và thao tác bất thường.

Nếu dùng nhiều tenant, không dựa vào prefix key để thay thế kiểm soát quyền truy cập. Filter tenant phải được xây dựng từ danh tính đã xác thực và được thực thi nhất quán ở mọi đường tìm kiếm.

## 17. Checklist cấu hình trước khi chạy

Trước khi đưa RedisVectorStore vào hoạt động, xác nhận:

- Dependency Redis Vector Store và Redis client tương thích với Spring AI BOM và Spring Boot.
- Đúng client type được chọn cho integration đang sử dụng.
- Host, port, database và network route chính xác.
- Username/password được lấy từ nguồn secret an toàn.
- ACL cho phép các thao tác JSON, Search và key access cần thiết.
- TLS và trust chain được cấu hình nếu endpoint yêu cầu.
- Timeout và pool được đặt theo tải dự kiến.
- Embedding provider hoạt động và API key riêng đã được cấu hình.
- Dimensions khớp với embedding model.
- Index name, prefix, distance metric và vector algorithm được xác định.
- Index đã tồn tại hoặc initialize-schema được bật trong môi trường phù hợp.
- Một Document thử nghiệm có thể được ghi và tìm lại.
- Log không tiết lộ credentials.

## 18. Quy trình xác minh kết nối end-to-end

Luồng kiểm tra đề xuất:

~~~mermaid
flowchart TD
    A["Đọc cấu hình theo profile"] --> B["Kiểm tra host, port và network"]
    B --> C["Thiết lập TCP/TLS"]
    C --> D["Xác thực ACL username/password"]
    D --> E["Kiểm tra quyền JSON và Search"]
    E --> F["Kiểm tra hoặc khởi tạo index"]
    F --> G["Xác minh EmbeddingModel"]
    G --> H["Thêm Document thử nghiệm"]
    H --> I["Tìm kiếm bằng câu hỏi tương đương"]
    I --> J{"Kết quả và metadata đúng?"}
    J -->|Có| K["Đánh dấu kết nối sẵn sàng"]
    J -->|Không| L["Phân loại lỗi và xử lý"]
~~~

Không đánh dấu RedisVectorStore sẵn sàng chỉ dựa trên PING. Một kiểm tra readiness có ý nghĩa cần xác nhận ứng dụng kết nối và xác thực được, index sẵn sàng, embedding model hoạt động và thao tác tìm kiếm thử nghiệm thành công. Trong production, dùng kiểm tra nhẹ, có giới hạn tần suất và không tạo dữ liệu rác mỗi lần health check.

## 19. Nguyên tắc áp dụng

Khi cấu hình RedisVectorStore, hãy giữ các nguyên tắc sau:

1. Tách Redis credentials khỏi embedding provider credentials.
2. Cấu hình host, port, username, password, TLS và timeout ở Spring Data Redis.
3. Cấu hình index, prefix, dimensions, distance metric và algorithm ở Spring AI Redis vector store.
4. Dùng ACL user riêng với quyền tối thiểu cần thiết.
5. Chọn đúng Redis client mà phiên bản integration yêu cầu.
6. Tách cấu hình local, test và production bằng Spring Profiles.
7. Quản lý index/schema qua quy trình triển khai có kiểm soát.
8. Kiểm tra Search và JSON bằng chính tài khoản ứng dụng.
9. Xác minh cả ingest và similarity search trước khi coi hệ thống sẵn sàng.
10. Không ghi secret vào Git, command history hoặc log.

Khi cấu hình đúng từng lớp, Spring AI có thể kết nối Redis bằng danh tính được kiểm soát, tạo index vector với số chiều phù hợp và thực hiện tìm kiếm tương đồng. Việc kiểm tra end-to-end giúp phát hiện các lỗi mà một kết nối PING đơn giản không thể nhận ra.
