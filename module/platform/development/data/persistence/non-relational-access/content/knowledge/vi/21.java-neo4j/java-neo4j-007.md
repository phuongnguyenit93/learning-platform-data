# Spring Data Neo4j với @Node, @Relationship và định danh

## 1. Đặt vấn đề: đối tượng Java được ánh xạ thành graph như thế nào?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, lập trình viên Java làm việc với các mô hình NoSQL gồm MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). **Spring Data Neo4j (SDN)** cung cấp mô hình ánh xạ Java object sang **node và relationship** trong Neo4j, kết hợp repository, Cypher, transaction và các thành phần của Spring.

Tuy có các annotation quen thuộc như `@Id` và cơ chế repository, Neo4j **không phải JPA với tên bảng khác đi**. Một đối tượng Java có thể đại diện một node; một trường tham chiếu hoặc tập hợp có thể biểu diễn **cạnh có hướng**; một class riêng có thể chứa thuộc tính của relationship. Quan trọng hơn, cần hiểu đâu là **định danh ổn định của domain**, đâu là ID nội bộ của Neo4j và **lúc gọi `save(...)` sẽ thay đổi phần nào của graph**.

Ví dụ nền tảng học tập có:

```text
(:User {uid:'u-42', tenantId:'t-7', displayName:'An'})
  -[:FOLLOWS {followedAt: datetime(...)}]->
(:User {uid:'u-51', tenantId:'t-7', displayName:'Bình'})

(:User {uid:'u-51'})-[:AUTHORED]->(:Article {articleId:'a-9'})
(:Article {articleId:'a-9'})-[:TAGGED_WITH]->(:Topic {slug:'neo4j'})
```

Ứng dụng Java cần:

- Lưu User, Article, Topic với khóa nghiệp vụ không đổi giữa các lần đọc/ghi.
- Biểu diễn `FOLLOWS`, `AUTHORED`, `TAGGED_WITH` bằng các relationship type có hướng.
- Lưu `followedAt` trên cạnh theo dõi mà **không biến cạnh thành node một cách tùy tiện**.
- Đọc một user và các quan hệ cần thiết, tránh vô tình tải hàng triệu hàng xóm.
- Xóa hoặc tạo một cạnh mà **không ghi lại toàn bộ graph**.
- Duy trì tính đúng khi hai request tạo cùng node/relationship, khi query thiếu dữ liệu, hoặc khi retry xảy ra sau timeout.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của `@Node`, `@Id`, `@GeneratedValue`, `@Property` và `@Relationship`.
2. Phân biệt **business ID**, **Neo4j internal ID**, **element ID** và **relationship identity**.
3. Ánh xạ một node với quan hệ một-nhiều, hướng `OUTGOING`/`INCOMING` và tập hợp.
4. Dùng `@RelationshipProperties`, `@TargetNode`, `@RelationshipId` cho cạnh mang thuộc tính.
5. Thiết kế uniqueness constraint/index phù hợp với schema và phạm vi tenant.
6. Hiểu ranh giới graph được load/save để tránh lỗi **xóa hoặc tạo cạnh ngoài ý muốn**.
7. Kết hợp `Neo4jRepository`, `@Query`, `Neo4jClient` và transaction cho các thao tác phù hợp.
8. Viết integration test xác minh **node, relationship, chiều cạnh và định danh thực tế**, không chỉ object Java.

### 1.2. Phạm vi API

Các ví dụ sử dụng phong cách **Spring Data Neo4j thế hệ hiện đại** (Spring Data Neo4j 6.x/7.x, Neo4j 5.x hoặc phiên bản tương thích) và Java 17+. Một số constructor, auto-configuration, repository query, annotation bổ sung và khả năng schema constraint có thể khác theo phiên bản. Mỗi dự án cần xác nhận **bộ phiên bản Spring Boot – Spring Data Neo4j – Neo4j Java Driver – Neo4j Server** thực tế.

Không trộn các hướng dẫn từ **Neo4j-OGM cũ** với Spring Data Neo4j hiện đại: metadata, session lifecycle và cơ chế quản lý entity đã thay đổi đáng kể. Bài học dùng các kiểu phổ biến trong package `org.springframework.data.neo4j.core.schema`; không áp dụng annotation JPA `@Entity`/`@OneToMany` để ánh xạ graph.

## 2. Từ mô hình đồ thị đến mô hình đối tượng

Neo4j có ba thành phần chính:

| Neo4j | Ví dụ | Java/SDN tương ứng |
|---|---|---|
| Node | `(:User {uid:'u-42'})` | Class có `@Node("User")` |
| Label | `User`, `Article`, `Topic` | Label của entity, có thể từ `@Node` |
| Node property | `uid`, `displayName` | Field/getter, có thể `@Property` |
| Relationship type | `FOLLOWS`, `AUTHORED` | Trường có `@Relationship(type=...)` |
| Relationship direction | `(a)-[:FOLLOWS]->(b)` | `Relationship.Direction.OUTGOING` từ entity chứa trường |
| Relationship property | `followedAt`, `role` | Class có `@RelationshipProperties` và `@TargetNode` |
| ID node thuộc domain | `uid = 'u-42'` | `@Id String uid` được ứng dụng gán |
| ID relationship trong mô hình ánh xạ | ID riêng cho một cạnh | `@RelationshipId` trong relationship properties |
| Constraint/index | `REQUIRE u.uid IS UNIQUE` | DDL Cypher quản lý schema; annotation không thay thế migration |

```mermaid
flowchart LR
    U1["User u-42"] -->|"FOLLOWS (followedAt)"| U2["User u-51"]
    U2 -->|AUTHORED| A["Article a-9"]
    A -->|TAGGED_WITH| T["Topic neo4j"]
```

**Đơn vị liên kết được lưu trong graph không đồng nghĩa cấu trúc object mà REST API nên trả.** Ví dụ User có nhiều bài viết nhưng một endpoint chỉ cần `displayName`; nếu serialize entity graph thẳng sang JSON, có thể sinh payload quá lớn, vòng lặp tham chiếu hoặc lộ properties ngoài hợp đồng.

### 2.1. Hướng quan hệ là một quyết định domain

Định nghĩa:

```cypher
(follower:User)-[:FOLLOWS]->(followed:User)
(author:User)-[:AUTHORED]->(article:Article)
(article:Article)-[:TAGGED_WITH]->(topic:Topic)
```

Trong Java, field `following` của User có thể dùng `OUTGOING`. Field `followers` (nếu cần) sẽ dùng `INCOMING`. Hai field cùng tham chiếu loại `User` nhưng **không đại diện cùng hướng**. Không đảo `INCOMING` chỉ vì tên property trông giống một quan hệ hai chiều của JPA.

### 2.2. Định nghĩa aggregate trước khi mã hóa

Một người dùng có thể theo dõi hàng nghìn tài khoản; một Topic nổi tiếng có thể chứa hàng triệu bài. Không nên giả định:

```text
User -> mọi followers -> mọi authors -> mọi articles -> mọi topics
```

là một aggregate object hợp lý để tải/sửa trong một `save`. Hãy xác định **ranh giới thao tác**:

- Cập nhật tên User: chỉ cần thuộc tính của node User.
- Theo dõi một User: tạo một cạnh có hướng và metadata.
- Tìm hai-hop recommendations: query Cypher chuyên biệt, không tải toàn bộ graph vào Java.
- Thay đổi Topic của Article: sửa tập relationship liên quan, có xét cạnh hiện tại.

Spring Data Neo4j thuận tiện cho các graph **có ranh giới load/save rõ ràng**. Với traversal tùy ý hoặc supernode, thường nên dùng query trả **DTO/projection** thay vì một entity có tất cả relationship collections.

## 3. @Node và định danh do ứng dụng cấp

Một node entity đơn giản:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("User")
public class UserNode {
    @Id
    private String uid;

    private String tenantId;

    @Property("display_name")
    private String displayName;

    protected UserNode() {
        // Constructor phục vụ cơ chế mapping khi phù hợp.
    }

    public UserNode(String uid, String tenantId, String displayName) {
        if (uid == null || uid.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing user identity");
        }
        this.uid = uid;
        this.tenantId = tenantId;
        this.displayName = displayName;
    }

    public String getUid() { return uid; }
    public String getTenantId() { return tenantId; }
    public String getDisplayName() { return displayName; }
}
```

Ở đây `@Node("User")` chỉ rõ label, `@Id` đánh dấu **property Java được SDN coi là entity ID**, và `@Property("display_name")` đổi tên property lưu trong Neo4j. Với ứng dụng gán `uid = 'u-42'` trước khi save, đây là **ID ổn định theo nghiệp vụ**, không phải internal Neo4j ID.

Một representation mong muốn:

```cypher
(:User {
    uid: 'u-42',
    tenantId: 't-7',
    display_name: 'An'
})
```

**Chú ý:** Neo4j là một graph property store; việc khai báo class Java không tự đảm bảo **uniqueness ở database**. Nếu hai request đồng thời cố tạo User cùng uid mà không có constraint, có thể tạo duplicate dữ liệu (tùy mẫu ghi/Cypher và concurrency). Cần constraint/transaction phù hợp.

### 3.1. Tại sao không dùng tên class làm label một cách vô thức?

`@Node` không ghi tên collection như MongoDB; nó định nghĩa **label** dùng khi match node. Việc đổi tên class Java, label hoặc field property có thể làm các câu Cypher và migration không còn khớp:

```cypher
MATCH (u:User {uid: $uid}) RETURN u;
```

Nếu database có label `User` nhưng class mới chỉ match `Account`, một số repository query có thể trả rỗng như “dữ liệu mất”. Nên cố định label trong annotation và quản lý schema migration khi muốn đổi.

### 3.2. Không trả thẳng entity ra HTTP

Mẫu API nên có DTO riêng:

```java
record UserSummary(String uid, String displayName) {}

UserSummary toSummary(UserNode user) {
    return new UserSummary(
        user.getUid(), user.getDisplayName());
}
```

Nếu sau này entity có `Set<UserNode> following`, Jackson có thể đi sâu vào graph và gặp cycle hoặc lộ thông tin. Tách DTO tránh phụ thuộc không cần thiết giữa **hợp đồng persistence** và **hợp đồng HTTP**.

## 4. @Id, @GeneratedValue và bẫy định danh

Trong Spring Data Neo4j, **định danh của object Java** không nên bị hiểu đồng nhất với ID nội bộ của Neo4j.

### 4.1. Những loại ID cần phân biệt

| Loại | Ví dụ | Thuộc tính quan trọng |
|---|---|---|
| **Business ID** được gán trước khi save | `uid = 'u-42'`, `articleId = 'a-9'` | Ổn định để truyền qua API, event, cache và hệ khác |
| **UUID application-generated** | `uid = UUID.randomUUID().toString()` | Có thể tạo trước transaction; cần ghi lại và reuse khi retry |
| **Internal ID kiểu số của Neo4j** | ID do server cấp cho node/relationship | Không nên dùng làm ID nghiệp vụ; khả năng tái sử dụng/thay đổi theo lifecycle |
| **Element ID của Neo4j** | ID dạng chuỗi do engine cung cấp | Phục vụ nhận diện phần tử theo semantics/phiên bản Neo4j, không nên coi là business ID vĩnh viễn |
| **Relationship ID trong SDN** | `@RelationshipId` trên relationship properties | Phục vụ ánh xạ cạnh; khác với ID node |
| **ID dùng xuyên các kho** | `orderId` trong MongoDB, Neo4j, Redis | Nên là khóa logic có hợp đồng rõ, không dùng internal ID của một kho |

### 4.2. @GeneratedValue không có nghĩa UUID vĩnh viễn

Spring Data Neo4j có `@GeneratedValue` và các cơ chế ID generator được hỗ trợ theo phiên bản, ví dụ generator dựa trên ID nội bộ hoặc UUID. Một biểu diễn có thể gặp trong dự án:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("LegacyImport")
class LegacyImportNode {
    @Id
    @GeneratedValue
    private Long id;

    private String source;
}
```

Đoạn này **chỉ minh họa cơ chế ID tạo tự động ở mức mapping**; nó không phải lời khuyên dùng internal ID làm primary business key. Với các phiên bản Neo4j/SDN gần đây, cơ chế ID nội bộ và element ID cần được đánh giá theo API được hỗ trợ; không lưu hoặc gửi internal ID qua message bus rồi coi là identity bất biến.

Một cách dễ kiểm soát hơn trong bài toán đa kho là **tạo UUID ổn định trước khi ghi**:

```java
import java.util.UUID;

String uid = UUID.randomUUID().toString(); // Chỉ tạo một lần.
UserNode user = new UserNode(uid, "t-7", "An");
// Nếu retry cùng lệnh tạo user, phải dùng lại uid đã ghi nhận,
// không tự gọi randomUUID() lần nữa.
```

Không nhất thiết phải dùng `@GeneratedValue` khi ID đã được application cấp. Với các trường hợp cần UUID generator do SDN quản lý, xác minh đúng generator class và mapping của **phiên bản thư viện**; code minh họa không cần phụ thuộc một tên generator có thể thay đổi.

### 4.3. Multi-tenancy và composite business key

Trong nhiều hệ thống, `userId` chỉ duy nhất **trong tenant**, ví dụ cả tenant A và B đều có `userId='42'`. Trong khi đó, `@Id` phổ biến gắn vào **một property của class**, không tự thể hiện một composite identity với hai Java fields như JPA `@EmbeddedId`.

Hai hướng phổ biến:

1. Dùng **UID toàn cục** làm `@Id` và lưu `tenantId + externalUserId` như thuộc tính nghiệp vụ; tạo unique constraint trên cặp này.
2. Dùng **một application ID được xây từ tuple tenant+externalUserId** theo encoding không va chạm, đặt vào một property ID và vẫn giữ các fields nghiệp vụ phục vụ query.

Ví dụ index bảo vệ domain key:

```cypher
CREATE CONSTRAINT user_uid_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.uid IS UNIQUE;

CREATE CONSTRAINT user_tenant_external_unique IF NOT EXISTS
FOR (u:User)
REQUIRE (u.tenantId, u.externalUserId) IS UNIQUE;
```

Constraint thứ hai áp dụng khi graph thực sự có property `externalUserId`; class `UserNode` đơn giản ở mục 3 chưa khai báo field này. Khi triển khai multi-tenancy, cần bổ sung nó vào model/schema và migration đồng bộ. Không viết constraint cho property chưa được ứng dụng sở hữu rồi kỳ vọng mọi truy vấn tự có tenant scoping.

### 4.4. Retry không được làm đổi business ID

Giả sử Java đã gửi lệnh CREATE User tới Neo4j; response bị mất trước khi caller nhận:

```text
T1  Application tạo uid = 9f... rồi gửi save.
T2  Neo4j có thể đã commit user.
T3  Network timeout.
T4  Application tạo UUID khác và retry -> user duplicate.
```

Để chống trùng:

- Tạo ID ổn định **theo logical command**, không theo mỗi attempt.
- Giữ payload fingerprint/operation ID khi cần phát hiện reuse.
- Thiết lập uniqueness constraint trên business key.
- Khi timeout không rõ, đọc lại trạng thái theo key trước khi quyết định tạo bản ghi mới.
- Không coi `MERGE` là giải pháp end-to-end exactly-once nếu có side effect ở hệ khác.

## 5. @Relationship: ánh xạ cạnh có hướng

Khác JPA, một field relationship trong SDN không chỉ là foreign key. Nó biểu diễn **mẫu cạnh có type và hướng** trong graph. Ví dụ ta mở rộng `UserNode` ở mục 3 để lưu những người mà user đang theo dõi.

### 5.1. Cạnh outbound từ User

Thêm field sau vào class `UserNode` ở mục 3:

```java
import java.util.HashSet;
import java.util.Set;
import org.springframework.data.neo4j.core.schema.Relationship;

@Relationship(
    type = "FOLLOWS",
    direction = Relationship.Direction.OUTGOING
)
private Set<UserNode> following = new HashSet<>();
```

Khi `u42.following` chứa `u51`, relationship tương ứng có hướng:

```cypher
(:User {uid:'u-42'})-[:FOLLOWS]->(:User {uid:'u-51'})
```

`OUTGOING` được xác định **từ node chứa field** (u-42) tới node được tham chiếu (u-51). Tên field Java `following` là tên trong object model, còn type lưu trong Neo4j là `FOLLOWS` theo `type = ...`. Đổi tên field không nhất thiết phải đổi relationship type.

### 5.2. Incoming là quan hệ nhìn từ đầu còn lại

Nếu một use case cần xem ai theo dõi user, có thể định nghĩa:

```java
@Relationship(
    type = "FOLLOWS",
    direction = Relationship.Direction.INCOMING
)
private Set<UserNode> followers = new HashSet<>();
```

Nó match:

```cypher
(follower:User)-[:FOLLOWS]->(thisUser:User)
```

**Không bắt buộc** khai báo cả `following` và `followers` trên cùng class. Nếu làm vậy, object graph hai chiều có thể phình lớn, tạo cycle khi serialize JSON và phức tạp khi save. Nên chỉ ánh xạ những relationship mà aggregate cần, còn chiều truy vấn khác có thể lấy bằng repository/query trả DTO.

### 5.3. Hướng không phụ thuộc tên field

| Field ở User | Annotation | Neo4j pattern |
|---|---|---|
| `following` | `OUTGOING, "FOLLOWS"` | `(thisUser)-[:FOLLOWS]->(other)` |
| `followers` | `INCOMING, "FOLLOWS"` | `(other)-[:FOLLOWS]->(thisUser)` |
| `authoredArticles` | `OUTGOING, "AUTHORED"` | `(thisUser)-[:AUTHORED]->(article)` |
| `taggedArticles` ở Topic | `INCOMING, "TAGGED_WITH"` | `(article)-[:TAGGED_WITH]->(thisTopic)` |

Khi schema graph đổi hướng relationship, cần sửa **truy vấn Cypher, annotations, data migration và tests**. Không thể chỉ thay chữ “incoming/outgoing” trong Java rồi giả định các cạnh lưu trong Neo4j được đảo hướng tự động.

### 5.4. Quan hệ một-một và một-nhiều

SDN có thể ánh xạ field tham chiếu một target hoặc một collection targets:

```java
// Một author profile cụ thể (khi nghiệp vụ xác định chỉ một cạnh).
@Relationship(type = "HAS_PROFILE")
private ProfileNode profile;

// Nhiều chủ đề mà article thuộc về.
@Relationship(type = "TAGGED_WITH")
private Set<TopicNode> topics = new HashSet<>();
```

Ví dụ là những trường **minh họa thêm vào các entity tương ứng**, không phải code hoàn chỉnh đứng độc lập. Một Java field đơn không tự tạo **database uniqueness constraint** rằng mọi source chỉ được có một cạnh loại đó; nếu writer khác tạo thêm cạnh bằng Cypher, graph có thể chứa nhiều relationship mà Java model không biểu diễn được như một giá trị đơn. Cần xác định invariant và kiểm soát tại đường ghi/transaction phù hợp.

Tương tự, `Set<TopicNode>` không bảo đảm duy nhất dựa trên business identity nếu `equals/hashCode` viết sai hoặc có hai entity objects đại diện cùng node. Database constraint, định danh và cách quản lý collection phải nhất quán.

### 5.5. Những quan hệ không cần map vào entity

Giả sử API cần tìm gợi ý bạn bè trong ba hop:

```cypher
MATCH (u:User {uid: $uid})
MATCH p = (u)-[:FOLLOWS*1..3]->(candidate:User)
WHERE candidate.tenantId = $tenantId
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN candidate.uid AS uid, min(length(p)) AS hopCount
ORDER BY hopCount ASC, uid ASC
LIMIT $limit;
```

Không cần viết `Set<UserNode> following` rồi **tải ba lớp User objects vào RAM** chỉ để tính recommendation. Query trực tiếp trả `uid/hopCount` thường có phạm vi, projection và performance rõ hơn. Neo4j hỗ trợ query graph tại database; SDN entities không thay thế Cypher cho traversal có điều kiện.

## 6. @RelationshipProperties, @TargetNode và @RelationshipId

Một cạnh có thể mang thông tin nghiệp vụ. Ví dụ:

```cypher
(:User {uid:'u-42'})
  -[:FOLLOWS {
      followedAt: datetime('2026-11-29T08:30:00Z'),
      notificationLevel: 'ALL'
    }]->
(:User {uid:'u-51'})
```

Chỉ khai báo `Set<UserNode> following` là đủ để biểu diễn **sự tồn tại cạnh**, nhưng muốn đọc/ghi các properties như `followedAt` và `notificationLevel` thì nên dùng class đại diện relationship.

### 6.1. Định nghĩa relationship properties class

```java
import java.time.ZonedDateTime;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class FollowLink {
    @RelationshipId
    @GeneratedValue
    private Long id;

    @TargetNode
    private UserNode followed;

    private ZonedDateTime followedAt;

    private String notificationLevel;

    protected FollowLink() {}

    public FollowLink(
            UserNode followed,
            ZonedDateTime followedAt,
            String notificationLevel) {
        if (followed == null) {
            throw new IllegalArgumentException("Target user required");
        }
        this.followed = followed;
        this.followedAt = followedAt;
        this.notificationLevel = notificationLevel;
    }

    public UserNode getFollowed() { return followed; }
    public ZonedDateTime getFollowedAt() { return followedAt; }
    public String getNotificationLevel() { return notificationLevel; }
}
```

Ý nghĩa:

- `@RelationshipProperties`: class chứa dữ liệu của **cạnh**, không phải một `@Node` độc lập.
- `@TargetNode`: chỉ rõ node đích mà relationship nối đến.
- `@RelationshipId`: chỗ SDN giữ nhận diện của relationship đã được lưu; thường dùng cùng `@GeneratedValue` theo mapping được hỗ trợ.
- Các field còn lại như `followedAt` và `notificationLevel`: relationship properties.
- `Long id` ở đây là **ID phục vụ mapping của cạnh**, không nên expose làm ID bền vững qua API/event. Đối với trường hợp yêu cầu business identity bền vững cho cạnh, xem phần 9.

**Cẩn thận với tên import:** `@RelationshipId` không phải `@Id` của node. Không đánh dấu `FollowLink` thành `@Node` chỉ để có một ID; nếu muốn quan hệ tự nó là entity có lifecycle độc lập phức tạp, cần cân nhắc mô hình **reified relationship** (node trung gian) như một quyết định domain riêng.

### 6.2. Thay field relationship trên source

Trên class `UserNode`, sử dụng **một trong hai kiểu biểu diễn**, không đăng ký đồng thời hai field `FOLLOWS OUTGOING` có ngữ nghĩa chồng chéo:

**Phiên bản A — không cần thuộc tính cạnh:**

```java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<UserNode> following = new HashSet<>();
```

**Phiên bản B — cần thuộc tính cạnh:**

```java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<FollowLink> following = new HashSet<>();
```

Ở phiên bản B, mỗi `FollowLink` chứa `@TargetNode UserNode` và properties riêng. Khi lưu graph, mối quan hệ có các property tương ứng. **Không đặt cả A và B lên cùng entity** để tránh hai đường mapping cùng relationship type không được quản lý rõ.

### 6.3. Một class relationship không tự chứa source node

`FollowLink` có `@TargetNode followed`, nhưng **nguồn của cạnh là `UserNode` đang sở hữu field `following`**. Vì vậy:

```text
UserNode(u-42).following chứa FollowLink(target=u-51)
    => (u-42)-[:FOLLOWS { ... }]->(u-51)
```

Không cần thêm một `@SourceNode` tương tự vào class relationship; mô hình mapping của SDN xác định source qua property `@Relationship` trên owner entity.

### 6.4. Trường hợp một node có nhiều relationship cùng type và target

Neo4j cho phép nhiều relationships có cùng type và cùng hai endpoints về mặt cấu trúc. Ví dụ hai cạnh `FOLLOWS` của u-42 đến u-51 có thể tồn tại nếu writer chạy `CREATE` hai lần. Nếu domain quy định **một user chỉ follow một user một lần**, cần:

1. Định nghĩa business identity của relation, ví dụ tuple `(tenantId, followerUid, followedUid)`.
2. Đảm bảo nodes có unique business ID.
3. Chọn thao tác `MERGE`/transaction phù hợp khi tạo cạnh; kiểm soát race và cân nhắc constraint trên relationship property nếu phiên bản/edition hỗ trợ.
4. Viết integration test với concurrent requests, duplicate retries.

`@RelationshipId` phục vụ **nhận diện cạnh đã được map**, không tự cấm tạo hai cạnh `FOLLOWS` tương đương về nghĩa. Không dùng internal ID để phát hiện “người A đã follow B” khi retry.

### 6.5. Khi nào nên dùng node trung gian?

Nếu quan hệ có lịch sử, trạng thái workflow, nhiều actor hoặc cần tham chiếu từ các relationship khác, một node có định danh nghiệp vụ riêng có thể phù hợp:

```text
(:User)-[:MADE_REQUEST]->(:FollowRequest {requestId, state, createdAt})
(:FollowRequest)-[:TARGETS]->(:User)
```

Tuy nhiên, cách này tăng số node/hop, thay đổi query/index và vòng đời. Với `FOLLOWS` đơn giản có `followedAt`, `@RelationshipProperties` thường là biểu diễn tự nhiên hơn.

## 7. Relationship collection và vòng đời của graph khi save

Một khác biệt lớn với thao tác cập nhật một document theo ID trong MongoDB là **SDN có thể phải đồng bộ các quan hệ của aggregate graph** khi gọi repository `save(...)`. Các quan hệ được map, trạng thái loaded/unloaded và cách SDN xây query save đều ảnh hưởng thao tác thực tế.

### 7.1. Một danh sách relationship không phải “chỉ là JSON field”

Ví dụ:

```java
UserNode user = repository.findById("u-42").orElseThrow();
// Giả sử repository đã load một aggregate có following
// được map đầy đủ theo query/metadata đang dùng.
user.getFollowing().clear();
repository.save(user);
```

Code là **ví dụ minh họa**: `getFollowing()` chỉ tồn tại nếu entity được mở rộng với field/method tương ứng ở mục 5 hoặc 6. Nếu collection thực sự đại diện tập relationship mà SDN đang quản lý, việc xóa phần tử rồi save **có thể khiến các cạnh tương ứng bị xóa trong graph**. Không được coi thao tác này là “chỉ sửa collection Java tạm thời”.

Rủi ro đặc biệt lớn khi:

- Một custom `@Query` chỉ trả **một phần** relationships.
- API load 10 followers đầu bằng paging rồi lưu nguyên entity như “trạng thái đầy đủ”.
- Entity được tạo mới từ HTTP DTO chỉ có `uid` và vài properties rồi `save` như toàn bộ aggregate.
- Hai request load cùng graph, mỗi request sửa một nhóm edge, sau đó save dựa trên snapshot cũ.

**Semantics chính xác** (cạnh nào được load, giữ lại, xóa, khôi phục) phụ thuộc phiên bản SDN, mapping context và đường query, nên phải **kiểm thử trên database thật**. Nguyên tắc an toàn là **không dùng một entity load một phần để thay thế toàn bộ graph state**.

### 7.2. Cập nhật riêng property khác cập nhật cả aggregate

Nếu chỉ cần đổi display name, có thể dùng một **targeted Cypher update**:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
SET u.display_name = $displayName
RETURN u.uid AS uid;
```

Thao tác chỉ đặt property cụ thể của node, không tự duyệt hoặc đồng bộ `FOLLOWS`. Đây là lựa chọn phù hợp khi aggregate có rất nhiều relationships hoặc kết quả load được phân trang.

Đối chiếu:

| Tình huống | Cách thường cân nhắc |
|---|---|
| Tạo User nhỏ chưa có relationships | Repository `save` với business ID ổn định |
| Đổi một property User | Targeted Cypher hoặc update phù hợp repository |
| Tạo một relationship FOLLOWS | Targeted Cypher với lookup source/target và quy tắc idempotency |
| Thay đổi một thuộc tính trên cạnh | Match đúng relationship theo business identity rồi `SET r.property` |
| Lưu một aggregate nhỏ đã load đầy đủ | Repository save có thể phù hợp |
| Graph vài nghìn/millions relationships | Không serialize/load/save toàn graph; dùng query giới hạn |

### 7.3. Spring Data Neo4j không đồng nhất với JPA dirty checking

Đừng áp dụng máy móc:

```text
JPA: entity managed + change field + flush at commit.
Neo4j SDN: object graph + mapping/save query theo API SDN.
```

SDN có persistence state/mapping riêng, không phải Hibernate persistence context quản lý dirty checking giống JPA. Hãy xác định rõ **thao tác nào thực sự ghi database**, lifecycle transaction và query được gửi. Không dựa vào giả định “đổi field của object Java trong transaction là database tự lưu” khi chưa gọi API lưu phù hợp.

### 7.4. Cycle khi map quan hệ hai chiều

Đồ thị có thể có:

```text
u-42 -> u-51 -> u-90 -> u-42
```

Nếu mỗi `UserNode` chứa cả `following` lẫn `followers`, serialization hoặc debugging tự động (ví dụ Lombok `@Data` sinh `toString`/`equals`/`hashCode` theo mọi field) có thể đi vào cycle và gây stack overflow, hoặc kích hoạt ghi sâu không mong muốn.

Ưu tiên:

- Entity equality dựa trên ID bất biến đã cấp, tránh dereference relationship collections.
- Không đưa toàn relationship collections vào `toString()`.
- API response dùng DTO, không expose entity trực tiếp.
- Giới hạn trường được ánh xạ, truy vấn riêng những chiều cần dùng.
- Kiểm thử save/load ở graph có cycle, nhiều relationship và supernode.

## 8. Neo4jRepository: đọc và ghi entity theo khóa

Spring Data Neo4j có repository abstraction, cho phép triển khai các thao tác CRUD và một số truy vấn theo tên method. Đây là điểm khởi đầu phù hợp cho **entity có ranh giới truy cập tương đối nhỏ**, nhưng không phải thay thế hoàn toàn Cypher.

### 8.1. Định nghĩa repository

```java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface UserRepository extends Neo4jRepository<UserNode, String> {

    Optional<UserNode> findByUidAndTenantId(
        String uid, String tenantId);
}
```

Ở đây:

- `UserNode` là entity có `@Node("User")`.
- `String` là **kiểu Java của property `@Id`**, không phải kiểu ID nội bộ.
- `findById("u-42")` của repository tìm theo entity ID đã map.
- Method derived `findByUidAndTenantId` thể hiện predicate lookup theo hai properties; hiệu quả phụ thuộc constraint/index và mapping.

Với business ID toàn cục, `findById` có thể phù hợp cho thao tác quản trị nội bộ nhưng **không đủ cho authorization**. Một API đa tenant vẫn cần xác minh user thuộc tenant được phép, chẳng hạn bằng `findByUidAndTenantId` và kiểm tra principal ở application layer.

### 8.2. Tạo User có ID được cấp trước

```java
import java.util.UUID;

String uid = UUID.randomUUID().toString();
UserNode entity = new UserNode(uid, tenantId, "An");
UserNode saved = userRepository.save(entity);

if (!uid.equals(saved.getUid())) {
    throw new IllegalStateException("Unexpected identity change");
}
```

Ứng dụng gán ID **trước khi gọi save** và phải giữ ID ổn định trong một logical request. Trong một hệ có idempotency key, ID có thể được tạo một lần khi tiếp nhận command và được lưu theo command ID.

`save(entity)` là API lưu **entity graph theo mapping hiện hành**; không phải câu `INSERT IGNORE` luôn vô hại và không tự có tính “chỉ tạo nếu chưa có”. Uniqueness constraint, business state và concurrent writes vẫn cần thiết kế.

### 8.3. Repository có thể load cả relationship được map

Khi `UserNode` có field `following`, query/mapper của SDN có thể tải và ánh xạ relationships tùy trường hợp, depth/pattern và cấu hình. Không nên suy rằng:

```java
UserNode user = repository.findById(uid).orElseThrow();
```

luôn chỉ lấy đúng một node không có cạnh, hoặc luôn tải **mọi** cạnh trong graph. Kết quả phụ thuộc repository query, metadata, phiên bản SDN và cách traversal của mapping. Nếu user có nhiều follower hoặc một graph có cycle, phải xem query/metrics thật và cân nhắc tách read model.

### 8.4. Derived queries chỉ là một lớp tiện ích

Những truy vấn đơn giản như tìm User theo uid hoặc Article theo articleId có thể dùng tên method. Nhưng với:

- Tìm bạn bè hai/ba hop.
- Tính shortest path.
- Lọc quyền theo toàn path.
- Kiểm tra số relationship theo timestamp.
- Trả top-N bài theo mối quan hệ và score.

Cypher tường minh thường rõ ràng và dễ PROFILE hơn. **Đừng kéo toàn graph về Java rồi lọc** chỉ vì chưa biết cách viết `@Query`.

## 9. @Query và vai trò của định danh trong Cypher

Repository có thể dùng `@Query` cho graph patterns rõ nghĩa. Quan trọng: **Neo4j identity của node vẫn là business key/constraint**, không nên phụ thuộc vào ID nội bộ hoặc vị trí node trong kết quả.

### 9.1. Query một node theo tenant

```java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface UserLookupRepository
        extends Neo4jRepository<UserNode, String> {

    @Query("""
        MATCH (u:User {uid: $uid, tenantId: $tenantId})
        RETURN u
        """)
    Optional<UserNode> findNode(
        @Param("uid") String uid,
        @Param("tenantId") String tenantId);
}
```

Đây là ví dụ **chỉ trả node `u`**, không trả relationship columns. Nếu class UserNode có field `following`, kết quả map vào entity có thể **không phản ánh toàn bộ cạnh FOLLOWS hiện có**. Không dùng entity trả về từ query chỉ lấy node như một bản graph hoàn chỉnh rồi gọi `save` để “sửa một field” khi chưa kiểm thử chính xác tác động lên relationships.

### 9.2. Đọc ID của những người đang theo dõi

Nếu chỉ cần danh sách ID, một query projection giảm khối lượng mapping:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.uid AS followedUid
ORDER BY followedUid
LIMIT $limit;
```

Query này không cần tạo `UserNode` cho mỗi v, không cần mang toàn `following` trong root aggregate. Khi ánh xạ kết quả vào DTO/projection của repository, **hình dạng columns/aliases phải khớp kiểu kết quả** theo cơ chế SDN phiên bản đang dùng.

Đối với query khác domain, luôn parameterize `uid`, `tenantId` và `limit`. Không nối raw user input thành Cypher string, đặc biệt khi lọc theo ID, tên người hoặc đoạn tìm kiếm.

### 9.3. Đọc quan hệ có thuộc tính

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[r:FOLLOWS]->(v:User)
WHERE v.tenantId = $tenantId
RETURN v.uid AS followedUid,
       r.followedAt AS followedAt,
       r.notificationLevel AS notificationLevel
ORDER BY followedUid
LIMIT $limit;
```

Đối với read-only list API, có thể trả **DTO** thay vì toàn bộ `FollowLink` domain object. Relationship properties class có giá trị khi save/load aggregate cần thông tin trên cạnh; còn query projection trực tiếp thường nhẹ hơn cho một bảng hiển thị.

### 9.4. Không dùng internal ID làm khóa giữa các dịch vụ

Cypher có các hàm làm việc với ID/element ID do Neo4j cung cấp, nhưng chúng không phải business key vĩnh viễn:

```cypher
// Một request nghiệp vụ nên lookup bằng property có constraint.
MATCH (u:User {uid: $uid})
RETURN u.uid AS uid;
```

Đối với hệ có MongoDB orderId, Redis cache key và Cassandra event identity, **truyền business ID** giữa services. Nếu lưu `id(u)`/`elementId(u)` như một external foreign key lâu dài, thao tác delete/recreate/restore hoặc nâng cấp có thể làm identity mất ý nghĩa. Những ID nội bộ có ích trong phạm vi driver/query tương ứng nhưng không thay thế định danh của domain.

## 10. Neo4jClient: targeted Cypher thay vì lưu toàn graph

Spring Data Neo4j cung cấp `Neo4jClient` để chạy Cypher theo phong cách Spring, kết hợp mapping và transaction. Nó phù hợp khi cần **chạm chính xác một node hoặc relationship** mà repository aggregate save có thể quá rộng.

### 10.1. Cập nhật tên User không duyệt các cạnh

```java
import org.springframework.data.neo4j.core.Neo4jClient;

final class UserNameWriter {
    private final Neo4jClient neo4jClient;

    UserNameWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    void rename(String tenantId, String uid, String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Display name required");
        }

        neo4jClient.query("""
            MATCH (u:User {uid: $uid, tenantId: $tenantId})
            SET u.display_name = $displayName
            """)
            .bind(uid).to("uid")
            .bind(tenantId).to("tenantId")
            .bind(displayName).to("displayName")
            .run();
    }
}
```

Đoạn trên cập nhật **một property node**, không có lệnh xóa/ghi relationship. Tuy nhiên, khi MATCH không tìm thấy User, query không sửa gì; **không được coi thành công yên lặng là đã cập nhật đúng một node** nếu API cần phân biệt not-found. Có thể trả số node được match:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
SET u.display_name = $displayName
RETURN count(u) AS updatedCount;
```

Và kiểm tra `updatedCount == 1` ở Java. Nếu ứng dụng quan tâm quyền, hãy xác thực tenant/ownership trước và trong đường update, không cho caller tùy ý chọn UID của người khác.

### 10.2. Tạo một cạnh FOLLOWS có hướng

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
MATCH (to:User {uid: $toUid, tenantId: $tenantId})
WHERE from <> to
MERGE (from)-[r:FOLLOWS]->(to)
ON CREATE SET r.followedAt = datetime($followedAt),
              r.notificationLevel = 'ALL'
RETURN from.uid AS fromUid, to.uid AS toUid;
```

Điểm tốt của query:

- Match hai endpoints theo **business key** và cùng tenant trước.
- Không tạo node User ngầm khi UID chưa tồn tại.
- `WHERE from <> to` từ chối self-follow nếu domain cấm.
- `MERGE` thể hiện mong muốn không tạo cạnh mới khi pattern đã tồn tại.
- `ON CREATE` chỉ gán metadata khi cạnh mới được tạo; không ghi đè `followedAt` trên mỗi lần retry.

Giới hạn: **MERGE không tự hứa uniqueness trong mọi race** khi concurrent writers và schema không có cơ chế ràng buộc phù hợp. Cần kiểm thử đồng thời, uniqueness ở node, cơ chế transaction/idempotency theo business key và cân nhắc relationship key/constraint phù hợp nếu edition/phiên bản Neo4j hỗ trợ.

### 10.3. Xóa một cạnh, không xóa node

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
MATCH (to:User {uid: $toUid, tenantId: $tenantId})
MATCH (from)-[r:FOLLOWS]->(to)
DELETE r
RETURN count(r) AS removed;
```

`DELETE r` chỉ xóa **relationship đã match**, không xóa hai User nodes. Trong trường hợp có nhiều FOLLOWS giữa cùng hai endpoints, query có thể xóa nhiều cạnh; API cần quy định có chấp nhận xóa tất cả hay chỉ một business relationship được định danh.

Khi yêu cầu “bỏ follow” phải idempotent, việc không tìm thấy cạnh có thể được xem là trạng thái đích đã đạt, nhưng vẫn phải phân biệt **User không tồn tại** và **caller không có quyền** theo hợp đồng bảo mật.

### 10.4. Trả DTO từ Neo4jClient

```java
import java.util.Collection;
import org.springframework.data.neo4j.core.Neo4jClient;

record FollowedUser(String uid, String displayName) {}

final class FollowedUserReader {
    private final Neo4jClient client;

    FollowedUserReader(Neo4jClient client) {
        this.client = client;
    }

    Collection<FollowedUser> findFollowing(
            String tenantId, String uid, long limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }
        return client.query("""
            MATCH (u:User {uid: $uid, tenantId: $tenantId})
            MATCH (u)-[:FOLLOWS]->(v:User)
            WHERE v.tenantId = $tenantId
            RETURN v.uid AS uid, v.display_name AS displayName
            ORDER BY uid
            LIMIT $limit
            """)
            .bind(uid).to("uid")
            .bind(tenantId).to("tenantId")
            .bind(limit).to("limit")
            .fetchAs(FollowedUser.class)
            .mappedBy((typeSystem, record) ->
                new FollowedUser(
                    record.get("uid").asString(),
                    record.get("displayName").isNull()
                        ? null
                        : record.get("displayName").asString()))
            .all();
    }
}
```

Đây là cách map trực tiếp columns sang DTO nhỏ, không load `Set<UserNode>` và không trả `Node` raw. Tên methods/callback của `Neo4jClient` cần được dùng theo phiên bản Spring Data Neo4j trong dự án; ví dụ minh họa nhánh imperative, không dùng cho stack reactive nếu chưa chọn các API tương ứng.

### 10.5. Cảnh báo khi trộn repository save và targeted update

Một transaction/service có thể:

1. Load User và các relationships.
2. Dùng Cypher trực tiếp đổi thuộc tính/cạnh.
3. Sau đó gọi `userRepository.save(user)` với object đã load **trước bước 2**.

Điều này có nguy cơ **ghi đè trạng thái mới bằng state cũ** hoặc đồng bộ lại relationship collection theo snapshot cũ. Hãy chọn một phương pháp sở hữu rõ ràng cho từng command và quản lý version/concurrency. Nếu phải phối hợp hai kiểu API trong cùng transaction, cần tính lại aggregate state từ nguồn mới nhất hoặc dùng các guard có điều kiện.

## 11. Transaction, optimistic locking và kết quả không chắc chắn

Neo4j hỗ trợ transaction cho graph operations trong phạm vi database/topology được triển khai. Spring Data Neo4j tích hợp với Spring transaction management, cho phép gom các bước ghi Neo4j trong cùng một unit of work.

### 11.1. Dùng @Transactional đúng phạm vi

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.neo4j.core.Neo4jClient;

@Service
public class FollowService {
    private final Neo4jClient neo4jClient;

    public FollowService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public boolean follow(
            String tenantId,
            String fromUid,
            String toUid,
            String followedAtIso) {
        if (fromUid.equals(toUid)) {
            throw new IllegalArgumentException("Cannot follow oneself");
        }

        return neo4jClient.query("""
            MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
            MATCH (to:User {uid: $toUid, tenantId: $tenantId})
            WHERE from <> to
            MERGE (from)-[r:FOLLOWS]->(to)
            ON CREATE SET r.followedAt = datetime($followedAt)
            RETURN count(r) AS matched
            """)
            .bind(fromUid).to("fromUid")
            .bind(toUid).to("toUid")
            .bind(tenantId).to("tenantId")
            .bind(followedAtIso).to("followedAt")
            .fetchAs(Boolean.class)
            .mappedBy((typeSystem, record) ->
                record.get("matched").asLong() == 1L)
            .one()
            .orElse(false);
    }
}
```

Ví dụ là một transaction **chỉ với Neo4j**. Nó giả định ID và tenant đã được validate/ủy quyền trước khi gọi service. `true` chỉ cho biết pattern match/merge thành công tại thời điểm giao dịch; không có nghĩa một email notification hoặc một MongoDB record ở ngoài Neo4j cũng đã được ghi.

Nếu `false`, cần phân biệt source không tồn tại, target không tồn tại và caller không có quyền theo policy. Không trả raw lỗi “User B tồn tại ở tenant khác” cho một caller không được phép tra cứu User B.

### 11.2. Read-only transaction

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public UserSummary readSummary(String tenantId, String uid) {
    UserNode user = userRepository
        .findByUidAndTenantId(uid, tenantId)
        .orElseThrow(() -> new IllegalArgumentException("User not found"));
    return new UserSummary(user.getUid(), user.getDisplayName());
}
```

Đây là method minh họa nằm trong một Spring service có `userRepository` đã inject. `readOnly=true` truyền ý định chỉ đọc vào transaction infrastructure theo hỗ trợ của framework; không dùng nó thay thế database authorization hoặc kiểm soát query nặng.

### 11.3. Optimistic locking bằng @Version

Khi hai request load cùng User rồi cập nhật display name, có nguy cơ **lost update**:

```text
T1  A đọc name='An', version=4.
T2  B đọc name='An', version=4.
T3  A đổi name='Anh', lưu version=5.
T4  B đổi name='Bình', ghi đè nếu không kiểm tra version.
```

Spring Data cung cấp optimistic locking trên các entity/versions được hỗ trợ bằng annotation như:

```java
import org.springframework.data.annotation.Version;

// Thêm vào UserNode khi SDN version đang dùng hỗ trợ:
@Version
private Long version;
```

Với repository save do SDN quản lý, trường version có thể được kiểm tra/tăng theo cơ chế optimistic locking của framework; khi ghi trên version cũ, cần xử lý conflict thay vì coi thành công. **Phải kiểm tra API và behavior của phiên bản SDN**; đặc biệt không tự suy rằng `@Version` bảo vệ mọi đường ghi.

Quan trọng:

- Nếu **Cypher trực tiếp** thực hiện `SET u.display_name = ...` mà không kiểm tra version, nó có thể **bỏ qua optimistic locking của repository**.
- Nếu một writer khác không cập nhật version, phiên bản lưu có thể không phản ánh mutation đó.
- Optimistic locking của một User không tự bảo vệ bất biến trên nhiều User, Article hoặc những side effects bên ngoài Neo4j.
- Version là **cơ chế kiểm soát cạnh tranh**, không phải một lựa chọn “để query nhanh hơn”.

### 11.4. Conditional update với version trong Cypher

Khi muốn thao tác **targeted update** vẫn bảo vệ concurrency:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
WHERE u.version = $expectedVersion
SET u.display_name = $displayName,
    u.version = u.version + 1
RETURN u.uid AS uid, u.version AS newVersion;
```

Nếu không có row trả về, có thể là User không tồn tại hoặc version không khớp. Dịch vụ nên đọc lại/đối chiếu để trả lỗi `NOT_FOUND` hoặc `CONFLICT` một cách phù hợp, không tự retry vô hạn khi business intent đã cũ.

**Chỉ áp dụng mẫu này khi property version đang được quản lý thống nhất.** Nếu SDN mặc định có tên property khác hoặc chiến lược `@Version` riêng, phải đối chiếu và giữ cùng cơ chế. Không có bảo đảm đúng nếu một phần code tăng `u.version` còn phần khác update node nhưng quên version.

### 11.5. Timeout sau commit và idempotency

Giả sử Neo4j commit relationship, nhưng client Java timeout trước khi nhận ACK:

```text
T1  Java gửi FOLLOW(from=u-42,to=u-51,requestId=R42).
T2  Neo4j có thể đã commit FOLLOWS.
T3  Response mất do sự cố mạng.
T4  Java gửi lại R42.
```

Ứng dụng **không được suy ra “timeout nghĩa là chưa có cạnh”**. Một thao tác idempotent nên có business key ổn định; dùng MATCH/MERGE đúng pattern, constraint phù hợp và kiểm tra trạng thái hiện tại. Nếu còn side effect (notification, audit, event), cần receipt/outbox hoặc workflow có ID chống gửi lại.

Một callback transaction được retry bởi driver/framework có thể **chạy nhiều lần**; tuyệt đối tránh gửi email, gọi payment API hoặc ghi Redis counter không idempotent **bên trong callback retryable**.

### 11.6. Neo4j transaction không bao trùm các kho NoSQL khác

Một Spring method:

```text
Neo4j: MERGE relationship
MongoDB: save Order
Redis: SET cache
Cassandra: INSERT audit event
```

không tự có một **distributed ACID transaction** chỉ bởi annotation `@Transactional`. Transaction manager được chọn thường quản lý một resource; phối hợp nhiều kho cần thiết kế orchestration, outbox/saga, idempotent consumers và reconciliation theo đúng source of truth.

## 12. Uniqueness constraint và định danh ở mức database

Annotation là mô tả mapping trong Java. **Constraint Neo4j mới bảo vệ dữ liệu khi có nhiều writer và khi có truy cập trực tiếp ngoài SDN**.

### 12.1. Node identity constraint

Nếu UID toàn cục được lưu trên User:

```cypher
CREATE CONSTRAINT user_uid_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.uid IS UNIQUE;
```

Với Article và Topic:

```cypher
CREATE CONSTRAINT article_id_unique IF NOT EXISTS
FOR (a:Article)
REQUIRE a.articleId IS UNIQUE;

CREATE CONSTRAINT topic_tenant_slug_unique IF NOT EXISTS
FOR (t:Topic)
REQUIRE (t.tenantId, t.slug) IS UNIQUE;
```

Các constraint tạo điều kiện bảo vệ uniqueness ở database và có thể tạo index backing phù hợp cho lookup, nhưng chúng **không tự bảo đảm dữ liệu đầy đủ** nếu các property được phép thiếu. Khi muốn bắt buộc identity property hiện diện, cần cơ chế validation/constraint cho existence hoặc node key phù hợp Neo4j edition/phiên bản.

### 12.2. Vì sao uniqueness cần thiết với MERGE?

Xét hai requests:

```cypher
MERGE (u:User {uid: 'u-42'})
ON CREATE SET u.tenantId = 't-7';
```

Nếu không có uniqueness constraint, concurrent writes hoặc code tạo node qua `CREATE` có thể tạo các node có cùng business UID. `MERGE` **không phải unique constraint thay thế**. Khi constraint tồn tại, cuộc đua có thể dẫn tới **conflict/error ở một writer**, cần phân loại và xử lý; không tiếp tục như thể cả hai đều tạo một identity riêng.

Một ngoại lệ không phải lời giải: “tìm thấy hai nodes thì lấy node đầu tiên”. Điều này biến inconsistency thành behavior khó đoán và có thể làm relationship liên kết sai người.

### 12.3. Identity relationship không giống identity node

Đồ thị:

```cypher
(u1)-[r1:FOLLOWS]->(u2)
(u1)-[r2:FOLLOWS]->(u2)
```

có thể có hai relationship khác nhau cùng endpoints và type. `@RelationshipId` trong object `FollowLink` cho phép SDN nhận diện một cạnh trong quá trình mapping, **không tự cấm r1 và r2 cùng tồn tại**.

Nếu nghiệp vụ yêu cầu “một cặp follower–followed chỉ có một quan hệ”, lựa chọn gồm:

1. Giữ endpoint node identity với uniqueness constraints.
2. Dùng transaction/`MERGE` pattern được thiết kế rõ, kiểm thử concurrency và retry.
3. Nếu dùng relationship key riêng như `followKey`, tạo ràng buộc uniqueness tương ứng khi Neo4j edition/phiên bản hỗ trợ.
4. Xây cleanup/migration cho các duplicate edges đã tồn tại; constraint mới không tự dọn dữ liệu lỗi trước khi tạo.

### 12.4. Khi cần một cạnh có business ID

Một event có thể tham chiếu “mối quan hệ membership M42”, cần identity bền vững khi di chuyển qua Kafka, Cassandra và Neo4j. **Không dùng internal relationship ID** trong event. Có thể:

- Lưu một property `membershipId = 'M42'` trên relationship và enforce uniqueness khi có tính năng tương ứng.
- Hoặc mô hình membership là node `(:Membership {membershipId:'M42'})` nếu lifecycle, trạng thái, audit history và các kết nối khác khiến nó thực sự là aggregate độc lập.

Chọn dựa trên domain, không coi mọi relationship cần business ID hoặc mọi relationship props phải biến thành node.

## 13. Property mapping: kiểu dữ liệu và những gì không phải document

Neo4j property model khác MongoDB document. Một node có properties nhưng không phải một nested JSON object tùy ý chứa toàn bộ cấu trúc con:

```cypher
(:User {
  uid:'u-42',
  display_name:'An',
  interests:['java', 'graph'],
  createdAt: datetime('2026-11-29T08:00:00Z')
})
```

### 13.1. Kiểu property thông dụng

| Java/domain | Neo4j property thường dùng | Cần chú ý |
|---|---|---|
| `String` | String | UTF-8, độ dài, chuẩn hóa và indexing |
| `long`/`Long` | Integer | Không dùng internal ID làm business key |
| `double`/`Double` | Float | Không phù hợp tiền tệ cần chính xác thập phân |
| `boolean`/`Boolean` | Boolean | Phân biệt thiếu property với false |
| `String[]`/list kiểu đơn giản được hỗ trợ | Array/List property | Các giá trị phải phù hợp property value types của Neo4j |
| `LocalDate` | Date | Không có thời điểm/offset |
| `LocalDateTime` | LocalDateTime | Không chứa timezone |
| `ZonedDateTime` | DateTime | Có instant/zone theo representation được hỗ trợ |
| `BigDecimal` | Không nên giả định native decimal tùy ý | Quy định representation bảo toàn độ chính xác |
| Object graph nested tùy ý | Không tự là nested document property | Dùng node+relationship hoặc flatten conversion |

Chọn currency/minor units hoặc representation Decimal theo domain. Neo4j không có cùng tập kiểu BSON như MongoDB; dùng Double cho giá tiền chỉ vì property mapping đơn giản có thể gây sai số. Nếu ứng dụng phải lọc theo số tiền chính xác, cân nhắc lưu `priceMinorUnits` trong phạm vi `long` và `currency` như String (cùng quy tắc đã thống nhất với source).

### 13.2. @Property chỉ đổi tên property

```java
@Property("display_name")
private String displayName;
```

Annotation trên **không** biến field thành một node khác hoặc relationship. Nó đổi mapping property. Nếu database trước đây có `displayName` nhưng code mới đọc `display_name`, đó là **thay đổi schema**, cần migration và tương thích khi rolling deployment.

### 13.3. Null khác một giá trị mặc định

Trong Neo4j, property không có giá trị có hành vi khác với String rỗng hoặc số 0. Đừng lưu:

```text
priceMinorUnits = 0
```

chỉ vì một node cũ thiếu giá. Nếu giá không biết, nghiệp vụ phải quyết định dùng null/thiếu property, trạng thái `UNKNOWN` hoặc từ chối/migrate dữ liệu. Entity constructor/validation cần bảo vệ invariant; annotation mapping không tự đảm bảo mọi domain rule.

### 13.4. Complex values nên ánh xạ ra sao?

Nếu Java có:

```java
record Address(String city, String postalCode) {}
```

các lựa chọn:

- Flatten thành hai properties `addressCity`, `addressPostalCode` của User.
- Dùng cơ chế conversion/composite property mapping được Spring Data Neo4j hỗ trợ **khi cấu trúc đơn giản và nhất quán**, kiểm tra tên property và converter.
- Tạo `(:Address)` node và relationship nếu địa chỉ có identity, được chia sẻ, query quan hệ hoặc có lifecycle riêng.
- Lưu một String JSON khi đó thực sự là payload opaque; hiểu rằng Neo4j không tự index/query subfield như document mapping của MongoDB.

**Không bắt chước MongoDB embedded document bằng cách nhét object Java tùy ý vào một Neo4j property**; codec/mapping không tự xử lý mọi nested Map và list of objects.

### 13.5. Ngày giờ trên relationship

`FollowLink.followedAt` dùng `ZonedDateTime` trong ví dụ để có kiểu thời gian tương thích với Neo4j temporal values theo driver/mapping hiện đại. Nếu client gửi timestamp text:

```cypher
SET r.followedAt = datetime($followedAt)
```

thì cần validate ISO timestamp/zone theo chính sách. Không coi `LocalDateTime` không có timezone là cùng ngữ nghĩa với instant UTC. Với event ordering qua nhiều service, dùng revision/sequence ổn định khi cần, không dựa hoàn toàn vào đồng hồ mỗi JVM.

### 13.6. Serialization Java khác persistence mapping

Ba lớp độc lập:

```mermaid
flowchart LR
    A[HTTP JSON / Jackson] --> B[Application DTO/domain]
    B --> C[Spring Data Neo4j @Node/@Relationship]
    C --> D[(Neo4j nodes, edges, properties)]
```

Một `@JsonIgnore` trên Java class không thay thế authorization hoặc SDN mapping. Một `@Relationship` cũng không quyết định Jackson sẽ render graph như thế nào. Tách DTO và mapping, tránh lộ toàn node/cạnh có chứa data nhạy cảm.

## 14. Index, query plan và mô hình hóa đường đọc

Một `@Id String uid` định nghĩa ID cho SDN; **query performance và uniqueness ở Neo4j** vẫn cần schema phù hợp. Đối với graph nhiều triệu node, chọn **nút neo có index** trước khi mở rộng quan hệ thường là quyết định quan trọng.

### 14.1. Index phục vụ lookup source node

Ví dụ:

```cypher
CREATE CONSTRAINT user_uid_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.uid IS UNIQUE;

CREATE INDEX user_tenant IF NOT EXISTS
FOR (u:User)
ON (u.tenantId);
```

Query theo ID:

```cypher
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(other:User)
WHERE other.tenantId = $tenantId
RETURN other.uid AS followedUid
ORDER BY followedUid
LIMIT $limit;
```

Neo4j có thể dùng backing index của unique constraint trên `uid` để tìm rất ít source nodes rồi kiểm tra tenant và mở rộng FOLLOWS. Nhưng **có index không bảo đảm query chắc chắn dùng index**: planner cân nhắc predicate, statistics, graph cardinality và runtime. Với query chỉ lọc `tenantId`, một tenant rất lớn vẫn có thể tạo nhiều node dù index hỗ trợ tìm tenant.

### 14.2. PROFILE và EXPLAIN

```cypher
EXPLAIN
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(other:User)
RETURN other.uid;
```

`EXPLAIN` hiển thị kế hoạch dự kiến và không thực thi data query. `PROFILE`:

```cypher
PROFILE
MATCH (u:User {uid: $uid, tenantId: $tenantId})
MATCH (u)-[:FOLLOWS]->(other:User)
RETURN other.uid
LIMIT 20;
```

thực thi query và cung cấp runtime statistics khi được hỗ trợ. Chỉ dùng `PROFILE` cho read query phù hợp trong môi trường được cấp quyền; nó thực thi cả write query nếu bạn đưa vào.

Kiểm tra:

| Operator/khái niệm plan | Điều cần quan sát |
|---|---|
| `NodeUniqueIndexSeek` / index seek | Có lookup source bằng key chọn lọc không? |
| `NodeByLabelScan` / all nodes scan | Có quét nhiều node không cần thiết? |
| `Expand(All)` / relationship expansion | Từ một source tạo bao nhiêu rows? |
| `VarLengthExpand` | Path độ dài biến thiên có upper bound và fan-out hợp lý không? |
| `Filter` | Điều kiện tenant/status được áp sau bao nhiêu rows? |
| `Sort`, `Distinct`, `Aggregation` | Có materialize nhiều rows để trả vài kết quả không? |
| DB hits, rows và memory | Chi phí thực tế nằm ở lookup hay traversal? |

Một User được tìm bằng index nhưng có **10 triệu followers** vẫn có thể là supernode. Index chỉ giúp tìm gốc, không biến toàn bộ traversal thành O(1). Không mặc định query `LIMIT 20` sẽ không tốn nhiều công việc nếu cần sort/filter trước limit.

### 14.3. Query từ relationship không cần load object graph

Muốn tìm người được u-42 theo dõi nhiều nhất hai hop:

```cypher
MATCH (start:User {uid: $uid, tenantId: $tenantId})
MATCH p = (start)-[:FOLLOWS*1..2]->(candidate:User)
WHERE candidate.uid <> $uid
  AND all(n IN nodes(p) WHERE n.tenantId = $tenantId)
RETURN candidate.uid AS candidateUid,
       min(length(p)) AS minHops
ORDER BY minHops, candidateUid
LIMIT $limit;
```

Query không yêu cầu khai báo `@Relationship` hai lớp trên entity để Java tự traverse. Nó dùng Cypher xử lý graph và trả DTO. Nếu hướng relationship, tenant filter hoặc hop bound sai, việc SDN entity mapping “chạy được” không thể cứu tính đúng của query.

### 14.4. Tạo index không đồng nghĩa migration đã hoàn tất

Trước khi tạo unique constraint:

1. Thống kê duplicate business keys (nếu đã có dữ liệu).
2. Làm sạch identity, chuẩn hóa property name/type.
3. Triển khai migration index/constraint có quản lý phiên bản.
4. Kiểm tra schema object đã **online** trước khi dựa vào index.
5. Phân tích query plan/latency trước và sau migration.

Nếu dữ liệu đang có duplicate `User.uid`, tạo unique constraint có thể thất bại. Không tự sửa bằng cách xóa ngẫu nhiên một node, vì các relationships có thể đang nối đến cả hai bản ghi và cần quy trình merge/rewire theo business key.

## 15. Multi-tenancy, quyền truy cập và kiểm soát graph scope

Một trường `tenantId` trên User không tự tạo **tenant isolation** cho mọi graph path. Giả sử:

```cypher
(:User {uid:'u-42', tenantId:'t-7'})
  -[:FOLLOWS]->
(:User {uid:'u-88', tenantId:'t-8'})
```

Nếu policy cấm cross-tenant follow, cạnh trên là **dữ liệu không hợp lệ** dù cả hai nodes có unique UID. Một query neo ở User t-7 nhưng không lọc target vẫn có thể trả node của tenant t-8.

### 15.1. Bảo vệ ở đường ghi và đường đọc

Khi tạo cạnh:

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
MATCH (to:User {uid: $toUid, tenantId: $tenantId})
WHERE from <> to
MERGE (from)-[:FOLLOWS]->(to);
```

Đường ghi chỉ nối endpoints cùng tenant, trong trường hợp chính sách ứng dụng không cho cross tenant. Nhưng một hệ có nhiều writers, scripts hoặc admin tooling phải **tuân cùng invariant**. Không chỉ dựa vào một service duy nhất đã validate.

Khi đọc nhiều hop:

```cypher
MATCH (start:User {uid: $uid, tenantId: $tenantId})
MATCH path = (start)-[:FOLLOWS*1..3]->(candidate:User)
WHERE all(n IN nodes(path) WHERE n.tenantId = $tenantId)
RETURN DISTINCT candidate.uid AS uid
LIMIT $limit;
```

Filter `all(...)` hạn chế kết quả logic theo tenant, nhưng planner có thể phải expand qua một số path trước khi áp predicate. Vì vậy cần **tránh tạo cross-tenant edges tại nguồn**, không coi post-filter là biện pháp đầy đủ cho cả correctness lẫn performance.

### 15.2. @Id không phải authorization

`userRepository.findById(uid)` nhận ID hợp lệ và có thể tìm đúng User bất kể caller có quyền. Cần:

- Xác thực principal/tenant từ ngữ cảnh được tin cậy.
- Áp điều kiện tenant/ownership vào query.
- Kiểm soát những loại relationship được phép đọc/ghi.
- Trả projection theo quyền, không serialize raw entity graph.
- Có Neo4j role/privilege/network controls tương ứng edition và deployment.

Không để HTTP client truyền một `tenantId` tùy ý rồi coi nó là bằng chứng được phép đọc tenant đó.

### 15.3. Dữ liệu nhạy cảm trên relationship

Một cạnh `(:User)-[:HAS_ACCESS {scope, grantedBy}]->(:Resource)` có thể chứa thông tin phân quyền hoặc nguồn cấp quyền. Khi trả `FollowLink` hoặc `UserNode`, không mặc định mọi property đều được gửi ra API.

Với quyền truy cập, không dùng một graph projection có thể trễ để quyết định cấp quyền tài chính/bảo mật nếu yêu cầu phải **thu hồi có hiệu lực ngay**. Cần nguồn có thẩm quyền và consistency contract rõ ràng.

### 15.4. Cypher injection và dynamic labels/types

Đúng:

```java
client.query("""
    MATCH (u:User {uid: $uid, tenantId: $tenantId})
    RETURN u.display_name AS name
    """)
    .bind(uid).to("uid")
    .bind(tenantId).to("tenantId")
    .fetch()
    .one();
```

Sai:

```java
// Phản mẫu: nối input trực tiếp vào query.
String query = "MATCH (u:User {uid:'" + uid + "'}) RETURN u";
```

Không nối tên label, relationship type hoặc số hop không giới hạn do client cung cấp. Nếu yêu cầu dynamic traversal, chỉ chọn từ các **query templates/type allowlists** đã kiểm tra, giới hạn depth và quyền. Khả năng dynamic labels/types của Cypher phụ thuộc Neo4j version; đừng giả định mọi vị trí cú pháp đều hỗ trợ parameter substitution đơn giản.

## 16. Schema migration và tính tương thích khi đổi mapping

Đổi `@Node`, `@Property`, `@Id` hoặc `@Relationship(type=...)` **là thay đổi hợp đồng persistence**, không chỉ là refactor Java.

### 16.1. Đổi tên node property

Ví dụ từ:

```text
User.displayName
```

sang:

```text
User.display_name
```

Các bước nên làm:

1. Inventory dữ liệu cũ, writers/readers và các Cypher query ngoài SDN.
2. Triển khai reader tương thích với cả tên cũ/mới khi cần rolling upgrade.
3. Chuyển writers sang representation mới tại thời điểm có kiểm soát.
4. Backfill dữ liệu cũ với checkpoint, batching nhỏ và idempotency.
5. Thêm/đổi index/constraint cho property mới sau khi kiểm tra dữ liệu.
6. Xác minh count, giá trị, tenant và sự tồn tại các relationships.
7. Xóa nhánh đọc cũ/chỉ mục cũ khi không còn writer hoặc consumer phụ thuộc.

Không đặt `@Property("display_name")` rồi nghĩ Neo4j tự đổi tên các property đã được lưu trước đó.

### 16.2. Đổi một node business ID

Nếu `uid` dùng làm khóa ở Redis cache, MongoDB foreign reference, Cassandra event và Neo4j graph, việc đổi nó có thể ảnh hưởng **toàn hệ thống**. Đừng dùng `SET u.uid = $newUid` một cách tùy tiện mà không quản lý mapping:

- Idempotency receipt/event key có thể dùng UID cũ.
- Graph relationships vẫn nối đến cùng node nhưng các consumers theo UID cũ không tìm được.
- Unique constraint có thể phát sinh conflict nếu UID mới đã tồn tại.
- Các Java entity được load trước khi đổi UID có state identity cũ.

Một business identity tốt thường **bất biến**. Nếu sản phẩm cần đổi tên hiển thị hoặc external handle, giữ một UID nội bộ ổn định và tách property có thể sửa.

### 16.3. Đổi relationship type hoặc hướng

Chuyển:

```cypher
(a)-[:FOLLOWS]->(b)
```

thành:

```cypher
(b)-[:FOLLOWED_BY]->(a)
```

không chỉ sửa `@Relationship(type=...)`. Cần migrate graph relationship data, cập nhật Cypher query, derived read models, API contract và tests. Với rolling deployment, phải quản lý tương thích giữa version cũ/mới để tránh **hai types cùng tồn tại** hoặc writer cũ tái tạo edge đã migrate.

### 16.4. Nếu Neo4j là projection từ hệ khác

Ví dụ MongoDB Order là nguồn chính; Neo4j chứa:

```text
(:User {uid})-[:PLACED]->(:Order {orderId})
```

Outbox event có business ID và revision; consumer Neo4j tạo node/cạnh theo ID, rồi có thể rebuild từ nguồn khi projection mất. Khi đó:

- Không lưu MongoDB ObjectId hay Neo4j internal ID như một khóa chung tùy tiện.
- Chọn một **external business ID** có ngữ nghĩa rõ, không đổi sau retry.
- Consumer xử lý duplicate/out-of-order event; tránh event cũ ghi ngược thuộc tính/cạnh mới.
- API phân biệt “Order không có trong source” với “Neo4j projection chưa cập nhật”.
- Không dùng transaction Spring Neo4j như bằng chứng MongoDB và graph đã commit cùng lúc.

### 16.5. Khi version cũ và mới cùng chạy

Một thời gian có thể có:

```text
Version A: @Relationship(type="FOLLOWS")
Version B: @Relationship(type="IS_FOLLOWING")
```

Nếu hai version cùng ghi, dữ liệu có thể tách làm hai loại relationship. Cần kế hoạch expand–migrate–contract, quan sát số cạnh theo type và ngừng writer cũ trước khi xóa schema cũ. Với graph lớn, backfill/rewire có thể tạo nhiều log/transaction và chạm supernodes; giới hạn batch, timeout và sử dụng công cụ migration an toàn.

## 17. Kiểm thử Spring Data Neo4j: từ object đến graph thực

Unit test entity constructor và repository interface là chưa đủ. Phải chứng minh **Spring Data Neo4j thực sự lưu đúng labels, node properties, relationship type, chiều cạnh, relationship properties và ID** trên một Neo4j test instance.

### 17.1. Các tầng test

| Tầng | Nội dung | Giới hạn |
|---|---|---|
| Unit test domain | Validate UID, tenant, giá trị nullable, constructor | Không chứng minh mapping Neo4j đúng |
| Repository/mapping integration test | `@Node`, `@Id`, `@Property`, `@Relationship` và Cypher đọc lại | Cần database Neo4j và schema phù hợp |
| Relationship properties test | `@TargetNode`, `@RelationshipId`, property của cạnh | Cần kiểm tra chiều cạnh và duplicate khi save |
| Concurrency/transaction test | Duplicate node creation, optimistic locking, merge edges | Cần nhiều transactions và điều kiện race thực |
| Query plan/performance test | Index seek, expansion, supernode, payload | Test graph nhỏ không dự đoán được production |
| Fault-injection test | Network timeout, commit outcome unknown, driver retry | Cần test environment kiểm soát sự cố |
| Cross-store workflow test | Outbox, Redis cache, Cassandra audit | Không thuộc một Neo4j transaction |

### 17.2. @DataNeo4jTest: không tự cấp Neo4j server

Với Spring Boot test slice trong phiên bản có hỗ trợ:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;

@DataNeo4jTest
class UserMappingTest {
    @Autowired UserRepository repository;
    @Autowired Neo4jClient neo4jClient;

    @Test
    void savesAssignedIdAndMappedPropertyName() {
        UserNode entity = new UserNode(
            "test-u-42", "test-tenant", "An");
        repository.save(entity);

        Object storedName = neo4jClient.query("""
            MATCH (u:User {uid:$uid, tenantId:$tenantId})
            RETURN u.display_name AS displayName
            """)
            .bind("test-u-42").to("uid")
            .bind("test-tenant").to("tenantId")
            .fetch().one().orElseThrow()
            .get("displayName");

        org.junit.jupiter.api.Assertions.assertEquals("An", storedName);
    }
}
```

Ví dụ minh họa Spring Boot 3.x test slice. Test cần Neo4j connection/test database **được cung cấp riêng** (chẳng hạn Testcontainers, Neo4j Test Harness hoặc instance test có cấu hình); `@DataNeo4jTest` **không tự dựng một Neo4j cluster**. Không chạy trên database production, và mỗi test phải dùng dữ liệu/transaction cleanup phù hợp để tránh ảnh hưởng lẫn nhau.

Nếu database test chưa tạo unique constraint `User(uid)`, test lưu một User có thể pass nhưng **chưa chứng minh chống duplicate concurrency**. Cần chạy schema migration/test setup trước khi test hành vi constraint.

### 17.3. Kiểm tra relationship direction bằng Cypher

Sau khi thêm method/field `following` theo **phiên bản A** mục 6 vào `UserNode`:

```java
// Thêm vào UserNode nếu dùng Set<UserNode> following:
public void addFollowing(UserNode target) {
    if (target == null) {
        throw new IllegalArgumentException("Target required");
    }
    this.following.add(target);
}
```

Một integration test có thể:

```java
UserNode u42 = new UserNode("test-u42", "test-tenant", "An");
UserNode u51 = new UserNode("test-u51", "test-tenant", "Bình");

repository.save(u51);
u42.addFollowing(u51);
repository.save(u42);
```

Sau đó **đọc lại graph bằng Cypher**, không chỉ dựa vào collection Java:

```cypher
MATCH (from:User {uid:'test-u42'})
MATCH (to:User {uid:'test-u51'})
RETURN EXISTS {
  MATCH (from)-[:FOLLOWS]->(to)
} AS correctDirection,
EXISTS {
  MATCH (to)-[:FOLLOWS]->(from)
} AS oppositeDirection;
```

Kỳ vọng `correctDirection = true` và `oppositeDirection = false` nếu fixture sạch, không có mối quan hệ khác. Thử đổi annotation sang `INCOMING` trong một branch/test riêng sẽ thể hiện sự khác biệt. Với version B (relationship properties), cần dùng `FollowLink` và assert `r.followedAt`/`r.notificationLevel` cũng như target.

### 17.4. Kiểm tra property của cạnh

Với variant `Set<FollowLink> following`, ứng dụng cần dùng `FollowLink(new UserNode(...), timestamp, "ALL")` và lưu source. Sau khi save, đọc:

```cypher
MATCH (from:User {uid: $fromUid, tenantId: $tenantId})
      -[r:FOLLOWS]->
      (to:User {uid: $toUid, tenantId: $tenantId})
RETURN count(r) AS relationCount,
       collect(r.notificationLevel) AS levels,
       collect(r.followedAt) AS followedAtValues;
```

Kỳ vọng đúng **một cạnh** khi domain cấm duplicates, và các property có giá trị mong muốn. Sau khi cập nhật link, xác minh SDN đã giữ đúng target và cập nhật property đúng cạnh, không tạo cạnh thứ hai với internal relationship ID mới.

**Trường hợp quan trọng:** nếu tạo một `FollowLink` mới với `@RelationshipId` null để “cập nhật cạnh cũ”, framework có thể xem đó là relationship mới. Cần thao tác trên link đã load hoặc dùng targeted Cypher match theo business identity, theo contract mapping của version đang sử dụng.

### 17.5. Ma trận test về định danh

| Ca kiểm thử | Kết quả cần chứng minh |
|---|---|
| Save User với UID trước khi ghi | UID không bị đổi sau save/read |
| Hai users cùng UID khi có constraint | Không cho tạo hai node khác nhau với cùng business identity |
| Hai tenants có externalUserId trùng | Không nhầm tenant nếu có UID toàn cục hoặc composite business constraint |
| Đổi displayName | UID và relationships giữ nguyên |
| Delete rồi recreate theo UID | Business semantics được định nghĩa, không coi internal ID cũ là còn hiệu lực |
| Relationship có `@RelationshipId` | Save/read lại giữ đúng target/properties |
| Cùng endpoints được follow hai lần | Hệ thống xử lý đúng business uniqueness, không tạo duplicate ngoài ý muốn |
| Retry tạo User sau timeout | Dùng lại logical UID/operation ID |
| Version cũ ghi với optimistic lock | Có conflict, không ghi đè yên lặng |
| Targeted Cypher update không dùng version | Test chứng minh guard cần được thêm nếu muốn optimistic lock |

### 17.6. Ma trận test về graph load/save

| Ca kiểm thử | Nguy cơ kiểm tra |
|---|---|
| User có 0 followers | Không crash/null cycle, DTO không tạo quan hệ giả |
| User có 10.000 followers | Không load/save toàn graph trong request đơn giản ngoài dự kiến |
| User có cycle FOLLOWS | Entity serialization không stack overflow |
| Query trả chỉ một node User | Không coi graph partial là aggregate đầy đủ rồi save |
| Query trả subset 10 cạnh | Lưu subset không làm mất cạnh chưa load |
| Hai request sửa hai cạnh khác nhau | Không dùng snapshot cũ làm mất update của nhau |
| Xóa một FOLLOWS | Chỉ cạnh mong muốn biến mất; hai User nodes còn |
| Đổi direction annotation | Test phát hiện chiều cạnh sai thay vì trả rỗng mà không điều tra |
| Có cross-tenant relationship lỗi | Đọc không lộ tenant khác; đường ghi không tạo mới |
| DTO API từ entity có relationships | Không lộ toàn graph, properties hoặc IDs nội bộ |

Một test quan trọng là **chạy chính xác luồng load → mutate → save mà production sẽ dùng**; không chỉ chạy query Cypher khác rồi kết luận cơ chế graph synchronization của SDN đã an toàn.

### 17.7. Test concurrency và hiệu năng

Tạo hai transactions đồng thời:

```text
T1: load User version=3, sửa displayName='A'.
T2: load User version=3, sửa displayName='B'.
T1: save -> thành công version=4.
T2: save -> phải phát hiện conflict nếu có optimistic locking.
```

Với relationship:

```text
T1: FOLLOW u-42 -> u-51.
T2: FOLLOW u-42 -> u-51.
```

Nếu business cho phép một cạnh duy nhất, kiểm tra **số edges sau hai commits**, không chỉ trả status 200. Khi dùng MERGE, concurrency/uniqueness semantics phải được kiểm tra trên server/edition đang dùng.

Với graph có supernode, benchmark `findById`, query DTO và save aggregate riêng biệt. Đo latency p95/p99, số node/cạnh được load, memory, DB hits và kích thước response. Không dựa trên một graph test chứa ba nodes để suy hiệu năng với 10 triệu relationships.

## 18. Lỗi thường gặp và cách khắc phục

### 18.1. Lỗi mapping/type và schema

| Tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Entity thiếu `@Node` đúng label | Repository query không match graph mong muốn | So sánh label thật và mapping/migration |
| `@Id` lưu business UID nhưng query dùng internal ID | Lookup sai/không ổn định qua lifecycle | Dùng property UID có constraint |
| Dùng `@GeneratedValue Long` làm external ID | Identity có thể mất ý nghĩa sau recreate/restore | Chọn business ID ổn định |
| Chỉ dùng `@Id` mà thiếu uniqueness constraint | Concurrent writer có thể tạo duplicate node | DDL constraint và test concurrency |
| Dùng `@Relationship(INCOMING)` thay vì `OUTGOING` | Đọc sai hướng hoặc tạo cạnh ngược | Viết Cypher fixture + test chiều cạnh |
| `FollowLink` thiếu `@TargetNode` | Không có target mapping đúng | Tạo class relationship properties chuẩn |
| Nhầm `@RelationshipId` với business ID | Expose identifier không bền vững qua API | Lưu property business key riêng nếu cần |
| Đổi `@Property` mà không migrate dữ liệu | Property mới null/giá trị thiếu | Expand–migrate–contract |
| Lưu nested object như MongoDB document | Mapping sai property hoặc lỗi conversion | Flatten, conversion được hỗ trợ hoặc node+relationship |
| Tạo constraint trên dữ liệu duplicate | DDL thất bại | Inventory/dedup theo nghiệp vụ trước |

### 18.2. Lỗi graph save và concurrency

| Tình huống | Hậu quả | Hướng xử lý |
|---|---|---|
| Lưu lại entity chỉ được đọc một phần | Có nguy cơ đồng bộ/xóa cạnh ngoài ý muốn | Dùng targeted query hoặc load đầy đủ phạm vi quản lý |
| Dùng DTO request như toàn bộ entity graph để save | Field/relationship không được gửi có thể bị hiểu sai | Command DTO và thao tác theo use case |
| Đặt cả following và followers hai chiều không giới hạn | Object cycle, tải lớn, serialize sai | Một chiều mapping cần thiết hoặc query DTO |
| Lombok `@Data` trên graph entities | `equals/hashCode/toString` đi qua cyclic relations | Viết equality theo stable ID, không in graph |
| Hai writer cùng cập nhật object cũ | Lost update | `@Version` hoặc conditional Cypher với version |
| Cypher bypass version check | Optimistic locking của repository không bảo vệ | Cùng version policy ở mọi đường ghi |
| `MERGE` được coi là unique constraint | Duplicate under races/schema khác | Database constraint phù hợp, retry/conflict test |
| Retry tạo UID mới sau timeout | Logical command thành nhiều nodes | Giữ UID/operation ID ổn định |
| Gọi service khác trong callback retryable | Side effect bị thực thi nhiều lần | Outbox/operation receipt và transaction ranh giới rõ |

### 18.3. Lỗi truy vấn và vận hành

| Tình huống | Hậu quả | Hướng xử lý |
|---|---|---|
| Fetch toàn User graph chỉ để trả displayName | Tốn memory, CPU, network | Query/projection chỉ lấy property cần |
| Dùng `MATCH ... *` không giới hạn hops | Path explosion | Bounded traversal/timeout |
| Chỉ có index trên source rồi coi mọi traversal rẻ | Supernode làm expansions rất lớn | PROFILE, giới hạn quan hệ, read model riêng |
| Filter tenant chỉ trên node gốc | Có thể traverse sang tenant khác | Tenant invariant ở read/write paths |
| Trả raw entity trong REST | Cycle, lộ properties nhạy cảm | DTO/schema projection |
| Nối input vào Cypher | Injection và query plan không ổn định | Parameters, allowlists |
| Không xác định database/session | Query nhầm database môi trường | Cấu hình routing/database rõ |
| Test chỉ với mock repository | Không phát hiện mapping direction/constraint | Neo4j integration tests |
| Tưởng Neo4j transaction bao gồm Redis/MongoDB | Cross-store inconsistency | Source of truth, outbox, saga |

## 19. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1 — @Node và business identity

Thiết kế `UserNode` chứa `uid` (định danh toàn cục), `tenantId`, `externalUserId`, `displayName` và `createdAt`.

1. Dùng `@Node("User")` và `@Id` đúng property.
2. Dùng `@Property("display_name")` để map tên hiển thị.
3. Tạo uniqueness constraints trên `uid` và cặp `(tenantId, externalUserId)`.
4. Viết repository tìm User theo `uid + tenantId`.
5. Chứng minh vì sao không nên dùng Neo4j internal ID làm external ID trong REST.
6. Giải thích điều gì xảy ra khi Java retry create với UID mới sau timeout.

### Bài tập 2 — Một chiều hay hai chiều @Relationship?

Graph có `(follower)-[:FOLLOWS]->(followed)`.

1. Thêm `@Relationship(type="FOLLOWS", direction=OUTGOING)` vào User.
2. Viết query Cypher kiểm chứng hướng từ A sang B.
3. Viết một query lấy inbound followers mà **không cần** thêm field incoming vào User class.
4. Giải thích khi nào thêm field `followers` gây object cycle.
5. Kiểm thử User có 100.000 inbound followers: vì sao trả DTO nhẹ thường tốt hơn load graph?

### Bài tập 3 — Relationship có properties

Quan hệ `FOLLOWS` có `followedAt`, `notificationLevel`:

1. Tạo class `FollowLink` dùng `@RelationshipProperties`.
2. Dùng `@TargetNode` để liên kết đến User đích.
3. Dùng `@RelationshipId` theo mapping SDN hiện hành.
4. Ghi một edge và đọc lại `r.followedAt`/`r.notificationLevel` bằng Cypher.
5. Đọc link, sửa notificationLevel rồi save; xác minh không tạo cạnh mới.
6. Thử retry tạo edge cùng cặp người dùng; xác định cách ngăn duplicate.

### Bài tập 4 — Repository save so với targeted Cypher

Một API chỉ đổi displayName của User có 50.000 followers:

1. Viết cách dùng repository `findById → setDisplayName → save`.
2. Viết cách dùng `Neo4jClient` chỉ `SET u.display_name`.
3. So sánh số node/edge được load, số Cypher operations, memory và p99.
4. Tạo một custom query chỉ trả node User mà không trả relationships; lưu lại object và kiểm tra tác động lên các edges trong phiên bản SDN bạn đang dùng.
5. Đề xuất rule khi nào dùng repository aggregate save, khi nào dùng targeted update.

### Bài tập 5 — Optimistic locking

Hai transactions cùng đọc User version 5 rồi sửa displayName:

1. Thêm `@Version` vào UserNode theo phiên bản SDN được chọn.
2. Ghi test concurrent update qua repository save.
3. Xác định exception hoặc kết quả conflict khi writer sau dùng version cũ.
4. Viết Cypher `MATCH ... WHERE u.version=$expectedVersion SET ...`.
5. Giải thích vì sao một `Neo4jClient SET` bỏ qua version khiến bảo vệ optimistic locking không còn đầy đủ.

### Bài tập 6 — Neo4j là projection của hệ nhiều kho

MongoDB giữ Order là source of truth; Neo4j lưu User–Order–Product graph; Redis cache trang gợi ý; Cassandra lưu audit events.

1. Chọn business IDs dùng xuyên bốn kho, không dùng Neo4j internal ID.
2. Thiết kế unique constraints cho User, Order, Product.
3. Thiết kế event từ outbox MongoDB có event ID/revision.
4. Viết Cypher consumer tạo node/edge với keys ổn định và chịu retry.
5. Nếu Redis/Neo4j bị lỗi sau khi MongoDB commit, mô tả reconciliation.
6. Vì sao `@Transactional` của Spring Data Neo4j không commit MongoDB và Cassandra cùng lúc?

### Bài tập 7 — Bảo mật và multitenancy

Hai User thuộc tenant khác nhau có `externalUserId='42'`:

1. Giải thích vì sao `@Id String externalUserId` có thể không phù hợp nếu chỉ unique theo tenant.
2. Đề xuất UID toàn cục và constraint `(tenantId, externalUserId)`.
3. Viết Cypher follow giới hạn cả hai endpoints cùng tenant.
4. Tạo thử một cạnh cross-tenant trong database test riêng; query đọc phải lọc toàn path.
5. Giải thích vì sao một filter `where uid = ...` chưa chứng minh caller có quyền.

### Bài tập 8 — Kiểm thử thực tế

Thiết lập Neo4j test database (có thể qua Testcontainers hoặc Test Harness) và viết tests:

1. Save User rồi query raw Cypher kiểm tra label và property `display_name`.
2. Tạo FOLLOWS cạnh outbound, assert chiều đúng.
3. Tạo `FollowLink` với relationship properties, đọc lại và sửa metadata.
4. Thử hai concurrent User creations với cùng UID và uniqueness constraint.
5. Thử save một entity load một phần rồi kiểm tra các relationships chưa load.
6. Chạy `EXPLAIN`/`PROFILE` trên graph có source indexed và supernode.
7. Kiểm thử retry idempotent và timeout sau mutation với fault injection phù hợp.

### Câu hỏi tự kiểm tra

1. `@Node` khác `@Entity` của JPA ở mô hình dữ liệu nào?
2. `@Id` của SDN có bắt buộc là internal Neo4j ID không?
3. Vì sao nên dùng UID do ứng dụng cấp khi cần ID xuyên MongoDB, Redis, Cassandra và Neo4j?
4. `@GeneratedValue` có luôn tạo business UUID ổn định không?
5. `@Property("display_name")` làm gì, và không làm gì?
6. `@Relationship(Direction.OUTGOING)` được hiểu từ node nào?
7. Khi nào cần `@RelationshipProperties` và `@TargetNode`?
8. `@RelationshipId` có tự bảo đảm FOLLOWS giữa hai User là duy nhất không?
9. `Set<UserNode> following` khác `Set<FollowLink> following` ở điều gì?
10. Khi nào một node trung gian đại diện membership/follow request là thiết kế tốt hơn cạnh đơn?
11. Vì sao lưu entity graph chỉ load một phần có thể rủi ro?
12. Nếu muốn đổi một property User, vì sao targeted Cypher có thể phù hợp hơn save toàn aggregate?
13. Nếu dùng `@Version` rồi cập nhật node bằng Cypher không kiểm tra version, điều gì xảy ra?
14. MERGE và unique constraint có cùng vai trò không?
15. Query `MATCH (u:User {uid:$uid})` có tự bảo đảm quyền tenant không?
16. Tại sao chỉ có index trên node bắt đầu chưa chắc làm traversal 3-hop rẻ?
17. Vì sao trả entity trực tiếp qua HTTP có thể gây cycle hoặc lộ dữ liệu?
18. Neo4jClient hỗ trợ gì so với Neo4jRepository?
19. Test mock repository có chứng minh relationship direction được lưu đúng không?
20. Khi database query timeout, có thể suy ra mutation chưa commit không?
21. Đổi label/property/relationship type có phải chỉ là refactor Java không?
22. Làm sao xử lý sự kiện trùng hoặc đến sai thứ tự khi Neo4j là projection?

## 20. Checklist triển khai và kết luận

### 20.1. Quy trình thiết kế từ domain đến graph

```mermaid
flowchart TD
    A[Xác định truy vấn và bất biến nghiệp vụ] --> B[Chọn node labels và loại relationships]
    B --> C[Chọn business IDs ổn định và tenant scope]
    C --> D[Tạo uniqueness constraints và indexes]
    D --> E[Ánh xạ @Node / @Id / @Property]
    E --> F{Cần properties trên cạnh?}
    F -->|Không| G[@Relationship tới target node]
    F -->|Có| H[@RelationshipProperties + @TargetNode + @RelationshipId]
    G --> I[Định nghĩa ranh giới load/save]
    H --> I
    I --> J[Repository hoặc targeted Cypher/Neo4jClient]
    J --> K[Transactions, version, idempotency]
    K --> L[Integration tests trên graph thật]
    L --> M[EXPLAIN/PROFILE, vận hành, migration]
```

### 20.2. Checklist trước khi đưa lên production

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Node có business ID bền vững chưa? | `@Id`/UID strategy, uniqueness constraint và test retry |
| Tenant identity có thể bị nhầm không? | UID toàn cục hoặc composite business constraint, tenant-scoped queries |
| Relationship type/hướng đúng chưa? | Cypher fixture kiểm tra `(source)-[:TYPE]->(target)` |
| Cạnh có properties quan trọng không? | `@RelationshipProperties` + `@TargetNode` + mapping/test ID |
| Một User có bao nhiêu neighbors? | Phân bố degree thực, giới hạn mapping/traversal |
| Có tránh serialize raw entity vào REST không? | DTO/projection và authorization tests |
| Có index phục vụ lookup không? | `SHOW INDEXES`, `EXPLAIN`/`PROFILE`, latency |
| Repository save có thể thay đổi những cạnh nào? | Test load–mutate–save trên graph có dữ liệu phụ |
| Có optimistic locking/guard không? | Test hai writers cùng version, targeted Cypher tương thích |
| Retry sau timeout có tạo duplicate không? | Stable operation ID, node/relationship uniqueness và reconciliation |
| Khi change schema thì xử lý dữ liệu cũ thế nào? | Expand–migrate–contract, checkpoint, rollback plan |
| Dữ liệu có nguồn chuẩn ở kho khác không? | Outbox/event revision và projection recovery |
| Lỗi transient/permanent được phân loại chưa? | Retry policy có giới hạn, metric và alert |
| Session/connection được quản lý đúng không? | Driver/template lifecycle theo Spring config, không tạo mới mỗi request |
| Có kiểm thử database thật không? | Node labels/properties, edge direction, concurrency và index behavior |

### 20.3. So sánh ba lựa chọn thường gặp

| Lựa chọn | Phù hợp khi | Nguy cơ nếu dùng sai |
|---|---|---|
| `Neo4jRepository<UserNode, String>` | CRUD aggregate có mapping rõ, graph nhỏ hoặc được kiểm soát | Save object graph load một phần làm đồng bộ relationship ngoài dự kiến |
| `@Query` trên repository | Query có pattern cụ thể và muốn tích hợp với repository | Entity result không có đủ relationships; mapping/projection sai |
| `Neo4jClient` targeted Cypher | Update một field/cạnh, read projection, traversal có bound | Bỏ qua optimistic locking/version nếu không tự guard |
| Neo4j Java Driver thuần | Cần kiểm soát transaction/session/routing ở mức thấp | Tự quản lý mapping/transaction/resource lifecycle nhiều hơn |

Không có một API luôn đúng cho mọi use case. Những **aggregate nhỏ** có thể hưởng lợi từ repository; những **quan hệ có số lượng lớn hoặc thay đổi thường xuyên** thường đáng cân nhắc targeted query; những bài toán graph sâu cần query/algorithm được PROFILE trên dữ liệu đại diện.

### 20.4. Phân biệt các loại “định danh”

Một số nhầm lẫn có thể gây lỗi nghiêm trọng:

- `@Id` xác định **entity identity trong SDN**, không tự tạo uniqueness toàn cluster nếu thiếu ràng buộc database.
- `@GeneratedValue` là một **cơ chế tạo ID**, không đồng nghĩa ID đó ổn định vĩnh viễn ở mọi backup, restore và môi trường.
- `@RelationshipId` giúp quản lý **cạnh đã được ánh xạ**, không đồng nghĩa uniqueness business relationship.
- `tenantId` là **thuộc tính phạm vi**, không tự thay authentication và authorization.
- `@Version` là cơ chế **optimistic concurrency** theo đường ghi có hỗ trợ, không phải transaction xuyên các loại datastore.
- `@Relationship` định nghĩa **type/hướng cạnh**, không phải chỉ một field Java được serialize vào node.

### 20.5. Kết luận

**Spring Data Neo4j chuyển một phần mô hình Java thành nodes và relationships, nhưng tính đúng của graph phải được bảo vệ đồng thời ở ba lớp: domain, mapping và database.** Hãy:

1. Dùng `@Node` cho entity graph, `@Id` gắn với **business identity ổn định** khi có thể, và tạo unique constraints/indexes cho lookup.
2. Dùng `@Relationship(type, direction)` đúng hướng; khi cần thuộc tính cạnh, dùng `@RelationshipProperties` và `@TargetNode`/`@RelationshipId` đúng vai trò.
3. Xác định **ranh giới graph được đọc và lưu**; tránh dùng entity không đầy đủ để thay thế toàn bộ aggregate.
4. Ưu tiên `Neo4jRepository` cho CRUD phù hợp, còn **Neo4jClient/Cypher** cho cập nhật một field/cạnh, graph traversal và projection có giới hạn.
5. Kiểm soát **concurrent writes, version, uniqueness, retry và idempotency**; timeout không phải bằng chứng chưa commit.
6. Bảo vệ **tenant, quyền truy cập, output DTO và giới hạn tài nguyên** khi mở rộng relationship.
7. Kiểm thử **graph thật** và query plan, không chỉ Java object; quản lý schema migration và downstream consumers khi đổi label/property/type.

Trong hệ thống sử dụng MongoDB, Redis, Cassandra và Neo4j, những khóa nghiệp vụ có hợp đồng rõ ràng cho phép kết nối dữ liệu qua các kho mà **không lệ thuộc vào internal ID của bất kỳ database nào**. Nếu Neo4j chỉ là projection, hãy cho phép rebuild, chống xử lý trùng và khai báo rõ độ trễ. Nếu Neo4j là nguồn có thẩm quyền cho một phần graph, đảm bảo schema constraints, transaction và truy vấn phù hợp với những bất biến đó.
