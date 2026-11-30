# Decompression bomb và giới hạn dữ liệu sau giải nén

## 1. Bài toán: payload nhỏ trên mạng, dữ liệu khổng lồ trong bộ nhớ

Trong chương **Bảo vệ giao thức** của module **RUNTIME_NETWORK_ENGINE_NETTY**, bảo vệ một client/server bất đồng bộ không dừng ở TLS, xác thực hay giới hạn kích thước frame trên đường truyền. Một payload đã được nén có thể nhỏ khi đi qua TCP, HTTP hoặc WebSocket nhưng **phình ra rất lớn khi được giải nén**. Nếu ứng dụng tin rằng “request chỉ có vài kilobyte” và cho giải nén tự do, kẻ tấn công có thể tiêu thụ CPU, bộ nhớ, thời gian xử lý và làm nghẽn các Channel khác.

Ví dụ: client gửi một body nén 32 KiB chứa chuỗi dữ liệu lặp lại. Sau giải nén, body có thể lớn hàng chục MiB hoặc hơn, tùy nội dung và thuật toán. Nếu server cấp phát đầu ra theo kích thước không được xác minh hoặc cứ giải nén cho đến khi hết dữ liệu, một lượng traffic nhỏ vẫn có thể tạo áp lực lớn lên heap và garbage collector. Đây là nhóm tấn công **decompression bomb**, thường gọi là *zip bomb* khi nhắc đến tệp lưu trữ, nhưng cũng xuất hiện trong các luồng gzip, deflate và giao thức hỗ trợ compression.

Trên Netty, sự cố còn lan rộng vì một **EventLoop** có thể phục vụ nhiều Channel. Nếu handler giải nén hoặc parse dữ liệu lớn trực tiếp trên EventLoop, chỉ một request chậm cũng làm nhiều kết nối khác tăng độ trễ.

Sau bài này, người học có thể:

1. Phân biệt kích thước nén, kích thước đã giải nén và chi phí CPU của một request.
2. Đặt hạn mức **trước, trong và sau** giải nén, kể cả trường hợp không có Content-Length đáng tin.
3. Bố trí handler/codec Netty để tránh cấp phát không giới hạn và tránh chặn EventLoop.
4. Xử lý oversize, dữ liệu hỏng và quá tải với phản hồi rõ ràng, không rò rỉ ByteBuf.
5. Kiểm thử bomb bằng dữ liệu sinh có kiểm soát và theo dõi các dấu hiệu DoS.

## 2. Decompression bomb hoạt động như thế nào?

Một chuỗi ký tự lặp lại, dãy byte bằng không, dữ liệu có cấu trúc lặp hoặc tệp lưu trữ chứa nhiều lớp lồng nhau có thể đạt tỷ lệ nén rất cao. Một bộ giải nén thông thường không biết ngân sách bộ nhớ của ứng dụng: nó tiếp tục tạo dữ liệu đầu ra cho đến khi hoàn tất hoặc gặp lỗi.

| Thuộc tính | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Kích thước nhận từ mạng | C | Tổng byte payload nén thực tế đã nhận; không nhất thiết bằng Content-Length khai báo |
| Kích thước sau giải nén | D | Tổng byte đầu ra thực tế mà decoder đã tạo ra, có thể khác xa C |
| Tỷ lệ phình | R = D / C | Chỉ có ý nghĩa khi C > 0; giá trị lớn là tín hiệu cần hạn chế |
| Chi phí giải nén | CPU/time | Phụ thuộc dữ liệu, thuật toán, implementation và tải hiện tại |
| Mức sử dụng bộ nhớ | M | Gồm input buffer, output buffer, decoder state, object sau parse và các request đồng thời |

Giả sử server cho phép body nén tối đa 64 KiB nhưng không giới hạn đầu ra. Một payload 8 KiB giải nén thành 8 MiB đã có tỷ lệ phình khoảng 1.024 lần. Nếu 200 request tương tự cùng được xử lý, chỉ các mảng đầu ra lý thuyết đã có thể đạt khoảng 1,6 GiB; chưa tính decoder, parse tree, backlog Netty và các object nghiệp vụ.

Bomb không nhất thiết cần kích thước đầu ra khổng lồ trong một lần đọc. Kẻ tấn công có thể tạo **nhiều request vừa phải**, nhiều entry của archive hoặc các lớp nén lồng nhau để tích lũy chi phí. Ngoài cạn heap, hệ thống còn có thể gặp **CPU saturation, GC pause, thời gian chờ executor tăng, pool downstream bị chiếm và EventLoop bị bỏ đói**.

Những điều không nên giả định:

- **Content-Length** của HTTP thường nói về số byte của representation đang truyền; khi có Content-Encoding: gzip, nó không cho biết D.
- **Giới hạn TCP frame, WebSocket frame hoặc HTTP chunk** chỉ giới hạn một đơn vị dữ liệu tại tầng tương ứng, không tự bảo đảm giới hạn **thông điệp sau giải nén**.
- **CRC/checksum** của gzip phát hiện lỗi dữ liệu, không chứng minh payload an toàn hoặc đáng tin.
- Một **tỷ lệ nén thấp** không đảm bảo chi phí CPU thấp, nhất là khi có nhiều lớp xử lý, parser phức tạp hoặc các request đồng thời.
- TLS bảo vệ đường truyền; TLS **không** giải quyết giới hạn dữ liệu ở tầng nén ứng dụng.

## 3. Đặt nhiều hạn mức độc lập

Không có một con số maxFrameLength duy nhất bảo vệ được toàn bộ đường xử lý. Phải định nghĩa nhiều ngân sách, tốt nhất theo endpoint, loại payload, principal và khả năng hệ thống.

| Giới hạn | Ví dụ minh họa | Chặn điều gì? |
| --- | --- | --- |
| **Max compressed bytes** | 64 KiB/request | Body nén hoặc dữ liệu đầu vào quá lớn trước khi cấp phát/giải nén |
| **Max decompressed bytes** | 1 MiB/request | Dữ liệu đầu ra quá lớn bất kể tỷ lệ nén |
| **Max expansion ratio** | 100:1 | Payload có độ khuếch đại bất thường, ngay cả khi D chưa chạm hạn mức tuyệt đối |
| **Max concurrent inflations** | 4 task/server instance | Số phép giải nén sử dụng CPU/RAM cùng lúc |
| **Max queued inflations** | 32 task/server instance | Số body nén tồn đọng khi worker bận |
| **Deadline / CPU budget** | Phụ thuộc SLO | Công việc quá lâu, request bị treo hoặc decoder tiêu CPU bất thường |
| **Parser limits** | Độ sâu JSON, số field/list item, kích thước chuỗi | Bùng nổ đối tượng sau khi D đã bị giới hạn |
| **Archive limits** | Số entry, tổng kích thước giải nén, độ sâu lồng nhau | Bomb ở ZIP/TAR/định dạng nhiều file và recursion |

Các con số trên chỉ minh họa cách đặt ngân sách, **không phải chuẩn áp dụng cho mọi dịch vụ**. Chẳng hạn log text có thể đạt tỷ lệ nén cao một cách hợp lệ; giới hạn 100:1 có thể gây false positive. Cần đo tải thật, cấu hình theo endpoint và có cơ chế trả lỗi/ngoại lệ rõ ràng, không bí mật tăng vô hạn hạn mức.

Một phép kiểm tra an toàn theo từng chunk đầu ra:

~~~text
compressedTotal <= MAX_COMPRESSED
decompressedTotal + nextChunk <= MAX_DECOMPRESSED
decompressedTotal + nextChunk <= compressedTotal * MAX_RATIO
activeDecompressions <= MAX_ACTIVE
queuedDecompressions <= MAX_QUEUED
~~~

Tránh tràn số ở phép cộng/nhân bằng cách dùng long, kiểm tra số còn lại trước khi cộng hoặc dùng phép chia an toàn. Đối với stream, tỷ lệ đo trên vài byte đầu có thể rất lớn hoặc nhiễu; nên kết hợp ratio với giới hạn tuyệt đối và định nghĩa rõ cửa sổ đo. Nếu một request có **C = 0**, không chia D/C: đó là đầu vào rỗng hoặc sai định dạng theo chính sách giao thức.

**Thứ tự áp dụng rất quan trọng:** từ chối input vượt max compressed càng sớm càng tốt; bộ giải nén phải kiểm soát số byte đầu ra khi tạo chúng; bộ parser tiếp tục có giới hạn riêng sau khi giải nén.

## 4. Vị trí kiểm soát trong pipeline Netty

Đối với request HTTP nén gzip, luồng xử lý có thể được bố trí như sau:

~~~mermaid
flowchart TD
    A[Socket + TLS / SslHandler] --> B[HttpServerCodec]
    B --> C{Header và encoding hợp lệ?}
    C -- Không --> X[Trả lỗi và đóng/thoát theo chính sách]
    C -- Có --> D[Giới hạn byte nén thực nhận]
    D --> E[Admission: worker và queue có chỗ?]
    E -- Không --> Y[503 / giảm tốc]
    E -- Có --> F[Giải nén có giới hạn output, ratio, thời gian]
    F --> G{Đủ hạn mức?}
    G -- Không --> Z[413 / hủy tài nguyên]
    G -- Có --> H[Parse với limit + validate schema]
    H --> I[Business handler]
    I --> J[Response]
~~~

Có hai kiểu triển khai chính:

**A. Tập hợp body nén có hạn mức rồi đưa sang worker.** Phù hợp khi body nén được phép khá nhỏ. Netty HttpObjectAggregator giới hạn kích thước body **đang ở dạng nén**, sau đó code giải nén từng chunk trong executor và kiểm tra số byte đầu ra trước khi ghi vào buffer. Dễ hiểu, dễ test, nhưng vẫn dùng bộ nhớ để giữ toàn bộ body nén và không phù hợp upload lớn.

**B. Streaming thực sự.** Đếm compressed bytes trên luồng inbound, giải nén từng phần bằng decoder có khả năng hạn chế kích thước output trước khi cấp phát, đồng thời theo dõi decompressed bytes và đẩy dữ liệu vào parser incremental có hạn mức. Đây là cách phù hợp cho payload lớn/luồng dài, nhưng khó bảo đảm ownership, thứ tự và flow control hơn.

Một pipeline có **HttpContentDecompressor → HttpObjectAggregator** chỉ giới hạn body sau khi đã đi qua decompressor; decoder có thể đã cấp phát output đáng kể trước khi aggregator từ chối. Ngược lại, chỉ đặt **HttpObjectAggregator trước decompressor** giới hạn C nhưng không giới hạn D. Nếu thiết kế streaming bằng các handler riêng, cần bảo vệ **cả C và D** và xem xét giới hạn output ngay bên trong decompressor. Không mặc định rằng thêm một handler “đếm sau giải nén” sẽ ngăn mọi allocation trước đó.

## 5. Ví dụ HTTP gzip với giới hạn chặt, chạy ngoài EventLoop

Giả sử endpoint demo chỉ nhận request HTTP/1.1 có **Content-Encoding: gzip**, tối đa 64 KiB dữ liệu nén, giải nén tối đa 1 MiB và tỷ lệ tối đa 100:1. Ví dụ sử dụng Netty 4.x, Java chuẩn và một ThreadPoolExecutor hữu hạn. Luồng minh họa đóng kết nối sau phản hồi và **chỉ nhận một request đang xử lý trên mỗi Channel**; khi xây dựng HTTP keep-alive/pipelining hoặc HTTP/2, cần xử lý nhiều request/stream riêng.

### 5.1. Cấu hình pipeline và worker ở cấp ứng dụng

~~~java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final int MAX_COMPRESSED = 64 * 1024;

ThreadPoolExecutor inflationPool = new ThreadPoolExecutor(
    4, 4, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(32),
    new ThreadPoolExecutor.AbortPolicy()
);

// Trong ChannelInitializer.initChannel(), sau SslHandler khi dùng TLS:
ChannelPipeline p = ch.pipeline();
p.addLast("httpCodec", new HttpServerCodec(4096, 8192, 8192));
p.addLast("compressedAggregator",
    new HttpObjectAggregator(MAX_COMPRESSED, true));
p.addLast("gzipGuard", new SafeGzipHandler(inflationPool));

// Pool tạo một lần tại cấp server, shutdown khi dừng ứng dụng,
// sau khi ngừng nhận kết nối và xử lý/hủy các tác vụ còn tồn đọng.
~~~

Trong pipeline này **không đặt HttpContentDecompressor phía trước aggregator**. Body vẫn ở dạng nén khi Netty áp dụng MAX_COMPRESSED. HttpObjectAggregator còn có thể từ chối body quá lớn hoặc Expect header không hợp lệ; pipeline production cần cơ chế exceptionCaught phù hợp để giải phóng tài nguyên và phản hồi/đóng kết nối. Đối với hệ thống phải reject client chưa xác thực trước khi nhận body, cần thêm tầng kiểm tra header, rate limit và admission trước bước aggregate.

### 5.2. Handler chuyển dữ liệu sở hữu riêng sang worker

Handler chỉ copy tối đa MAX_COMPRESSED byte rồi submit sang pool. SimpleChannelInboundHandler tự release FullHttpRequest sau channelRead0; **không giữ ByteBuf của request** cho callback chạy muộn.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;
import java.io.IOException;
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class SafeGzipHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private static final int MAX_COMPRESSED = 64 * 1024;
    private final Executor inflationPool;
    private boolean inFlight; // Chỉ truy cập trên EventLoop của Channel.

    public SafeGzipHandler(Executor inflationPool) {
        this.inflationPool = inflationPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, FullHttpRequest req) {
        if (inFlight) {
            replyAndClose(ctx, HttpResponseStatus.TOO_MANY_REQUESTS,
                "{\"error\":\"one_request_at_a_time\"}");
            return;
        }
        if (!req.decoderResult().isSuccess()) {
            replyAndClose(ctx, HttpResponseStatus.BAD_REQUEST,
                "{\"error\":\"invalid_http\"}");
            return;
        }

        List<String> encodings =
            req.headers().getAll(HttpHeaderNames.CONTENT_ENCODING);
        if (encodings.size() != 1 ||
                !"gzip".equalsIgnoreCase(encodings.get(0).trim())) {
            replyAndClose(ctx, HttpResponseStatus.UNSUPPORTED_MEDIA_TYPE,
                "{\"error\":\"gzip_required\"}");
            return;
        }

        int compressedSize = req.content().readableBytes();
        if (compressedSize == 0 || compressedSize > MAX_COMPRESSED) {
            replyAndClose(ctx, HttpResponseStatus.REQUEST_ENTITY_TOO_LARGE,
                "{\"error\":\"compressed_size_limit\"}");
            return;
        }

        // Sở hữu độc lập với FullHttpRequest được auto-release.
        byte[] compressed = new byte[compressedSize];
        req.content().getBytes(req.content().readerIndex(), compressed);
        inFlight = true;

        try {
            inflationPool.execute(() -> {
                HttpResponseStatus status;
                String json;
                try {
                    byte[] decoded = SafeGzip.inflate(compressed);
                    // Phần parse/business thật cũng chạy trong worker,
                    // với các giới hạn cấu trúc và schema riêng.
                    status = HttpResponseStatus.OK;
                    json = "{\"decodedBytes\":" + decoded.length + "}";
                } catch (SafeGzip.LimitExceeded ex) {
                    status = HttpResponseStatus.REQUEST_ENTITY_TOO_LARGE;
                    json = "{\"error\":\"expanded_size_or_ratio_limit\"}";
                } catch (IOException ex) {
                    status = HttpResponseStatus.BAD_REQUEST;
                    json = "{\"error\":\"invalid_gzip\"}";
                } catch (RuntimeException ex) {
                    status = HttpResponseStatus.INTERNAL_SERVER_ERROR;
                    json = "{\"error\":\"processing_failed\"}";
                }

                final HttpResponseStatus resultStatus = status;
                final String resultJson = json;
                try {
                    ctx.channel().eventLoop().execute(() -> {
                        if (!ctx.channel().isActive()) return;
                        replyAndClose(ctx, resultStatus, resultJson);
                    });
                } catch (RejectedExecutionException ignored) {
                    // EventLoop đã shutdown; xử lý cleanup qua lifecycle.
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight = false;
            replyAndClose(ctx, HttpResponseStatus.SERVICE_UNAVAILABLE,
                "{\"error\":\"server_busy\"}");
        }
    }

    private static void replyAndClose(
            ChannelHandlerContext ctx,
            HttpResponseStatus status, String json) {
        byte[] data = json.getBytes(StandardCharsets.UTF_8);
        ByteBuf payload = Unpooled.wrappedBuffer(data);
        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status, payload);
        response.headers().set(HttpHeaderNames.CONTENT_TYPE,
            "application/json; charset=UTF-8");
        response.headers().setInt(
            HttpHeaderNames.CONTENT_LENGTH, payload.readableBytes());
        response.headers().set(
            HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE);
        ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE);
    }
}
~~~

**Lưu ý khi vận dụng:** đoạn code minh họa chính sách *gzip-only*. Endpoint bình thường có thể chấp nhận **identity** (không nén) và **gzip**, nhưng phải quyết định rõ cho từng loại; không lặng lẽ coi Content-Encoding không hỗ trợ là identity. Nếu có nhiều giá trị Content-Encoding hoặc nhiều lớp nén, cần định nghĩa cách giải mã và áp dụng hạn mức **cho từng bước cùng tổng đầu ra**. Handler demo gửi một phản hồi rồi đóng Channel; nếu client pipelining gửi request thứ hai khi request đầu còn chạy, handler đóng để từ chối, vì vậy ví dụ chưa phải bộ triển khai HTTP/1.1 pipelining production.

### 5.3. Giải nén tăng dần và kiểm tra **trước khi ghi output**

SafeGzip.inflate() dưới đây được gọi **chỉ trên worker**. Nó đọc GZIP theo các mảnh 8 KiB, đếm đầu ra thực và từ chối **trước khi ghi mảnh vượt ngân sách** vào ByteArrayOutputStream. Việc đọc đến EOF còn giúp GZIPInputStream kiểm tra cấu trúc/checksum của stream.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

public final class SafeGzip {
    private static final int MAX_EXPANDED = 1024 * 1024;
    private static final long MAX_RATIO = 100L;
    private static final int CHUNK = 8192;

    private SafeGzip() {}

    public static final class LimitExceeded extends IOException {
        public LimitExceeded(String message) {
            super(message);
        }
    }

    public static byte[] inflate(byte[] compressed) throws IOException {
        if (compressed == null || compressed.length == 0 ||
                compressed.length > 64 * 1024) {
            throw new LimitExceeded("Compressed size not allowed");
        }
        long ratioLimit = (long) compressed.length * MAX_RATIO;
        int total = 0;
        byte[] chunk = new byte[CHUNK];

        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(compressed))) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            int n;
            while ((n = gzip.read(chunk)) != -1) {
                if (n == 0) continue;
                long nextTotal = (long) total + n;
                if (nextTotal > MAX_EXPANDED || nextTotal > ratioLimit) {
                    throw new LimitExceeded("Expanded budget exceeded");
                }
                out.write(chunk, 0, n); // Chỉ cấp phát sau khi kiểm tra.
                total = (int) nextTotal;
            }
            return out.toByteArray();
        }
    }
}
~~~

Ví dụ trên giới hạn mảng đầu ra trước khi tăng trưởng vượt hạn mức, nhưng **không phải hard real-time CPU limiter**: mỗi lần gzip.read() vẫn phải thực hiện công việc giải nén, và ByteArrayOutputStream có thể cấp phát dư capacity theo chiến lược tăng kích thước. Vì input nén đã bị giới hạn, output bị giới hạn và số worker/queue hữu hạn, nguy cơ được khoanh vùng tốt hơn. Với payload lớn, cần API giải nén streaming có giới hạn buffer và kiểm soát output chặt hơn thay vì trả cả byte[].

**Không đưa gzip.read() vào EventLoop**, kể cả dữ liệu đầu vào nhỏ. Không dùng CompletableFuture.join() trên EventLoop để chờ worker. Cấu hình timeout tổng không tự dừng một GZIPInputStream.read() đang chiếm CPU: phải kết hợp input/output budget, mức song song hữu hạn, deadline, điều phối/cancel theo khả năng decoder và cô lập tài nguyên cho tác vụ không thể hủy an toàn.

## 6. Vì sao cần giới hạn tại nhiều vị trí?

Một decoder có thể giải phóng dữ liệu thành nhiều message; kiểm tra size từng message không đủ nếu **tổng kích thước** của một logical request lớn. Ngược lại, bộ đếm tổng sau decoder cũng có thể phát hiện quá muộn nếu decoder đã tạo một buffer lớn ngay trong một lần gọi.

Với streaming, cần thống nhất vòng đời một request:

~~~text
HTTP request headers
  -> start a new per-request budget
  -> each compressed chunk: increment actual input bytes
  -> decompressor: refuse output beyond remaining budget
  -> each expanded chunk: increment expanded bytes
  -> parser: enforce depth, entries and field limits
  -> LastHttpContent / completion: validate final state and release budget
~~~

**Đếm tổng byte thực nhận** và không chỉ tin vào Content-Length, vì Transfer-Encoding: chunked có thể không khai báo độ dài trước. Với HTTP/1.1, các body được phân định theo từng request; với HTTP/2, logical request nằm trên từng stream, nhiều stream có thể hoạt động đồng thời trên cùng connection. Bộ đếm phải gắn đúng **request/stream**, không dùng một biến currentRequestBytes chung trên parent TCP Channel.

Một cách bố trí tham khảo khi dùng Netty HttpContentDecompressor:

~~~text
HttpServerCodec
  -> compressed-byte counter (trước giải nén)
  -> HttpContentDecompressor
  -> expanded-byte counter (sau giải nén)
  -> HttpObjectAggregator (giới hạn sau giải nén)
  -> handler nghiệp vụ
~~~

Sơ đồ này cung cấp các lớp kiểm tra kích thước, nhưng chưa đủ để tuyên bố có **hard allocation cap**: HttpContentDecompressor có thể tạo đầu ra trước khi expanded-byte counter được gọi. Nếu yêu cầu giới hạn bộ nhớ chặt ở mức decoder, cần dùng hoặc tự xây bộ giải nén hỗ trợ **remaining output budget**, output chunk hữu hạn, và kiểm tra hạn mức *trong vòng lặp giải nén*, cộng với flow control và kiểm soát concurrent tasks. Đừng chỉ thêm một counter phía cuối pipeline rồi xem như mọi rủi ro đã được loại bỏ.

Ở các giao thức khác, cơ chế theo dõi phải bao trùm **toàn bộ thông điệp logic**, không dừng ở một frame. Ví dụ, WebSocket cho phép một message chia thành frame đầu và các continuation frame; với permessage-deflate, giới hạn phải tính byte sau giải nén của **cả message**. Netty có cơ chế xử lý compression extension nhưng cấu hình mặc định không có nghĩa đã đáp ứng chính sách tài nguyên riêng của ứng dụng.

## 7. ByteBuf, ownership và áp lực hàng đợi

Netty dùng ByteBuf/ReferenceCounted để quản lý bộ nhớ. Khi chuyển công việc giải nén sang executor, một lỗi nghiêm trọng là giữ lại ByteBuf inbound sau khi handler đã tự động release nó. Khi worker đọc, ByteBuf có thể đã bị giải phóng hoặc bị tái sử dụng.

Hai mô hình sở hữu thường dùng:

1. **Copy byte[] đã giới hạn kích thước** trước khi offload, như SafeGzipHandler. Worker sở hữu dữ liệu riêng, dễ hủy và không phụ thuộc vào vòng đời FullHttpRequest. Chi phí là một bản copy nén có hạn mức.
2. **retain()/release() có chủ sở hữu rõ ràng** khi thật sự cần zero-copy. Phải bảo đảm release ở nhánh xử lý thành công, lỗi, từ chối queue, cancel và shutdown; không dùng ByteBuf mutable đồng thời trên nhiều luồng nếu chưa có hợp đồng thread safety.

**Chặn queue vô hạn là bắt buộc.** Nếu mỗi request giữ 64 KiB input và có 10.000 request chờ worker, chỉ queue input đã có thể chiếm hàng trăm MiB. Trong ví dụ, 4 worker và queue tối đa 32 task giúp ước lượng input được giữ bởi các tác vụ này ở mức tối đa 36 × 64 KiB, chưa kể output của tối đa 4 worker, decoder state, các buffer inbound và metadata. Đây mới là một phần ngân sách tổng: số Channel, pending writes, pipeline, TLS buffer và các pool khác cũng phải được tính.

Tránh RejectedExecutionHandler loại **CallerRunsPolicy** nếu submit từ EventLoop: khi pool đầy, chính EventLoop sẽ chạy đoạn giải nén. Với AbortPolicy, handler nhận RejectedExecutionException rồi trả server_busy/503 hoặc từ chối có kiểm soát. Hạn chế số Channel/request đồng thời và áp dụng rate limit theo principal/IP phù hợp để tránh một client monopolize quota.

Khi dùng ChannelConfig.setAutoRead(false) hoặc kiểm tra Channel.isWritable(), cần hiểu chúng là **flow control**, không thay cho giới hạn byte giải nén. Dừng đọc không làm biến mất dữ liệu đã nằm trong kernel/Netty buffer, và write watermarks chỉ phản ánh pressure outbound ở những điểm cụ thể.

## 8. Không chỉ gzip: WebSocket, archive và dữ liệu có cấu trúc

### 8.1. WebSocket permessage-deflate

Với WebSocket, compression có thể được thỏa thuận bằng extension, và một thông điệp có thể phân mảnh thành nhiều frame. Giới hạn kích thước một frame nén không đảm bảo kích thước sau giải nén của **toàn message**. Cần:

- Kiểm tra extension được phép thương lượng và policy của server; cân nhắc tắt compression với loại message không cần thiết hoặc client không đáng tin.
- Giới hạn tổng byte nén và byte sau giải nén theo một logical message, xuyên các continuation frame.
- Giới hạn số message đồng thời/in-flight và thời gian hoàn tất message; không giữ fragment vô hạn khi peer gửi chậm.
- Chú ý context takeover có thể tăng hiệu quả nén và ảnh hưởng trạng thái compressor/decompressor giữa các message; cân nhắc cấu hình no-context-takeover nếu phù hợp giao thức và yêu cầu bảo mật.
- Parse text/JSON sau giải nén với giới hạn riêng; xác thực nội dung và tránh xử lý CPU nặng trên EventLoop.

### 8.2. ZIP, tar và các gói đính kèm

Một ZIP có thể chứa hàng nghìn file nhỏ, entry cực lớn, nhiều lớp archive lồng nhau hoặc metadata khai kích thước không đúng. Chỉ kiểm tra kích thước ZIP đầu vào và tin trường uncompressedSize trong entry là chưa đủ. Khi giải nén archive, nên giới hạn **tổng byte thực giải nén qua mọi entry**, số file, kích thước từng entry, độ sâu lồng nhau, thời gian và tỷ lệ phình; reject entry bất thường.

Ngoài decompression bomb, việc ghi file đã giải nén xuống đĩa phải ngăn **path traversal** (đường dẫn thoát khỏi thư mục đích), symlink hoặc tên tệp đụng nhau. Đây là lớp bảo vệ bổ sung, không làm thay đổi nguyên tắc giới hạn tài nguyên.

### 8.3. Parser sau giải nén cũng có thể bị tấn công

Ngay cả khi D <= 1 MiB, JSON/XML/Protobuf hoặc schema ứng dụng có thể tạo nhiều object, nesting sâu, chuỗi rất dài hoặc phép xử lý có chi phí phi tuyến. Áp dụng giới hạn độ sâu, số phần tử, độ dài chuỗi, kích thước collection, quyền truy cập và số thao tác downstream. Không trả thẳng toàn bộ payload lỗi vào log hoặc response.

## 9. Xử lý lỗi, timeout và quan sát hệ thống

| Tình huống | Phản hồi đề xuất | Tài nguyên cần dọn |
| --- | --- | --- |
| Byte nén vượt hạn mức | 413 Payload Too Large (hoặc mã tương đương của protocol) | Release inbound, hủy luồng body hoặc đóng Channel theo policy |
| Byte sau giải nén hoặc ratio vượt hạn mức | 413 Payload Too Large | Dừng decoder sớm, release output đã giữ, không parse tiếp |
| Gzip hỏng hoặc encoding không hỗ trợ | 400 Bad Request / 415 Unsupported Media Type | Đóng/hoàn tất decoder và request state |
| Executor queue đầy | 503 Service Unavailable / mã retryable thích hợp | Không để task bị giữ ngoài queue, không chạy blocking trên EventLoop |
| Deadline hết hạn | Timeout theo hợp đồng API | Đánh dấu request completed một lần, hủy khi có thể và bỏ kết quả muộn |
| Client ngắt kết nối | Không còn phản hồi trên Channel cũ | Release ByteBuf, dọn timeout/queue, kết thúc trace |

Khi một worker hoàn tất sau timeout hoặc sau khi Channel đã đóng, callback trở về EventLoop phải kiểm tra **request generation, trạng thái pending và Channel còn active** trước khi gửi response. Một Future bị cancel không bảo đảm lập tức dừng một decoder blocking; hạn mức thực thi và cleanup của worker phải tồn tại độc lập.

Đừng ghi toàn bộ nội dung payload vào log để “điều tra zip bomb”. Ghi các trường an toàn như requestId, IP/tenant đã xử lý theo chính sách, encoding, C, D đã quan sát, ratio, nguyên nhân từ chối, thời gian decode và số task đang chờ. Giới hạn cardinality của nhãn metric, không dùng raw URL/query hay user input tùy ý làm nhãn.

Các metric hữu ích:

- compressed_body_bytes và decompressed_body_bytes theo histogram;
- expansion_ratio, decompression_duration và số lần vượt mỗi ngưỡng;
- active_inflations, queued_inflations, rejected_inflations;
- số request 413/400/415/503;
- event_loop_lag, heap usage, GC pauses và outbound pending bytes;
- lượng request bị hủy hoặc lỗi sau khi client disconnect.

Một đợt DoS có thể làm tăng queue wait và event loop lag trước khi xảy ra OOM. Theo dõi **cả CPU lẫn backlog** để phát hiện sớm.

## 10. Các lỗi triển khai phổ biến

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra Content-Length | Không biết D; không chặn chunked/metadata sai | Đếm byte thực nhận và byte sau giải nén |
| Chỉ cấu hình maxChunkSize hoặc WebSocket maxFrameSize | Một logical message vẫn rất lớn | Đặt quota theo toàn request/message sau giải nén |
| Chỉ đặt HttpObjectAggregator trước decompressor | Body nén nhỏ nhưng D không giới hạn | Đặt budget output trong lúc giải nén |
| Chỉ đặt counter sau decompressor | Decoder có thể đã allocate lớn trước khi counter chạy | Hạn chế output trong decoder, streaming buffer hữu hạn |
| GZIPInputStream.read trên EventLoop | Mọi Channel chung EventLoop bị chậm | Offload sang pool hữu hạn và xử lý async |
| Sử dụng queue vô hạn | Request nhỏ tích lũy thành OOM | Admission control, queue bound, rejection |
| Dùng CallerRunsPolicy | EventLoop chạy task giải nén khi worker đầy | AbortPolicy hoặc policy không chặn EventLoop |
| Tin ZIP metadata là kích thước thật | Có thể bị khai sai hoặc nested bomb | Đếm byte đã giải nén, giới hạn entry/depth/tổng |
| Retain ByteBuf sai hoặc quên release | Use-after-release hoặc rò rỉ direct memory | Copy bounded input hoặc retain/release theo ownership |
| Timeout nhưng vẫn parse/gửi response | CPU và memory tiếp tục bị tiêu thụ | Deadline + trạng thái request + hủy/bỏ late result |

## 11. Kiểm thử bằng EmbeddedChannel và test tích hợp

**EmbeddedChannel** phù hợp để kiểm tra pipeline, phân loại lỗi và ownership ByteBuf ở mức handler. Với code offload sang executor thật, có thể dùng một executor giả điều khiển được hoặc latch/Future để xác minh thời điểm callback về EventLoop; dùng runPendingTasks() của EmbeddedChannel khi phù hợp. Không đánh giá tính đúng đắn chủ yếu dựa trên Thread.sleep().

Các ca quan trọng:

1. **Payload bình thường:** gzip nhỏ, D dưới cả max output và max ratio; response OK, body chính xác.
2. **Giới hạn C:** body nén vượt 64 KiB hoặc Transfer-Encoding: chunked tăng dần vượt max; request bị từ chối trước khi worker giải nén.
3. **Giới hạn D:** gzip có kích thước nén nhỏ nhưng giải nén lớn hơn 1 MiB; decoder dừng trước khi ghi chunk vượt ngưỡng.
4. **Giới hạn ratio:** body nén rất hiệu quả tạo D dưới 1 MiB nhưng vượt tỷ lệ 100:1; nhận lỗi theo chính sách.
5. **Đúng biên:** D bằng đúng hạn mức được chấp nhận; D lớn hơn 1 byte bị từ chối.
6. **Dữ liệu hỏng:** header gzip lỗi, CRC sai, stream thiếu footer, payload rỗng; trả lỗi phù hợp, không lộ exception nội bộ.
7. **Encoding không hỗ trợ:** identity hoặc encoding lồng nhau tại endpoint gzip-only; trả 415, không giải mã nhầm.
8. **Pool đầy:** active worker và queue bị chiếm; task mới bị reject, EventLoop vẫn phản hồi, không xuất hiện CallerRunsPolicy.
9. **Disconnect/timeout:** client đóng trong khi worker đang inflate; không ghi response muộn, không giữ buffer/tracing span vô hạn.
10. **Nhiều request song song:** hạn mức inflight toàn hệ thống được tuân thủ; không bị OOM do queue hoặc output đang sống.
11. **WebSocket fragmented:** tổng D của một message vượt giới hạn dù từng frame nhỏ; không bỏ qua continuation frame.
12. **Archive lồng nhau và parser sâu:** giới hạn tổng extracted bytes, entry count, nesting và parser depth hoạt động độc lập.

Để tạo dữ liệu kiểm thử, có thể nén lặp nhiều ký tự hoặc byte 0 trong bộ nhớ **với kích thước đã biết và nằm trong môi trường test cô lập**, rồi kiểm tra kết quả từ chối mà không cần tạo file bomb khổng lồ trên đĩa. Test hiệu năng cuối cùng cần server thực, nhiều Channel, đo heap/direct memory, CPU và EventLoop latency để đánh giá mức tải phục hồi của hệ thống.

### Bài tập tình huống

Một server Netty nhận HTTP POST chứa gzip JSON cho chức năng nhập lô sản phẩm. Doanh nghiệp cho phép tối đa 128 KiB dữ liệu nén, 2 MiB dữ liệu giải nén và 20 tác vụ giải nén đồng thời; khách hàng có thể mở nhiều kết nối.

Hãy thiết kế luồng nhận request sao cho:

- Mọi byte nén đều được đếm, kể cả HTTP chunked và các request không có Content-Length;
- Đầu ra gzip bị giới hạn **ngay trong lúc decoder tạo dữ liệu**;
- Parse JSON có giới hạn depth, số item và độ dài chuỗi;
- Worker pool và queue có hạn mức toàn cục; EventLoop không phải gọi gzip.read();
- Có cơ chế ứng xử khi client ngắt kết nối, queue đầy, gzip hỏng, output vượt giới hạn;
- Có metric theo dõi C, D, tỷ lệ phình, thời gian giải nén, số reject và event loop lag.

**Tiêu chí đạt:** request hợp lệ được xử lý; payload vượt bất kỳ ngưỡng nào bị chặn có kiểm soát; không có nhánh giải nén chạy trên EventLoop; mỗi ByteBuf và task có vòng đời rõ ràng; test concurrency không tạo queue/output không giới hạn.

## 12. Checklist trước khi đưa vào production

- Đã xác định mọi nơi có giải nén: HTTP, WebSocket extension, custom codec, file đính kèm, nested archive?
- Giới hạn byte nén dựa trên **dữ liệu thực nhận**, độc lập với Content-Length?
- Có giới hạn byte sau giải nén, tỷ lệ phình và output allocation **trước khi vượt ngưỡng**?
- Có giới hạn tổng message qua nhiều HTTP chunk/WebSocket continuation frame?
- Decoder CPU nặng được chạy trên executor có concurrency/queue hữu hạn?
- Có timeout, cancellation và cleanup khi request lỗi, bị từ chối hoặc Channel đóng?
- Có giới hạn JSON/XML/schema và số file/độ sâu archive sau giải nén?
- Có quản lý đúng ByteBuf reference counting, tránh chuyển buffer auto-release sang worker?
- Có phản hồi 400/413/415/503 phù hợp, logging có cấu trúc và không lộ payload nhạy cảm?
- Đã thử dữ liệu hợp lệ, đúng biên, oversized, ratio cực cao, malformed, queue đầy và nhiều Channel đồng thời?

Đối với Netty, bảo vệ khỏi decompression bomb là sự phối hợp của **giới hạn đầu vào, giới hạn đầu ra ngay tại decoder, giới hạn chi phí đồng thời và kiểm soát tầng parse nghiệp vụ**. Tách giải nén khỏi EventLoop giúp bảo vệ khả năng phản hồi mạng; các ngân sách tài nguyên và kiểm thử ranh giới mới là phần quyết định liệu một payload nén có thể làm cạn hệ thống hay không.
