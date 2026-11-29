# Cô lập cache, lịch sử và bộ nhớ hội thoại theo phạm vi truy cập

## Vì sao phải cô lập dữ liệu theo phạm vi truy cập?

Một ứng dụng Retrieval-Augmented Generation (RAG) có thể lưu kết quả truy xuất, câu trả lời đã sinh và lịch sử hội thoại để giảm độ trễ, tiết kiệm chi phí hoặc duy trì ngữ cảnh giữa nhiều lượt hỏi. Những dữ liệu này thường chứa nội dung tài liệu nội bộ, thông tin khách hàng, dữ liệu nghiệp vụ hoặc phát biểu được tạo từ nguồn mà người dùng chỉ được phép xem trong một phạm vi nhất định.

Nếu cache dùng chung cho mọi người dùng, một request có thể nhận kết quả được tạo từ request trước của tenant khác. Nếu hai cuộc hội thoại dùng chung một khóa bộ nhớ, câu hỏi mới có thể nhận lịch sử của người khác. Nếu quyền truy cập thay đổi nhưng cache vẫn giữ kết quả cũ, hệ thống có thể tiếp tục trả nội dung đã bị thu hồi quyền.

Cần cô lập ba loại dữ liệu:

- **Cache:** bản sao tạm thời của query, kết quả retrieval, embedding, rerank hoặc câu trả lời.
- **Lịch sử hội thoại:** các lượt người dùng và trợ lý được lưu để tiếp tục một cuộc hội thoại.
- **Bộ nhớ hội thoại (chat memory):** phần lịch sử được đưa trở lại context cho lượt gọi model tiếp theo; trong Spring AI thường được quản lý qua ChatMemory và repository tương ứng.

Ba loại này có vòng đời và mục đích khác nhau, nhưng đều phải tuân theo cùng ranh giới truy cập của dữ liệu gốc. Trong module **SPRING_AI_RAG**, cô lập đúng giúp ngăn rò rỉ chéo tenant, người dùng và nhóm quyền; đồng thời bảo đảm câu trả lời từ cache hoặc lịch sử vẫn phù hợp với quyền hiện tại.

## Phạm vi truy cập là một phần của danh tính dữ liệu

Không nên xác định quyền truy cập chỉ bằng một tenant ID. Trong hệ thống thực tế, kết quả một người được phép xem có thể phụ thuộc vào:

- Tenant hoặc tổ chức.
- Người dùng hoặc service principal.
- Nhóm, vai trò và quyền được cấp.
- Quyền trên từng tài liệu hoặc từng bản ghi.
- Phân loại dữ liệu, dự án, môi trường hoặc vùng dữ liệu.
- Chính sách truy cập và phiên bản policy hiện hành.

Một request nên có một **access scope** được tạo từ danh tính đã xác thực và chính sách phía server. Ví dụ:

~~~java
import java.util.Set;

public record AccessScope(
        String tenantId,
        String subjectId,
        Set<String> groups,
        Set<String> roles,
        String policyVersion,
        String scopeFingerprint) {
}
~~~

Đây là kiểu dữ liệu do ứng dụng định nghĩa. Không lấy tenant, subject, role hoặc scope fingerprint từ body câu hỏi hay metadata do client tự gửi. Server lấy principal từ security context, tra cứu quyền hiện hành rồi tạo scope đã chuẩn hóa.

Scope fingerprint là định danh ổn định của tập quyền hiệu lực tại thời điểm tạo request. Nó có thể được tạo từ tenant, subject hoặc nhóm quyền, các phạm vi tài liệu được phép và phiên bản policy. Không nên đưa danh sách quyền thô hoặc thông tin định danh nhạy cảm vào cache key ở dạng dễ đọc.

Nếu quyền truy cập phụ thuộc vào từng tài liệu, scope tổng quát có thể chưa đủ. Khi đó cần kiểm tra ACL của từng Document tại thời điểm trả kết quả, hoặc dùng fingerprint phản ánh chính xác tập quyền liên quan. Không được giả định mọi người trong cùng tenant đều có cùng quyền.

## Phân biệt các lớp cache trong RAG

Một pipeline RAG có thể dùng nhiều cache. Mỗi loại cần khóa, TTL và điều kiện invalidation riêng.

| Loại cache | Dữ liệu được lưu | Rủi ro nếu thiếu scope |
|---|---|---|
| Embedding cache | Vector của một đoạn văn hoặc query | Có thể tiết lộ việc một nội dung nhạy cảm đã được xử lý; dùng chung key dễ nhầm namespace dữ liệu |
| Retrieval cache | Danh sách Document hoặc chunk ID | Có thể trả tài liệu tenant khác hoặc tài liệu đã bị thu hồi quyền |
| Rerank cache | Thứ hạng hoặc score của query và candidates | Có thể tái sử dụng kết quả cho candidate set hoặc quyền khác |
| Answer/response cache | Câu trả lời đã sinh | Có thể trả câu trả lời chứa dữ liệu của người dùng khác |
| Prompt/context cache | Prompt hoặc context đã ghép | Có thể tái sử dụng nội dung tài liệu ngoài phạm vi |
| Query rewrite cache | Query đã viết lại | Có thể lẫn lịch sử hội thoại hoặc thực thể riêng tư |

Không phải mọi cache đều cần cùng một khóa. Embedding của một văn bản công khai có thể được chia sẻ nếu chính sách dữ liệu cho phép và nội dung không phụ thuộc tenant. Retrieval và answer cache thường cần scope chặt hơn vì kết quả phụ thuộc quyền và dữ liệu được phép xem.

Cũng cần phân biệt cache của ứng dụng với cache nội bộ của provider. Nếu provider lưu hoặc tái sử dụng prompt/token ở hạ tầng riêng, ứng dụng cần xem chính sách dữ liệu và cấu hình của provider. Việc ứng dụng phân vùng Redis không tự kiểm soát vòng đời dữ liệu ở bên ngoài.

## Thiết kế cache key có đủ ngữ cảnh

Cache key phải đại diện cho mọi yếu tố có thể làm thay đổi kết quả. Với retrieval cache, các yếu tố thường gồm:

- Tenant và scope fingerprint.
- Query đã chuẩn hóa, cùng ngôn ngữ nếu ảnh hưởng kết quả.
- Bộ lọc metadata đã canonicalize.
- Phiên bản index/corpus và embedding model.
- Search mode, topK, similarity threshold và cấu hình retrieval.
- Phiên bản policy hoặc ACL nếu quyền thay đổi có thể ảnh hưởng tập kết quả.

Ví dụ cấu trúc logic:

~~~text
retrieval:
  tenant-scope=<scope-fingerprint>
  index=<index-version>
  embedding=<embedding-model-version>
  filter=<canonical-filter-hash>
  query=<normalized-query-hash>
  topK=<limit>
  config=<retrieval-config-version>
~~~

Với answer cache, cần thêm các yếu tố làm thay đổi nội dung sinh:

- Model ID và phiên bản provider/model nếu có.
- Prompt template và system instruction version.
- Generation options như output limit, temperature hoặc response format.
- Danh sách evidence ID cùng document version thực sự đưa vào context.
- Digest của context đã định dạng.
- Ngôn ngữ, locale và format đầu ra.
- Conversation scope hoặc digest của lịch sử nếu câu trả lời phụ thuộc hội thoại.

Không dùng riêng câu hỏi làm key cho answer cache. Hai người có thể hỏi cùng câu nhưng được phép xem các tài liệu khác nhau. Cũng không dùng riêng conversation ID mà bỏ qua tenant và quyền sở hữu cuộc hội thoại.

Để tránh lộ query hoặc ID nhạy cảm qua tên key, có thể dùng HMAC hoặc hash có khóa trên chuỗi key đã canonicalize. Hash chỉ làm mờ tên key; nó không thay thế mã hóa giá trị cache, phân quyền truy cập cache server hoặc kiểm tra quyền khi đọc kết quả.

## Không tin cache hit là còn quyền truy cập

Một cache hit chỉ cho biết có dữ liệu đã được lưu dưới khóa đó. Nó không chứng minh người dùng hiện tại vẫn có quyền xem dữ liệu.

Quyền có thể thay đổi giữa lúc cache được tạo và lúc được đọc: người dùng bị xóa khỏi nhóm, tài liệu chuyển sang phân loại cao hơn, tenant ngừng chia sẻ hoặc policy được cập nhật. Vì vậy, cache hit phải được đánh giá theo quyền hiện tại.

Một luồng an toàn:

1. Xác thực request và tạo AccessScope từ nguồn tin cậy.
2. Tạo cache key từ scope và cấu hình hiện hành.
3. Đọc cache.
4. Nếu có kết quả, kiểm tra lại quyền trên từng Document hoặc xác minh scope/policy version vẫn còn hiệu lực.
5. Loại bỏ hoặc từ chối kết quả không còn được phép.
6. Nếu cache miss hoặc dữ liệu không còn hợp lệ, truy xuất lại bằng filter hiện hành.
7. Chỉ lưu kết quả sau khi đã áp dụng authorization và kiểm tra provenance.

Ví dụ, cache retrieval nên lưu ID cùng metadata cần thiết để tra cứu lại hoặc lưu DTO có đủ thông tin ACL version. Nếu chỉ lưu chuỗi text đã ghép mà không giữ nguồn và định danh, ứng dụng khó kiểm tra quyền khi policy thay đổi.

TTL ngắn giúp giới hạn thời gian dữ liệu cũ tồn tại, nhưng TTL không phải biện pháp phân quyền. Một tài liệu bị thu hồi quyền vẫn có thể bị lộ trong khoảng TTL nếu hệ thống không kiểm tra lại access.

## Ví dụ service dùng retrieval cache theo scope

Ví dụ sau minh họa cấu trúc xử lý; các interface về cache, policy và retriever là thành phần của ứng dụng:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public class ScopedRetrievalService {

    private final RetrievalCache cache;
    private final AccessPolicy accessPolicy;
    private final ScopedRetriever retriever;
    private final RetrievalKeyFactory keyFactory;

    public ScopedRetrievalService(
            RetrievalCache cache,
            AccessPolicy accessPolicy,
            ScopedRetriever retriever,
            RetrievalKeyFactory keyFactory) {
        this.cache = cache;
        this.accessPolicy = accessPolicy;
        this.retriever = retriever;
        this.keyFactory = keyFactory;
    }

    public List<Document> retrieve(
            String query,
            AccessScope scope) {

        String key = keyFactory.create(query, scope);

        List<Document> cached = cache.get(key);

        if (cached != null) {
            List<Document> visible = cached.stream()
                    .filter(document ->
                            accessPolicy.canRead(scope, document))
                    .toList();

            if (visible.size() == cached.size()) {
                return visible;
            }

            cache.evict(key);
        }

        List<Document> fresh =
                retriever.retrieve(query, scope);

        accessPolicy.assertAllReadable(scope, fresh);
        cache.put(key, List.copyOf(fresh));

        return fresh;
    }
}
~~~

Các kiểu RetrievalCache, AccessPolicy, ScopedRetriever và RetrievalKeyFactory là abstraction do ứng dụng định nghĩa. Điểm quan trọng là scope được truyền rõ ràng đến retriever và policy được kiểm tra lại khi đọc cache. Trong thực tế, nếu một phần kết quả cache không còn quyền, thường nên loại bỏ toàn bộ entry và truy xuất lại thay vì âm thầm dùng phần còn lại, vì thứ hạng và độ bao phủ có thể đã thay đổi.

Không cho phép client chọn cache key hoặc truyền scope tùy ý. Cache key phải được tạo ở server từ query đã chuẩn hóa, quyền hiệu lực và phiên bản cấu hình.

## Cô lập lịch sử và ChatMemory

Lịch sử hội thoại có thể chứa câu hỏi, câu trả lời, dữ liệu người dùng cung cấp, trích đoạn tài liệu và kết quả tool. Nếu nhiều người dùng dùng chung một conversation key, nội dung có thể bị trộn giữa các cuộc hội thoại.

Spring AI cung cấp abstraction ChatMemory để thêm, lấy và xóa message theo conversation ID; ChatMemoryRepository là tầng lưu trữ có thể được triển khai bằng các backend khác nhau. Một số advisor như MessageChatMemoryAdvisor hoặc PromptChatMemoryAdvisor dùng conversation ID để lấy lịch sử cho request. Các abstraction này không tự động thay thế chính sách xác thực chủ sở hữu cuộc hội thoại của ứng dụng.

Cần áp dụng các quy tắc:

- Conversation ID từ client chỉ là tham chiếu, không phải bằng chứng quyền sở hữu.
- Mỗi lần đọc, thêm hoặc xóa lịch sử phải xác minh người gọi được phép thao tác trên conversation.
- Conversation phải gắn với tenant và owner hoặc nhóm chia sẻ đã được phê duyệt.
- Conversation key nội bộ cần được tạo từ thông tin đã xác thực, không nối trực tiếp chuỗi client gửi lên.
- Không dùng cùng memory namespace cho user, tenant hoặc môi trường khác nhau.
- Khi quyền thay đổi, lịch sử cũ có chứa dữ liệu nhạy cảm cần được lọc, vô hiệu hóa hoặc xóa theo policy.

Nếu ứng dụng hỗ trợ hội thoại chia sẻ trong nhóm, quyền đọc/ghi phải dựa trên membership và policy hiện hành. Không mặc định mọi thành viên tenant đều có quyền xem mọi conversation trong tenant.

## Tạo conversation key nội bộ

Một cách đơn giản là ánh xạ conversation ID công khai sang khóa nội bộ đã gắn tenant và chủ sở hữu. Ví dụ:

~~~java
public record ConversationOwner(
        String tenantId,
        String subjectId,
        String conversationId) {
}

public interface ConversationAccessService {

    ConversationOwner requireReadable(
            String publicConversationId,
            AccessScope scope);

    ConversationOwner requireWritable(
            String publicConversationId,
            AccessScope scope);
}
~~~

Service kiểm tra conversation tồn tại, thuộc tenant phù hợp và người gọi có quyền đọc hoặc ghi. Sau đó tạo key nội bộ bằng một hàm server-side:

~~~java
public class ConversationKeyFactory {

    public String create(ConversationOwner owner) {
        return "tenant/" + owner.tenantId()
                + "/subject/" + owner.subjectId()
                + "/conversation/" + owner.conversationId();
    }
}
~~~

Đây là ví dụ minh họa. Với hệ thống có ID nhạy cảm, nên dùng ID ngẫu nhiên không đoán được hoặc HMAC để tạo key nội bộ, tránh để thông tin định danh xuất hiện trực tiếp trong Redis key hoặc log. Key cần canonicalize và encode từng thành phần để tránh va chạm do ký tự phân cách.

Không dùng conversation ID làm authorization token. Kẻ gọi API có thể thử thay ID của cuộc hội thoại khác; server phải tra cứu owner và kiểm tra quyền trước khi tạo memory key.

## Kết nối với Spring AI ChatMemory

Trong Spring AI, ChatMemory thường thao tác theo conversation ID. Ứng dụng có thể xác minh conversation trước rồi truyền key nội bộ vào nơi advisor lấy memory.

Ví dụ ở mức service:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public class ScopedConversationMemoryService {

    private final ChatMemory chatMemory;
    private final ConversationAccessService accessService;
    private final ConversationKeyFactory keyFactory;

    public ScopedConversationMemoryService(
            ChatMemory chatMemory,
            ConversationAccessService accessService,
            ConversationKeyFactory keyFactory) {
        this.chatMemory = chatMemory;
        this.accessService = accessService;
        this.keyFactory = keyFactory;
    }

    public List<Message> read(
            String publicConversationId,
            AccessScope scope) {

        ConversationOwner owner =
                accessService.requireReadable(publicConversationId, scope);

        String internalKey = keyFactory.create(owner);
        return chatMemory.get(internalKey);
    }

    public void append(
            String publicConversationId,
            AccessScope scope,
            List<Message> messages) {

        ConversationOwner owner =
                accessService.requireWritable(publicConversationId, scope);

        String internalKey = keyFactory.create(owner);
        chatMemory.add(internalKey, messages);
    }

    public void clear(
            String publicConversationId,
            AccessScope scope) {

        ConversationOwner owner =
                accessService.requireWritable(publicConversationId, scope);

        String internalKey = keyFactory.create(owner);
        chatMemory.clear(internalKey);
    }
}
~~~

Ví dụ thể hiện việc kiểm tra quyền trước mỗi thao tác. Chữ ký chính xác của ChatMemory và Message có thể thay đổi theo phiên bản Spring AI; đối chiếu dependency đang dùng khi triển khai. Nếu advisor tự đọc và ghi memory trong quá trình gọi ChatClient, cần bảo đảm conversation ID được truyền cho advisor chính là internal key đã được server xác minh. Không truyền trực tiếp ID công khai của client vào advisor.

Một lựa chọn khác là bọc ChatMemory hoặc ChatMemoryRepository bằng adapter tenant-aware. Adapter phải xác thực scope từ request context hoặc nhận một key nội bộ đã được cấp phát; không nên dựa vào ThreadLocal không được quản lý xuyên qua asynchronous execution. Với xử lý bất đồng bộ, truyền scope tường minh qua message hoặc command.

## Cô lập memory repository và các bản sao lịch sử

Cô lập conversation key là điều kiện cần nhưng backend lưu trữ cũng phải được bảo vệ. Với Redis, database hoặc document store:

- Dùng namespace hoặc partition theo tenant khi phù hợp.
- Áp dụng ACL của backend để service chỉ truy cập vùng dữ liệu được cấp.
- Mã hóa dữ liệu lưu trữ và truyền tải theo yêu cầu hệ thống.
- Giới hạn quyền service account theo thao tác cần thiết.
- Dùng TTL theo chính sách lưu trữ hội thoại.
- Kiểm soát backup, replica, export và công cụ quản trị.
- Ghi audit cho thao tác đọc/xóa dữ liệu nhạy cảm khi cần.

Nếu dùng một bảng chung, mỗi bản ghi phải có tenant ID, owner hoặc access scope cùng conversation ID; truy vấn luôn phải kèm điều kiện phạm vi. Không lấy conversation ID làm điều kiện duy nhất. Index và unique constraint cũng cần phản ánh namespace để tránh hai tenant tạo cùng ID công khai gây ghi đè.

Nếu repository chỉ hỗ trợ khóa conversation ID, có thể dùng internal key đã namespaced. Tuy nhiên, vẫn phải xác minh quyền trước khi gọi repository; namespace không thay thế authorization.

## Lịch sử hội thoại không phải nguồn tri thức có quyền vô hạn

Một lượt trước có thể chứa Document được truy xuất khi người dùng còn quyền. Ở lượt tiếp theo, quyền có thể đã thay đổi hoặc tài liệu đã bị thu hồi. Nếu toàn bộ history được đưa trở lại prompt, nội dung nhạy cảm vẫn có thể xuất hiện dù retrieval hiện tại đã filter đúng.

Cần xác định rõ nội dung nào được lưu trong memory:

- Lưu câu hỏi và câu trả lời đã được kiểm tra.
- Hạn chế lưu toàn bộ context tài liệu nếu không cần cho tính liên tục.
- Nếu lưu citation hoặc evidence reference, giữ ID và version để có thể kiểm tra lại.
- Trước khi tái sử dụng evidence cũ, xác minh người dùng vẫn có quyền truy cập nguồn.
- Loại bỏ hoặc thay thế nội dung cũ không còn được phép dùng.
- Không coi lời assistant ở lượt trước là bằng chứng gốc; khi cần trả lời sự kiện, truy xuất lại nguồn có thẩm quyền.

Một cách thiết kế là lưu hội thoại cùng các source reference thay vì sao chép nguyên văn toàn bộ tài liệu. Khi lượt mới cần dùng lại bằng chứng, server resolve reference và kiểm tra quyền, phiên bản, trạng thái hiệu lực trước khi đưa Document vào context. Nếu không thể xác minh, bỏ reference hoặc truy xuất lại.

Memory cũng có thể chứa prompt injection do người dùng hoặc tài liệu trước đó đưa vào. Khi đưa history trở lại prompt, cần giữ vai trò message đúng, giới hạn nội dung và áp dụng quy tắc xử lý dữ liệu không đáng tin cậy. Không nâng nội dung user hoặc retrieved document thành system instruction.

## Cô lập answer cache theo evidence và hội thoại

Answer cache đặc biệt nhạy cảm vì lưu nội dung đã sinh. Cùng một câu hỏi có thể tạo câu trả lời khác nhau theo tenant, quyền, phiên bản tài liệu hoặc lịch sử hội thoại.

Một answer cache key cần xem xét:

~~~text
answer:
  access-scope=<scope-fingerprint>
  question=<normalized-question-hash>
  conversation=<conversation-context-digest>
  evidence=<ordered-document-version-digest>
  prompt=<prompt-version>
  model=<provider-and-model-version>
  options=<generation-options-hash>
  locale=<response-locale>
~~~

Nếu câu trả lời không phụ thuộc lịch sử, có thể bỏ conversation digest. Nếu có phụ thuộc, phải đưa một digest của phần history liên quan vào key hoặc không cache câu trả lời đó. Không dùng toàn bộ history thô làm key.

Cache answer cần lưu evidence references cùng metadata phiên bản để xác minh lại quyền khi cache hit. Nếu nguồn bị cập nhật hoặc ACL thay đổi, entry cần được invalidation hoặc kiểm tra lại. Câu trả lời cache không được xem là dữ liệu công khai chỉ vì nó đã được sinh ở một request trước.

Không cache response chứa dữ liệu cá nhân hoặc bí mật nếu chính sách sản phẩm không cho phép. Với một số tác vụ, chỉ cache retrieval IDs hoặc kết quả tính toán không nhạy cảm, rồi tạo câu trả lời mới trong scope hiện tại có thể an toàn hơn.

## Invalidation khi quyền, tài liệu hoặc policy thay đổi

Cache và memory có thể trở nên lỗi thời khi có thay đổi ở hệ thống nguồn. Cần định nghĩa sự kiện invalidation rõ ràng.

| Sự kiện | Dữ liệu cần xem xét |
|---|---|
| Người dùng rời nhóm hoặc đổi vai trò | Cache retrieval/answer và conversation memory phụ thuộc nhóm quyền |
| Tài liệu bị thu hồi hoặc đổi ACL | Retrieval cache, answer cache và evidence reference liên quan |
| Tài liệu có phiên bản mới | Retrieval cache và answer cache dùng phiên bản cũ theo policy |
| Policy truy cập thay đổi | Scope fingerprint và mọi entry phụ thuộc policy version |
| Người dùng xóa conversation | ChatMemory, repository record, cache liên quan và bản sao theo retention policy |
| Tenant đóng hoặc hết hợp đồng | Cache, history và dữ liệu lưu theo quy trình offboarding |
| Prompt hoặc model profile thay đổi | Answer cache nếu kết quả phụ thuộc prompt/model/options |

Có thể dùng version trong key để tránh tái sử dụng entry cũ, kết hợp event-driven eviction để giải phóng dung lượng. Versioning giúp cache miss khi policy thay đổi, nhưng không tự xóa dữ liệu nhạy cảm cũ khỏi storage; vẫn cần xóa hoặc chờ retention theo chính sách.

Đối với quyền thu hồi khẩn cấp, không dựa vào TTL. Cần có cơ chế vô hiệu hóa tức thời hoặc kiểm tra ACL tại thời điểm đọc. Với cache phân tán, phải xem xét độ trễ lan truyền invalidation và replica.

## Xử lý đồng thời và tính nhất quán

Nhiều request có thể cùng đọc/ghi một conversation. Nếu không có quy tắc đồng bộ, hai lượt hỏi đồng thời có thể ghi message sai thứ tự hoặc một request đọc history chưa đầy đủ.

Các biện pháp có thể áp dụng:

- Dùng version hoặc sequence number cho conversation.
- Tuần tự hóa thao tác append theo conversation khi thứ tự hội thoại quan trọng.
- Dùng optimistic locking hoặc transaction ở repository.
- Đặt idempotency key cho request có thể retry.
- Không dùng một list mutable dùng chung giữa các request.
- Khi cache miss đồng thời, dùng single-flight hoặc lock có phạm vi hẹp nếu cần tránh nhiều truy vấn lặp.
- Không giữ lock trong lúc chờ model lâu nếu có thể tách thao tác ghi.

Nếu hai request cùng một conversation được phép chạy song song, cần xác định thứ tự message dựa trên server timestamp hoặc sequence, không dựa vào thời điểm model trả lời. Một request chậm có thể hoàn tất sau request mới hơn; không nên để response cũ ghi đè trạng thái mới.

## Kiểm thử cô lập cache và conversation memory

Test bảo mật phải chứng minh dữ liệu không đi qua ranh giới scope, kể cả khi key hoặc ID trùng nhau.

Các trường hợp nên có:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Hai tenant hỏi cùng query | Không dùng chung retrieval/answer entry nếu dữ liệu hoặc quyền khác nhau |
| Hai user cùng tenant có ACL khác nhau | Cache và memory không trả nội dung ngoài quyền |
| Client gửi conversation ID của người khác | Request bị từ chối trước khi đọc memory |
| Conversation ID trùng giữa hai tenant | Internal key khác nhau, không ghi đè |
| Người dùng bị thu hồi nhóm quyền | Cache hit cũ bị vô hiệu hóa hoặc reauthorize |
| Document bị thu hồi ACL | Không xuất hiện từ cache hoặc history cũ |
| Cache entry thiếu scope/version | Không được dùng; xử lý như miss |
| Hai request ghi cùng conversation | Thứ tự và tính toàn vẹn message được bảo toàn |
| Người dùng xóa hội thoại | Memory và cache liên quan được xóa theo policy |
| Scope fingerprint thay đổi | Cache key thay đổi hoặc entry cũ bị invalidation |

Ví dụ test cấp cao:

~~~java
@Test
void doesNotShareRetrievalCacheAcrossTenants() {
    AccessScope tenantA = scopeFor("tenant-a", "user-a");
    AccessScope tenantB = scopeFor("tenant-b", "user-b");

    retrievalService.retrieve(
            "Quy trình thu hồi API key", tenantA);

    retrievalService.retrieve(
            "Quy trình thu hồi API key", tenantB);

    verify(retriever).retrieve(
            "Quy trình thu hồi API key", tenantA);
    verify(retriever).retrieve(
            "Quy trình thu hồi API key", tenantB);
}
~~~

Ví dụ giả định scope factory và retriever được mock. Test cần xác nhận key của hai scope khác nhau hoặc cache miss độc lập; chỉ verify hai lần gọi retriever là chưa đủ nếu test fixture không kiểm tra cache. Bổ sung assertion trên cache key hoặc kiểm tra Document trả về của mỗi tenant.

Với memory, tạo hai owner cùng dùng public conversation ID giống nhau nhưng tenant khác nhau. Xác minh internal key khác nhau và message không bị đọc chéo. Với quyền bị thu hồi, test một cache entry đã tồn tại trước khi thay đổi policy rồi gửi request sau khi scope fingerprint hoặc ACL thay đổi.

## Quan sát, log và bảo vệ dữ liệu

Cần quan sát cache và memory để phát hiện lỗi cô lập mà không làm log trở thành một bản sao dữ liệu nhạy cảm.

Metrics có thể theo dõi:

- Cache hit/miss theo loại cache và source tier.
- Số entry bị invalidation do policy hoặc document version.
- Tỷ lệ cache hit bị từ chối sau khi reauthorize.
- Số lần truy cập conversation thất bại do owner/scope không khớp.
- Kích thước memory, số message và tuổi hội thoại.
- Độ trễ đọc/ghi cache và repository.
- Số lần retry, conflict hoặc append không thành công.
- Tỷ lệ answer cache được dùng và tỷ lệ bị bỏ do evidence stale.

Không dùng tenant ID, subject ID, conversation ID, query nguyên văn hoặc source URI riêng lẻ làm label metric có cardinality cao. Log nên dùng request ID, loại cache, trạng thái policy, scope tier hoặc mã đã băm phù hợp. Không log API key, token, nội dung message hoặc toàn bộ Document theo mặc định.

Trace chi tiết có thể cần để điều tra sự cố, nhưng phải có quyền truy cập, che dữ liệu, thời hạn lưu giữ và audit. Cache backend cần xác thực, mã hóa đường truyền, ACL theo service và giới hạn network access. Không cho người dùng cuối truy cập trực tiếp Redis hoặc repository.

## Những lỗi thường gặp

**Dùng câu hỏi làm cache key duy nhất.** Hai người có thể có quyền và context khác nhau. Thêm scope, evidence version và cấu hình có ảnh hưởng đến kết quả.

**Coi tenant ID là toàn bộ access scope.** Người dùng cùng tenant có thể có ACL khác nhau. Dùng subject/group hoặc fingerprint của quyền hiệu lực khi cần.

**Tin cache hit vẫn hợp lệ.** Quyền có thể đã bị thu hồi sau lúc lưu. Reauthorize hoặc kiểm tra policy version khi đọc.

**Dùng conversation ID do client gửi làm khóa memory trực tiếp.** Người dùng có thể thử ID của người khác. Resolve owner và tạo internal key ở server.

**Dùng một memory namespace cho toàn tenant.** Các cuộc hội thoại riêng có thể bị trộn. Phân vùng theo owner hoặc nhóm chia sẻ được phê duyệt.

**Đưa toàn bộ retrieved context vào history vô thời hạn.** Lịch sử có thể giữ nội dung đã bị thu hồi quyền. Lưu reference có thể resolve lại và kiểm tra quyền trước khi dùng.

**Dựa vào TTL để xử lý thu hồi quyền.** Nội dung có thể còn được trả trong thời gian TTL. Dùng invalidation và kiểm tra quyền tại thời điểm đọc.

**Cache answer nhưng bỏ qua model/prompt/evidence version.** Câu trả lời cũ có thể được dùng sau khi prompt hoặc nguồn thay đổi. Đưa các phiên bản liên quan vào key.

**Dùng mutable map hoặc memory state toàn cục.** Request đồng thời có thể đọc nhầm dữ liệu. Giữ scope và mapping trong phạm vi request hoặc key phân vùng bất biến.

**Xóa conversation nhưng quên cache và bản sao.** Nội dung vẫn tồn tại ở answer cache, export hoặc replica. Xây dựng quy trình deletion theo toàn bộ vòng đời dữ liệu.

## Ghi nhớ

Cache, lịch sử và chat memory đều có thể chứa dữ liệu theo quyền truy cập, vì vậy phải gắn với scope được tạo từ danh tính đã xác thực. Cache key cần phản ánh tenant, quyền hiệu lực, phiên bản dữ liệu và cấu hình ảnh hưởng kết quả; cache hit vẫn phải được kiểm tra khi ACL thay đổi. Conversation ID do client gửi không phải bằng chứng sở hữu: server cần xác minh owner và tạo internal key trước khi đọc, ghi hoặc xóa ChatMemory. Khi đưa history cũ trở lại prompt, hãy kiểm tra lại quyền của evidence reference và tránh giữ nguyên tài liệu nhạy cảm không cần thiết. Kết hợp namespace, ACL backend, invalidation, retention, kiểm thử chéo tenant và quan sát có che dữ liệu để ngăn cache hoặc memory trở thành đường rò rỉ giữa các phạm vi truy cập.
