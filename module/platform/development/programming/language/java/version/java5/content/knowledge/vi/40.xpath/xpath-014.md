# Giới hạn an toàn luồng của đối tượng XPath

## 1. Vì sao XPath cần được quản lý theo luồng?

API XPath của Java cho phép biên dịch biểu thức rồi đánh giá trên nhiều tài liệu hoặc context node. Vì có thể tái sử dụng đối tượng đã compile, một lỗi thường gặp là tạo một XPath hoặc XPathExpression ở phạm vi static rồi cho nhiều thread dùng chung.

Các đối tượng trong JAXP XPath không được thiết kế để chia sẻ đồng thời tùy ý. XPath và XPathExpression được đặc tả là không thread-safe và không reentrant. XPathFactory cũng không nên được coi là đối tượng dùng chung an toàn. Nếu nhiều request cùng gọi evaluate() trên một instance, kết quả và hành vi có thể phụ thuộc provider, trạng thái resolver hoặc thời điểm truy cập.

Bài học tập trung vào ranh giới an toàn luồng khi dùng XPath trong Java:

- Phân biệt XPathFactory, XPath và XPathExpression.
- Hiểu thread-safe khác reentrant như thế nào.
- Tách an toàn của evaluator khỏi an toàn của DOM và NodeList.
- Chọn instance theo task hoặc theo worker thread.
- Dùng ThreadLocal đúng cách trong Java 5 và thread pool.
- Quản lý NamespaceContext, variable resolver và function resolver.
- Tránh chia sẻ mutable state, cache sai phạm vi và lỗi dữ liệu chéo request.
- Kiểm thử đồng thời và đo hiệu năng mà không đánh đổi tính đúng đắn.

javax.xml.xpath được đưa vào Java 5 và vẫn có mặt trong Java hiện đại. Các ví dụ dùng cú pháp Java 5, không dùng lambda, var hoặc try-with-resources.

## 2. Ba lớp đối tượng cần phân biệt

Một luồng xử lý XPath thường có ba đối tượng chính:

| Đối tượng | Vai trò | Quy tắc chia sẻ |
| --- | --- | --- |
| XPathFactory | Tạo đối tượng XPath theo provider | Không mặc định thread-safe; tạo riêng theo phạm vi sử dụng |
| XPath | Giữ cấu hình namespace, variable resolver, function resolver và compile biểu thức | Không thread-safe, không reentrant |
| XPathExpression | Biểu thức đã compile, dùng để evaluate | Không thread-safe, không reentrant |

XPathFactory.newInstance() tìm provider theo cơ chế JAXP rồi tạo factory. XPathFactory.newXPath() tạo đối tượng XPath. XPath.compile() tạo một XPathExpression đã phân tích cú pháp.

Không suy luận rằng biểu thức đã compile thì tự động bất biến và an toàn để nhiều thread evaluate. Việc compile trước giúp tránh phân tích cú pháp lặp lại, nhưng không thay đổi hợp đồng thread-safety của XPathExpression.

Một quy tắc dễ áp dụng là mỗi thread hoặc mỗi task có evaluator riêng. Có thể tái sử dụng expression trong cùng một thread nếu không có lời gọi lồng nhau làm tái nhập chính expression đó.

## 3. Thread-safe nghĩa là gì?

Một đối tượng thread-safe có thể được nhiều thread truy cập đồng thời theo hợp đồng của API mà không cần caller tự đồng bộ hóa để bảo đảm tính đúng đắn.

Nếu một object có trạng thái mutable và nhiều thread cùng sửa/đọc, việc truy cập không đồng bộ có thể dẫn đến:

- Đọc trạng thái trung gian.
- Ghi đè cấu hình của request khác.
- Dữ liệu đầu vào của thread này ảnh hưởng kết quả thread kia.
- Lỗi chỉ xuất hiện khi tải cao hoặc thứ tự thực thi thay đổi.

Với XPath, trạng thái có thể nằm ở cấu hình resolver, namespace context, provider hoặc cách triển khai expression. Không nên dựa vào việc một số phép thử đơn giản chạy song song mà kết luận object an toàn.

## 4. Reentrant khác thread-safe

Thread-safe nói về nhiều thread. Reentrant nói về việc cùng một thread có thể gọi lại một đối tượng hoặc routine trong khi một lần gọi trước đó vẫn chưa hoàn tất.

Một API không reentrant có thể gặp vấn đề ngay cả khi chỉ có một thread, nếu trong quá trình evaluate nó gọi callback rồi callback lại evaluate cùng expression hoặc dùng lại cùng XPath.

Ví dụ về tình huống có nguy cơ:

1. Thread gọi expression.evaluate().
2. Trong lúc evaluate, một resolver hoặc function callback được gọi.
3. Callback gọi lại method dùng chính expression đó.
4. Lần evaluate thứ hai tái nhập object khi lần đầu chưa kết thúc.

Không dùng cùng XPath hoặc XPathExpression cho lời gọi lồng nhau. Nếu callback cần truy vấn XPath khác, tạo evaluator/expression độc lập cho lời gọi lồng nhau hoặc thiết kế callback không gọi ngược vào cùng pipeline.

## 5. Không tạo singleton XPathExpression để mọi request dùng chung

Mẫu sau không an toàn khi nhiều request gọi đồng thời:

~~~java
public final class SharedXPath {
    private static XPathExpression OPEN_ORDERS;

    static {
        try {
            XPath xpath = XPathFactory.newInstance().newXPath();
            OPEN_ORDERS = xpath.compile(
                    "/orders/order[@status='OPEN']");
        } catch (XPathExpressionException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static NodeList find(Document document)
            throws XPathExpressionException {
        return (NodeList) OPEN_ORDERS.evaluate(
                document, XPathConstants.NODESET);
    }
}
~~~

OPEN_ORDERS được khởi tạo một lần rồi chia sẻ giữa mọi thread. Từ khóa static final cũng không làm object được tham chiếu trở thành thread-safe; nó chỉ ngăn gán lại reference sau khởi tạo.

Ngay cả khi biểu thức chỉ đọc XML, không có nghĩa evaluator được phép evaluate đồng thời. Hãy giữ chuỗi XPath ở dạng cấu hình bất biến nếu muốn chia sẻ, rồi compile thành expression trong phạm vi thread hoặc task.

## 6. Cách đơn giản nhất: tạo evaluator riêng cho từng task

Nếu tần suất truy vấn không cao hoặc ưu tiên sự đơn giản, hãy tạo factory, XPath và expression bên trong mỗi lần xử lý:

~~~java
public static NodeList findOpenOrders(Document document)
        throws XPathExpressionException {

    XPathFactory factory = XPathFactory.newInstance();
    XPath xpath = factory.newXPath();

    XPathExpression expression = xpath.compile(
            "/orders/order[@status='OPEN']");

    return (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
}
~~~

Mỗi lời gọi có một object graph độc lập nên không chia sẻ evaluator mutable giữa các request. Cách này dễ đọc và dễ kiểm thử.

Chi phí là phải tạo provider/factory, XPath và compile expression cho mỗi lần gọi. Với truy vấn hiếm hoặc đường đi không nằm trên hot path, chi phí này thường chấp nhận được. Nếu cần tối ưu, hãy đo trước rồi chuyển sang một evaluator riêng cho từng worker thread.

Lưu ý: NodeList trả về vẫn gắn với DOM đầu vào. Tạo evaluator riêng không làm cho Document, Node hoặc NodeList tự động thread-safe.

## 7. Tạo XPathExpression riêng cho mỗi worker thread

Với biểu thức cố định được dùng nhiều lần, có thể tạo một expression riêng cho từng worker thread. ThreadLocal có từ trước Java 5 và có thể giữ context riêng theo từng thread.

Mẫu sau compile expression lần đầu trên mỗi thread, sau đó tái sử dụng trong chính thread đó:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathExpression;
import javax.xml.xpath.XPathExpressionException;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class OpenOrderQuery {
    private static final ThreadLocal<XPathExpression> EXPRESSION =
            new ThreadLocal<XPathExpression>() {
        protected XPathExpression initialValue() {
            try {
                XPath xpath = XPathFactory.newInstance().newXPath();
                return xpath.compile(
                        "/orders/order[@status='OPEN']/@id");
            } catch (XPathExpressionException e) {
                throw new IllegalStateException(
                        "Cannot compile XPath", e);
            }
        }
    };

    public static List<String> findIds(Document document)
            throws XPathExpressionException {

        NodeList ids = (NodeList) EXPRESSION.get().evaluate(
                document, XPathConstants.NODESET);

        List<String> result = new ArrayList<String>();
        for (int i = 0; i < ids.getLength(); i++) {
            result.add(ids.item(i).getNodeValue());
        }

        return Collections.unmodifiableList(result);
    }

    public static void clearThreadContext() {
        EXPRESSION.remove();
    }
}
~~~

Mỗi thread có một XPathExpression độc lập. Nhiều thread có thể gọi findIds() đồng thời mà không dùng chung expression. Kết quả được sao chép thành danh sách String để caller không phải tiếp tục truy cập NodeList và DOM gốc.

ThreadLocal chỉ giải quyết việc phân chia instance theo thread. Nó không bảo vệ Document được truyền vào, cũng không bảo vệ các object mutable khác mà resolver hoặc callback tham chiếu.

## 8. ThreadLocal phù hợp với cấu hình cố định, không phải dữ liệu request

Ví dụ trên phù hợp vì expression chỉ chứa điều kiện cố định status='OPEN'. Không có giá trị riêng của người dùng được lưu trong ThreadLocal.

Không lưu dữ liệu request như user ID, tenant, token, locale thay đổi hoặc filter động trong một ThreadLocal dùng lại mà quên xóa. Thread pool tái sử dụng worker thread cho request khác; dữ liệu của request trước có thể còn lại và rò sang request sau.

Nếu biểu thức phụ thuộc giá trị động, hãy truyền giá trị qua resolver được tạo riêng cho task, hoặc thiết kế context theo task. Không thay đổi resolver dùng chung trong lúc thread khác đang evaluate.

## 9. Khi nào cần gọi ThreadLocal.remove()?

ThreadLocal giữ value gắn với thread. Trong thread pool, worker có thể tồn tại lâu hơn request. Khi context chứa dữ liệu chỉ dùng trong một request, gọi remove() trong finally sau khi hoàn thành:

remove() chỉ xóa value gắn với thread đang gọi method. Mã cleanup phải chạy trên chính worker thread đã tạo context; gọi remove() từ thread điều phối không xóa được value của worker khác.

~~~java
try {
    processRequest();
} finally {
    OpenOrderQuery.clearThreadContext();
}
~~~

Đối với expression cố định, việc giữ expression theo worker thread là một cache có chủ đích và có thể không cần xóa sau từng task. Tuy vậy, ứng dụng chạy trong container, server có hot redeploy hoặc plugin class loader cần có vòng đời cleanup rõ ràng để tránh giữ class loader và object lâu hơn dự kiến.

Chọn một trong hai chiến lược có chủ đích:

- Cache expression cố định theo worker thread trong suốt vòng đời worker.
- Xóa ThreadLocal sau task nếu context có trạng thái theo request hoặc vòng đời ngắn.

Không dùng một ThreadLocal duy nhất cho cả expression bất biến lẫn dữ liệu người dùng mutable.

## 10. XPath và DOM là hai vấn đề thread-safety riêng

Một lỗi thiết kế phổ biến là tạo expression riêng cho mỗi thread nhưng lại chia sẻ cùng một DOM document đang bị thread khác sửa.

DOM Document, Node, NodeList và các node con là object graph có thể mutable. DOM API không đưa ra bảo đảm chung rằng mọi implementation đều hỗ trợ truy cập đồng thời an toàn. Một số NodeList còn có tính live, nghĩa là kết quả quan sát có thể thay đổi khi cây DOM thay đổi.

Các nguyên tắc:

- Không vừa sửa DOM vừa evaluate XPath trên cùng cây từ thread khác.
- Không giả định concurrent read trên cùng DOM luôn an toàn với mọi provider.
- Nếu mỗi task xử lý tài liệu riêng, parse hoặc tạo DOM riêng cho task đó.
- Nếu phải chia sẻ DOM, coi toàn cây là một vùng trạng thái chung và bảo vệ bằng cơ chế đồng bộ thống nhất.
- Không trả NodeList/Node cho thread khác nếu thread đó sẽ tiếp tục truy cập DOM mà không có hợp đồng an toàn rõ ràng.

Tách evaluator không thay thế việc thiết kế quyền sở hữu và vòng đời DOM.

## 11. Sao chép kết quả trước khi chuyển sang thread khác

Nếu cần gửi kết quả truy vấn sang executor khác, hãy chuyển node thành dữ liệu độc lập như String, số nguyên, BigDecimal hoặc DTO bất biến.

~~~java
NodeList nodes = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);

List<String> orderIds = new ArrayList<String>();

for (int i = 0; i < nodes.getLength(); i++) {
    Node node = nodes.item(i);
    orderIds.add(node.getNodeValue());
}

List<String> snapshot =
        Collections.unmodifiableList(orderIds);
~~~

Collections.unmodifiableList() ngăn caller sửa qua reference wrapper, nhưng không tự biến các object bên trong thành immutable. Trong ví dụ, String là immutable nên snapshot có thể chia sẻ an toàn sau khi được publish đúng cách.

Nếu trả DTO, thiết kế DTO chỉ chứa field immutable hoặc defensive copy các collection mutable. Không đưa Node, Element, NodeList hoặc Document vào DTO rồi coi DTO là immutable.

## 12. NamespaceContext cũng cần được quản lý đúng

XPath.setNamespaceContext() nhận một object do ứng dụng cung cấp. JAXP không tự làm cho implementation NamespaceContext của bạn thread-safe.

Một NamespaceContext chỉ đọc, được khởi tạo hoàn chỉnh rồi không sửa map bên trong, có thể dùng chung nếu implementation thực sự immutable. Ngược lại, nếu nó đọc từ HashMap mutable hoặc thay prefix theo request, chia sẻ giữa các thread có thể tạo race.

Mẫu an toàn:

- Xây dựng mapping prefix → namespace URI trước khi publish.
- Không sửa mapping sau khi bắt đầu evaluate.
- Dùng map không bị lộ reference mutable.
- Nếu namespace thay đổi theo task, tạo NamespaceContext riêng cho task hoặc thread.
- Không đổi NamespaceContext của một XPath đang được thread khác dùng.

Đặc biệt, XPath.setNamespaceContext() là thao tác cấu hình trên XPath object. Không gọi nó xen kẽ với compile() hoặc evaluate() trên cùng instance từ các thread khác nhau.

## 13. Variable resolver và function resolver có thể mang trạng thái

XPathVariableResolver và XPathFunctionResolver là callback do ứng dụng cài đặt. Chúng được gọi trong lúc XPath evaluate hoặc resolve function. Nếu callback giữ mutable state dùng chung, rủi ro đồng thời nằm trong callback ngay cả khi biểu thức được tách riêng.

Ví dụ resolver nguy hiểm:

~~~java
public class MutableStatusResolver
        implements XPathVariableResolver {

    private String currentStatus;

    public void setCurrentStatus(String value) {
        currentStatus = value;
    }

    public Object resolveVariable(QName name) {
        if ("status".equals(name.getLocalPart())) {
            return currentStatus;
        }
        return null;
    }
}
~~~

Nếu một thread đặt OPEN còn thread khác đặt CLOSED, expression có thể đọc giá trị của thread còn lại. Đồng bộ hóa riêng method setter hoặc getter không bảo đảm toàn bộ cặp "set rồi evaluate" là một thao tác nguyên tử.

Giải pháp tốt hơn là resolver bất biến theo task, hoặc một resolver riêng cho mỗi XPath context. Nếu cần tái sử dụng resolver, phải quản lý trạng thái theo thread và bảo đảm giá trị được thiết lập trước evaluate, không bị thay đổi trong lúc evaluate.

## 14. Truyền biến động an toàn theo từng task

Khi giá trị XPath thay đổi theo request, tạo resolver giữ giá trị final cho lần compile/evaluate của task đó. Ví dụ:

~~~java
final String wantedStatus = requestStatus;

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setXPathVariableResolver(new XPathVariableResolver() {
    public Object resolveVariable(QName name) {
        if ("wantedStatus".equals(name.getLocalPart())) {
            return wantedStatus;
        }
        return null;
    }
});

XPathExpression expression = xpath.compile(
        "/orders/order[@status=$wantedStatus]");

NodeList matches = (NodeList) expression.evaluate(
        document, XPathConstants.NODESET);
~~~

Mỗi task có resolver và expression riêng, nên giá trị request không thể ghi đè trạng thái của task khác. Giá trị wantedStatus là final để callback anonymous class của Java 5 truy cập được.

Nếu cần cache biểu thức có biến, có thể cache cấu trúc biểu thức theo thread và giữ resolver không mutable; việc đưa tham số động vào resolver phải có thiết kế trạng thái riêng theo task. Đừng đổi giá trị một resolver dùng chung trong khi expression đang được evaluate.

## 15. Không chia sẻ XPath bằng static mutable hoặc đổi cấu hình giữa các request

Không nên dùng một XPath singleton rồi lần lượt đặt resolver hoặc namespace context cho từng request:

~~~java
private static final XPath XPATH =
        XPathFactory.newInstance().newXPath();

public static NodeList find(String status, Document document)
        throws XPathExpressionException {
    XPATH.setXPathVariableResolver(
            new RequestResolver(status));
    XPathExpression expression = XPATH.compile(
            "/orders/order[@status=$wantedStatus]");
    return (NodeList) expression.evaluate(
            document, XPathConstants.NODESET);
}
~~~

Hai request có thể xen kẽ giữa bước đặt resolver, compile và evaluate. Ngoài vấn đề thread safety, một request còn có thể dùng nhầm resolver của request khác.

Giữ cấu hình ổn định trong suốt vòng đời của một XPath context. Nếu cấu hình thay đổi theo request, tạo context mới cho request. Nếu cấu hình cố định, khởi tạo một context riêng cho mỗi worker thread.

## 16. Dùng synchronized có thể bảo vệ truy cập chia sẻ nhưng có chi phí

Nếu bắt buộc phải chia sẻ một expression, có thể đồng bộ hóa toàn bộ thao tác evaluate trên cùng một lock:

~~~java
public final class SynchronizedQuery {
    private static final Object LOCK = new Object();
    private static XPathExpression expression;

    public static NodeList evaluate(Document document)
            throws XPathExpressionException {
        synchronized (LOCK) {
            return (NodeList) expression.evaluate(
                    document, XPathConstants.NODESET);
        }
    }
}
~~~

Ví dụ chỉ minh họa vùng khóa. expression vẫn phải được khởi tạo an toàn trước khi công bố và mọi truy cập vào nó phải tuân thủ cùng lock. Nếu resolver hoặc DOM có trạng thái mutable được chia sẻ, vùng đồng bộ phải bảo vệ cả những trạng thái đó.

Nhược điểm:

- Các thread phải chờ nhau, làm mất song song.
- Khóa rộng có thể trở thành điểm nghẽn.
- Callback có thể tạo deadlock nếu lấy thêm lock theo thứ tự không thống nhất.
- Đồng bộ hóa không tự làm DOM hoặc dữ liệu bên ngoài an toàn nếu có code truy cập ngoài lock.
- synchronized không biến một API không reentrant thành API reentrant; tránh callback gọi lại chính expression đang evaluate.

Với workload song song, evaluator riêng theo thread thường dễ mở rộng và ít lỗi hơn một singleton khóa toàn cục.

## 17. Tổ chức evaluator trong ExecutorService

Java 5 có ExecutorService, phù hợp để chạy nhiều tác vụ XPath. Mỗi task có thể tự tạo evaluator riêng; hoặc worker thread có thể giữ expression cố định qua ThreadLocal.

~~~java
ExecutorService executor =
        Executors.newFixedThreadPool(4);

List<Future<List<String>>> futures =
        new ArrayList<Future<List<String>>>();

for (int i = 0; i < documents.size(); i++) {
    final Document document = documents.get(i);

    futures.add(executor.submit(new Callable<List<String>>() {
        public List<String> call() throws Exception {
            return OpenOrderQuery.findIds(document);
        }
    }));
}

for (int i = 0; i < futures.size(); i++) {
    List<String> ids = futures.get(i).get();
    System.out.println(ids);
}

executor.shutdown();
~~~

OpenOrderQuery trong ví dụ dùng expression theo ThreadLocal ở phần trước. Mỗi worker thread sẽ có instance riêng. Kết quả là danh sách String đã copy, không phải NodeList gắn với DOM.

Đoạn ví dụ giả định documents được chuẩn bị trước và mỗi Document chỉ thuộc quyền xử lý của một task trong lúc evaluate. Không truyền cùng một DOM đang bị sửa vào nhiều task đồng thời.

Trong ứng dụng thật, phải xử lý InterruptedException, ExecutionException, dọn executor trong finally hoặc lifecycle phù hợp, và tránh để một task giữ tài nguyên vô hạn.

## 18. ThreadLocal trong thread pool: lợi ích và rủi ro

Thread pool tái sử dụng thread, nên ThreadLocal giữ expression có thể giảm số lần compile. Nhưng worker thread sống lâu và có thể phục vụ nhiều request khác nhau.

Cần quản lý:

- ThreadLocal chỉ chứa cấu hình dùng chung ổn định cho worker.
- Không lưu token, user, tenant hoặc request data nếu không xóa sau task.
- Khi cấu hình namespace/provider thay đổi, tạo context mới hoặc xóa cache cũ.
- Gọi remove() ở ranh giới vòng đời thích hợp.
- Không tạo một ThreadLocal mới cho từng request rồi quên reference và cleanup.
- Không giả định task kế tiếp luôn chạy trên cùng worker thread.

Nếu cần gắn dữ liệu request vào ThreadLocal, phải đặt và xóa trong try/finally. Nếu chỉ cache expression cố định, ghi rõ lifecycle và giới hạn số expression để tránh tăng bộ nhớ theo số worker.

## 19. Cache XPathExpression theo chuỗi có thể gây lỗi thiết kế

Một map static kiểu Map<String, XPathExpression> có vẻ tiện vì cùng biểu thức chỉ compile một lần. Nhưng nếu nhiều thread lấy cùng expression từ cache và evaluate đồng thời, cache trở thành nguồn chia sẻ object không an toàn.

Ngay cả khi dùng ConcurrentHashMap, chỉ thao tác map là an toàn; object được lưu trong map không tự nhiên thread-safe. An toàn của container không lan truyền sang value.

Nếu muốn cache:

- Cache chuỗi expression hoặc metadata bất biến ở phạm vi dùng chung.
- Cache compiled expression theo thread, ví dụ ThreadLocal map có giới hạn.
- Hoặc cache context theo worker thread.
- Đưa namespace mapping và resolver configuration vào khóa cache nếu chúng ảnh hưởng semantics.
- Không cache expression có resolver gắn dữ liệu request mutable.

Không tạo cache toàn cục vô hạn cho XPath do người dùng gửi; ngoài rủi ro thread safety còn có thể gây tăng bộ nhớ không giới hạn.

## 20. XPathFactory và provider configuration

XPathFactory là object tạo evaluator. Không dùng một instance factory mutable như singleton cho nhiều thread khi chưa có bảo đảm của provider. Tạo factory trong lúc khởi tạo context riêng cho thread/task giúp ranh giới sở hữu rõ ràng.

Provider có thể được chọn qua cơ chế JAXP. Nếu ứng dụng triển khai provider khác nhau giữa môi trường, cần xác minh hành vi, hỗ trợ XPath version và cấu hình resolver của provider thực tế.

Không dùng việc XPathFactory.newInstance() trả cùng provider class làm bằng chứng rằng instance factory có thể dùng chung. Provider class giống nhau không đồng nghĩa object instance thread-safe.

## 21. An toàn luồng không thay thế bảo mật XPath

Thread safety bảo vệ tính nhất quán khi truy cập đồng thời. Nó không ngăn XPath injection, XXE hoặc truy vấn quá rộng.

Vẫn cần:

- Dùng XPathVariableResolver cho dữ liệu động, không nối chuỗi input vào expression.
- Giới hạn expression do ứng dụng định nghĩa.
- Cấu hình XML parser chống external entity theo runtime/provider.
- Không để người dùng truy vấn node ngoài quyền truy cập của họ.
- Giới hạn kích thước XML, thời gian xử lý và số lượng truy vấn.
- Không ghi secret hoặc dữ liệu XML nhạy cảm vào log debug.

Một evaluator riêng cho mỗi thread có thể vẫn chạy một XPath nguy hiểm hoặc một parser cấu hình không an toàn. Hai nhóm vấn đề cần được kiểm soát độc lập.

## 22. Kiểm thử race condition và dữ liệu chéo request

Test tuần tự thường không phát hiện lỗi chia sẻ evaluator. Cần tạo tải đồng thời với các đầu vào có thể phân biệt rõ:

- Nhiều thread dùng cùng biểu thức nhưng mỗi thread có Document và giá trị mong đợi khác nhau.
- Hai request có status khác nhau để phát hiện resolver bị ghi đè.
- XML có namespace khác nhau hoặc context node khác nhau.
- Nhiều lần evaluate lặp lại trên cùng worker thread.
- Callback resolver/function có trạng thái để xác minh không bị dùng chung.
- Thread pool tái sử dụng worker cho nhiều request.
- Document bị sửa đồng thời để xác minh quy tắc ownership hoặc lock.
- Exception xảy ra giữa task để kiểm tra cleanup ThreadLocal và tài nguyên.

Một test có thể chạy lặp hàng nghìn lần và xác minh mỗi kết quả chỉ chứa ID thuộc input của chính task. Đừng chỉ xác minh rằng không có exception; race condition thường trả kết quả hợp lệ về mặt kiểu nhưng sai dữ liệu.

## 23. Đo hiệu năng đúng cách

Có ba phương án thường được so sánh:

| Chiến lược | Chi phí khởi tạo | Khả năng song song | Độ phức tạp |
| --- | --- | --- | --- |
| Tạo factory/XPath/expression mỗi task | Cao hơn | Tốt vì không chia sẻ evaluator | Thấp |
| ThreadLocal expression cố định | Compile một lần mỗi worker | Tốt nếu DOM cũng tách biệt | Trung bình |
| Một expression dùng chung có synchronized | Thấp khi khởi tạo | Các evaluate bị tuần tự hóa | Trung bình, dễ nghẽn |

Benchmark phải dùng cùng XML, cùng XPath, cùng provider và cùng số thread. Đo cả thời gian compile, evaluate, parse DOM và copy kết quả. Nếu chỉ đo evaluate mà bỏ chi phí parse, kết luận có thể không phản ánh bottleneck thực tế.

Không tối ưu bằng cách bỏ ranh giới thread-safety. Nếu compile là chi phí nhỏ so với parse XML hoặc xử lý dữ liệu, tạo evaluator theo task có thể là lựa chọn hợp lý nhất.

## 24. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng static XPathExpression cho mọi thread | Evaluate đồng thời trên object không thread-safe | Instance riêng theo thread/task |
| Nghĩ static final làm object thread-safe | Chỉ cố định reference, không cố định trạng thái nội bộ | Quản lý lifecycle và ownership |
| Chỉ compile một lần rồi chia sẻ | Compile không thay đổi hợp đồng thread-safety | Compile một lần cho mỗi worker |
| Chỉ tách XPath nhưng chia sẻ DOM mutable | Race trên Document/Node/NodeList | DOM riêng hoặc đồng bộ hóa cây |
| Dùng resolver mutable dùng chung | Giá trị request bị ghi đè | Resolver immutable hoặc riêng theo task |
| Đổi NamespaceContext khi request đang chạy | Biểu thức có thể dùng mapping khác | Cấu hình trước compile/evaluate và không sửa |
| Dùng ThreadLocal chứa dữ liệu request | Dữ liệu rò sang task tiếp theo | Xóa trong finally |
| Dùng ConcurrentHashMap cache expression | Map an toàn nhưng expression value không an toàn | Cache theo thread hoặc lock evaluate |
| Dùng synchronized chỉ quanh put() | Không bảo vệ chuỗi cấu hình rồi evaluate | Đồng bộ toàn bộ thao tác liên quan |
| Gọi lại expression từ resolver callback | Tái nhập object không reentrant | Tạo expression độc lập cho truy vấn lồng |
| Chuyển NodeList sang thread khác | Truy cập DOM không có ownership rõ | Copy thành DTO/giá trị immutable |
| Chỉ test tuần tự | Bỏ sót race condition | Stress test với input khác nhau |
| Nhầm thread safety với security | Vẫn có XPath injection/XXE | Kiểm soát riêng resolver và parser |

## 25. Bài tập thực hành

Một dịch vụ Java dùng ExecutorService để xử lý đồng thời nhiều tài liệu XML. Ban đầu, nhóm phát triển tạo một XPathExpression static để chọn tất cả order theo status. Sau khi tăng số worker, một số kết quả đôi lúc chứa order của request khác.

**Câu hỏi:**

1. Vì sao XPathExpression static không phù hợp để evaluate đồng thời?
2. XPath và XPathExpression có bảo đảm thread-safe không?
3. Reentrant khác thread-safe ở điểm nào?
4. Vì sao static final không giải quyết được vấn đề?
5. Có những cách nào tạo evaluator riêng theo thread hoặc task?
6. Khi nào ThreadLocal phù hợp?
7. Vì sao không nên lưu request status mutable trong resolver dùng chung?
8. Vì sao DOM cũng phải có quy tắc ownership riêng?
9. Nếu cần trả kết quả cho thread khác, nên chuyển NodeList thành dạng dữ liệu nào?
10. Dùng synchronized có ưu và nhược điểm gì?
11. ConcurrentHashMap có làm XPathExpression trong value thread-safe không?
12. Vì sao cần gọi ThreadLocal.remove() trong một số vòng đời?
13. Cách kiểm thử nào có thể phát hiện dữ liệu chéo request?
14. Thread safety có ngăn XPath injection hoặc XXE không?

### Đáp án định hướng

1. XPathExpression không được đặc tả thread-safe; nhiều thread evaluate cùng instance có thể tương tác qua trạng thái nội bộ/provider.
2. Không. Không chia sẻ tùy ý giữa các thread.
3. Thread-safe nói về truy cập đồng thời; reentrant nói về việc gọi lồng lại object/routine khi lần gọi trước chưa xong.
4. final chỉ ngăn gán lại reference; object bên trong vẫn có thể mutable và không thread-safe.
5. Tạo factory/XPath/expression trong mỗi task hoặc tạo một bộ riêng cho mỗi worker thread.
6. Khi biểu thức và cấu hình cố định, dùng lại trên worker thread lâu dài.
7. Hai request có thể ghi đè giá trị trước khi expression đọc resolver.
8. DOM có thể mutable và implementation không có bảo đảm truy cập đồng thời chung.
9. Copy thành String, số hoặc DTO immutable, không chuyển NodeList/Node tùy tiện.
10. Synchronized đơn giản nhưng tuần tự hóa evaluate và có thể thành bottleneck; cần bảo vệ mọi trạng thái chia sẻ liên quan.
11. Không. Container thread-safe không làm value thread-safe.
12. Khi ThreadLocal giữ dữ liệu request hoặc cần cleanup theo lifecycle worker/application.
13. Chạy nhiều task với status/Document/ID khác nhau và xác minh kết quả chỉ chứa dữ liệu đúng task.
14. Không. Injection và XXE cần resolver, expression policy và parser security riêng.

## 26. Checklist giới hạn an toàn luồng

Trước khi triển khai XPath trong ứng dụng đa luồng, xác nhận:

1. **Factory:** XPathFactory có bị chia sẻ mutable giữa thread không?
2. **Evaluator:** mỗi thread/task có XPath và XPathExpression riêng không?
3. **Reentrancy:** resolver hoặc callback có gọi lại cùng expression không?
4. **Configuration:** NamespaceContext, variable resolver và function resolver có mutable state không?
5. **Request isolation:** giá trị request có thể bị ghi đè hoặc tồn dư không?
6. **DOM ownership:** Document và Node có bị sửa/đọc đồng thời không?
7. **Result ownership:** NodeList/Node có bị chuyển qua thread khác không?
8. **ThreadLocal:** có cleanup đúng vòng đời và tránh giữ request data không?
9. **Cache:** cache chứa expression theo thread hay có cơ chế lock phù hợp?
10. **Synchronization:** lock có bao trùm mọi trạng thái chia sẻ liên quan không?
11. **Executor:** worker thread có được tái sử dụng và quản lý lifecycle đúng không?
12. **Security:** input động có dùng resolver; parser có cấu hình chống external access không?
13. **Tests:** có stress test nhiều thread và input phân biệt được không?
14. **Performance:** đã đo compile, parse, evaluate và copy result trước khi tối ưu chưa?

XPathFactory, XPath và XPathExpression cần được quản lý theo phạm vi thread hoặc task; riêng XPath và XPathExpression không thread-safe và không reentrant. Tách evaluator không đủ nếu DOM, NodeList hoặc resolver vẫn chứa trạng thái mutable dùng chung. Hãy chọn instance riêng theo task hoặc worker thread, chỉ cache biểu thức cố định trong ThreadLocal khi có cleanup rõ ràng, và kiểm thử đồng thời bằng dữ liệu phân biệt được giữa các request. Đây là nền tảng cần thiết để dùng JAXP XPath ổn định trong Java hiện đại.

