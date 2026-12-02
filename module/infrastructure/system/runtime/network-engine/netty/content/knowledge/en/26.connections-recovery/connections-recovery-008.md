# Khôi phục xác thực, đăng ký và trạng thái phiên

## 1. Kết nối trở lại chưa có nghĩa phiên nghiệp vụ đã trở lại

Netty tổ chức I/O bất đồng bộ bằng **EventLoop, Channel, pipeline handler và codec**. Sau một lần mất mạng, client có thể tạo Channel mới và kết nối TCP/WebSocket thành công. Nhưng Channel mới không tự động kế thừa danh tính đã xác thực, các đăng ký nhận dữ liệu hoặc vị trí xử lý sự kiện của Channel cũ.

Ví dụ: ứng dụng theo dõi đơn hàng đăng ký luồng cập nhật **orders/customer-42**. Mạng gián đoạn 20 giây. Nếu client chỉ nhìn vào sự kiện channelActive() rồi báo “Đã kết nối”, server có thể vẫn chưa chấp nhận người dùng, chưa phục hồi subscription và đã bỏ lỡ nhiều cập nhật đơn hàng.

Trong chương **Kết nối và phục hồi** của module RUNTIME_NETWORK_ENGINE_NETTY, mục tiêu là khôi phục **khả năng phục vụ nghiệp vụ** thay vì chỉ khôi phục socket. Trong bài này, “đăng ký” có nghĩa là đăng ký lại các topic, stream, nhóm nhận tin hoặc kênh sự kiện (SUBSCRIBE/JOIN) sau reconnect; không phải đăng ký tài khoản người dùng lần đầu.

Quá trình thành công khi có thể trả lời rõ:

1. Channel mới đã hoàn tất TLS handshake và xác minh đúng server?
2. Principal/tenant trên Channel mới đã được xác thực và phân quyền?
3. Server chấp nhận tiếp tục phiên cũ, hay yêu cầu tạo phiên mới?
4. Mỗi subscription mong muốn đã được server xác nhận?
5. Các sự kiện bị lỡ đã được replay, bù dữ liệu hoặc full resync?
6. Có callback trễ của Channel cũ có thể thay đổi trạng thái của Channel mới?

Một boolean connected không biểu diễn được toàn bộ những điều kiện trên.

## 2. Ba tầng trạng thái khác nhau

| Tầng | Dữ liệu thường thấy | Cách xử lý khi reconnect |
| --- | --- | --- |
| **Transport** | TCP socket, Channel, TLS, idle timer, decoder, outbound buffer | Tạo mới theo vòng đời kết nối; không tái dùng trạng thái decoder cũ |
| **Danh tính và quyền** | Principal, tenant, access token, quyền xem topic | Xác thực trên kết nối mới và kiểm tra quyền hiện hành |
| **Phiên nghiệp vụ** | Subscription mong muốn, cursor đã xử lý, request idempotency, resume ticket | Lưu tách khỏi Channel và phục hồi có điều kiện |

Một Channel có vòng đời khác với session nghiệp vụ. Một người dùng có thể mở nhiều Channel; một session có thể tồn tại lâu hơn một TCP connection hoặc bị thu hồi khi logout, hết hạn, đổi quyền hay chuyển node.

**Access token** chứng minh quyền truy cập theo chính sách xác thực. **Resume ticket** là vé phiên được server cấp, thường ở dạng opaque và có TTL, dùng để đề nghị phục hồi; nó không được mặc nhiên cho phép bỏ qua xác thực. **Desired subscriptions** là danh sách client muốn nhận; **confirmed subscriptions** là danh sách server đã ACK **trên generation kết nối mới**. **Acked cursor** là vị trí dữ liệu đã xử lý bền vững, không đơn thuần là byte đã nhận trên socket.

Không log access token, cookie, credential, resume ticket hoặc thông tin xác thực nhạy cảm. Khi lưu ticket lâu dài, áp dụng bảo vệ secret, TTL và xóa khi người dùng logout.

## 3. Trình tự phục hồi

~~~mermaid
sequenceDiagram
    participant C as Client Netty
    participant S as Server Netty
    participant A as Auth / Session Store
    participant B as Broker / Event Store
    C->>S: TCP connect
    C<->>S: TLS handshake + xác minh server
    C->>S: AUTH (credential hợp lệ)
    S->>A: Verify principal, tenant, expiry, revocation
    A-->>S: Identity + quyền hiện hành
    S-->>C: AUTH_OK / AUTH_DENIED
    C->>S: RESUME (ticket, durable cursors)
    S->>A: Verify ticket, TTL, owner, generation
    alt Có thể resume
        S-->>C: RESUME_OK (ticket mới, generation)
    else Không thể resume
        S-->>C: RESUME_REJECTED
        C->>S: FULL_SYNC theo giao thức
    end
    C->>S: SUBSCRIBE (topic, cursor, request id)
    S->>A: Re-authorize từng topic
    S->>B: Attach stream / replay
    S-->>C: SUB_OK / SUB_DENIED
    B-->>C: Các EVENT bị lỡ
    S-->>C: SYNC_COMPLETE + watermarks
    C->>C: READY khi đủ điều kiện
~~~

Thứ tự điển hình: **connect → TLS → authenticate → resume → resubscribe → catch-up → READY**. Một giao thức có thể gộp bước hoặc resume tự phục hồi subscription, nhưng ý nghĩa từng ACK phải được quy định rõ. Không gửi SUBSCRIBE lặp nếu giao thức không hỗ trợ idempotency.

Trạng thái **READY** nên được phát cho nghiệp vụ chỉ sau khi các subscription bắt buộc được xác nhận và client biết dữ liệu đã đồng bộ tới watermark nào. Nếu một topic tùy chọn không phục hồi, ứng dụng cần một trạng thái như **DEGRADED**; nếu topic bắt buộc bị từ chối, không âm thầm báo READY.

## 4. State machine của client

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: start / retry
    CONNECTING --> TLS_HANDSHAKE: TCP connected
    CONNECTING --> WAIT_RETRY: network error
    TLS_HANDSHAKE --> AUTHENTICATING: TLS OK
    TLS_HANDSHAKE --> STOPPED: certificate không tin cậy
    AUTHENTICATING --> RESUMING: AUTH_OK
    AUTHENTICATING --> REAUTH_REQUIRED: token invalid/expired
    RESUMING --> RESTORING: RESUME_OK
    RESUMING --> FULL_SYNC: resume bị từ chối
    FULL_SYNC --> RESTORING: snapshot hợp lệ
    RESTORING --> READY: SUB ACK + catch-up xong
    RESTORING --> DEGRADED: topic tùy chọn lỗi
    READY --> WAIT_RETRY: channelInactive
    DEGRADED --> WAIT_RETRY: channelInactive
    WAIT_RETRY --> CONNECTING: backoff + jitter
    REAUTH_REQUIRED --> AUTHENTICATING: credential mới
    READY --> STOPPED: stop / logout
~~~

Mọi trạng thái đang chờ ACK đều có **deadline**; quá hạn thì hủy request và đi theo chính sách retry hoặc resync. Lỗi chứng chỉ, hostname hoặc trust configuration không được “sửa” bằng cách tắt kiểm tra TLS hoặc chuyển sang plaintext.

Ba nhóm lỗi cần xử lý khác nhau:

| Nhóm | Ví dụ | Phản ứng hợp lý |
| --- | --- | --- |
| **Tạm thời** | mạng đứt, DNS tạm lỗi, server quá tải | Retry có exponential backoff và jitter |
| **Cần xác thực lại** | token hết hạn, refresh thất bại, phiên bị revoke | Refresh credential bằng luồng phù hợp hoặc yêu cầu đăng nhập; không retry vô hạn cùng token |
| **Không thể giữ trạng thái cũ** | resume ticket hết hạn, replay history đã bị xóa, quyền subscribe bị thu hồi | Full resync hoặc báo tính năng không khả dụng; không đoán dữ liệu đã đủ |

## 5. Thiết kế hợp đồng giao thức

Trước khi viết handler Netty, định nghĩa ý nghĩa lệnh/ACK ở tầng ứng dụng. Các message sau **chỉ là ví dụ**, không phải frame có sẵn của Netty:

| Thông điệp | Hợp đồng tối thiểu |
| --- | --- |
| **AUTH(token, clientInstanceId)** | Server verify token, trả AUTH_OK(sessionId) hoặc AUTH_DENIED(reason) |
| **RESUME(ticket, ackedOffsets)** | Server kiểm tra TTL, principal, tenant, generation; trả RESUME_OK hoặc RESUME_REJECTED |
| **SUBSCRIBE(topic, afterOffset, requestId)** | Server kiểm tra quyền, attach stream; trả SUB_OK hoặc SUB_DENIED |
| **EVENT(topic, offset, eventId, payload)** | Có ID/offset đủ để phát hiện trùng và xác định thứ tự |
| **ACK(topic, offset)** | Client xác nhận mốc đã xử lý theo giao ước |
| **SYNC_COMPLETE(watermarks)** | Server công bố replay/snapshot đạt mốc nào trên từng stream |
| **PING/PONG** | Phát hiện transport không đáp ứng, không thay cho AUTH hay SYNC |

ACK nghiệp vụ khác với ChannelFuture hoàn tất khi gọi writeAndFlush(). Một write future báo trạng thái thao tác ghi của Netty, **không chứng minh** server đã xử lý AUTH hoặc áp dụng SUBSCRIBE. Client chỉ chuyển state khi nhận đúng response protocol và request ID thuộc generation hiện hành.

**SUBSCRIBE phải idempotent** hoặc có quy tắc thay thế rõ: retry sau khi mất SUB_OK không được tạo hai subscriber logic cho cùng một yêu cầu. Server có thể deduplicate bằng requestId và ràng buộc với principal/topic/generation.

Ví dụ sau khi khôi phục:

~~~json
{
  "generation": 18,
  "desiredTopics": ["orders", "billing"],
  "confirmedTopics": ["orders", "billing"],
  "lastCommittedOffsets": {"orders": 184, "billing": 92},
  "replayWatermarks": {"orders": 201, "billing": 98},
  "ready": true
}
~~~

Đây là JSON minh họa; ready chỉ đúng nếu client đã thực sự đồng bộ tới các watermark tương ứng theo định nghĩa của hệ thống.

## 6. State nào phải tồn tại ngoài Channel?

~~~text
ConnectionState (mỗi Channel / mỗi generation)
  phase
  inFlightAuth
  pendingSubscribeAcks
  handshakeDeadlines
  activeChannel

SessionSnapshot (nằm ngoài Channel; có thể lưu durable)
  principalOrTenantKey
  desiredTopics
  lastDurablyCommittedOffsetByTopic
  resumeTicket + expiry
  schemaVersion

ServerSessionState (session store có TTL)
  authenticatedIdentity
  sessionId, activeGeneration, currentOwner
  subscriptionMetadata
  replayCursor
  revoked / expired
~~~

Một client chỉ cần phục hồi sau TCP reset có thể giữ SessionSnapshot trong RAM, nhưng nếu phải chịu cả process crash thì cần lưu durable các topic và cursor cần thiết. Server nhiều node thường cần shared store/broker hoặc chiến lược owner/affinity với cơ chế failover. Sticky session có thể giúp giảm chi phí chuyển trạng thái, nhưng không giải quyết được sự cố khi node cũ biến mất.

**Cursor phải phản ánh công việc đã commit.** Quy trình an toàn:

1. Nhận EVENT có eventId và offset.
2. Xử lý idempotent hoặc ghi qua transaction/unique key để không nhân đôi side effect.
3. Commit thay đổi nghiệp vụ cùng checkpoint đáng tin cậy.
4. Chỉ sau commit thành công mới phát ACK và cập nhật durable cursor.

Nếu ACK ngay khi decode frame rồi crash trước khi xử lý, reconnect sẽ bỏ qua sự kiện chưa được áp dụng. Ngược lại, nếu commit xong nhưng ACK mất trên đường mạng, server có thể replay event cũ: client phải chịu được duplicate delivery. Cursor + replay thường giúp triển khai **at-least-once**, không tự tạo exactly-once end-to-end.

Nếu sự kiện thuộc nhiều topic/partition, quản lý offset **theo từng stream**; một global counter có thể bỏ sót dữ liệu không cùng thứ tự. Khi worker xử lý song song, không ACK vượt một **khoảng hở**: đã commit offset 101 và 103 nhưng 102 còn pending thì chỉ có thể công bố tiến độ liên tục tới 101.

## 7. Xử lý TLS → AUTH → RESUME → SUBSCRIBE trong Netty

Handler bên dưới minh họa orchestration phía client. Các loại **ServerFrame, Auth, AuthOk, Resume, ResumeOk, ResumeRejected, Subscribe, SubOk, SyncDone, AuthDenied, SubDenied, EventData** là DTO của giao thức do ứng dụng định nghĩa, với codec đặt trong pipeline. **Snapshot** được tải trước khi tạo Channel; **CredentialProvider** cấp token bất đồng bộ; **Lifecycle** quản lý generation, retry và thay đổi trạng thái nghiệp vụ. Đây là khung code về lifecycle, không phải một server hoàn chỉnh có thể chạy độc lập.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import java.util.HashSet;
import java.util.Set;

public final class RestoreHandler
        extends SimpleChannelInboundHandler<ServerFrame> {

    private enum Phase {
        WAIT_TLS, AUTH, RESUME, SUBSCRIBE, WAIT_SYNC,
        READY, RESYNC_REQUIRED, CLOSED
    }

    private final long generation;
    private final Snapshot snapshot;
    private final CredentialProvider credentials;
    private final Lifecycle lifecycle;
    private final Set<String> pendingTopics = new HashSet<>();
    private Phase phase = Phase.WAIT_TLS;

    public RestoreHandler(long generation, Snapshot snapshot,
            CredentialProvider credentials, Lifecycle lifecycle) {
        this.generation = generation;
        this.snapshot = snapshot;
        this.credentials = credentials;
        this.lifecycle = lifecycle;
    }

    private boolean current(ChannelHandlerContext ctx) {
        return ctx.channel().isActive()
            && lifecycle.isCurrent(generation, ctx.channel());
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        SslHandler ssl = ctx.pipeline().get(SslHandler.class);
        if (ssl == null) {
            lifecycle.onSecurityFailure("TLS required");
            ctx.close();
            return;
        }
        ssl.handshakeFuture().addListener(future -> {
            if (!current(ctx)) return;
            if (!future.isSuccess()) {
                lifecycle.onHandshakeFailure(future.cause());
                ctx.close();
                return;
            }
            phase = Phase.AUTH;
            credentials.accessTokenAsync().whenComplete((token, error) -> {
                // Completion có thể chạy ngoài EventLoop.
                try {
                    ctx.channel().eventLoop().execute(() -> {
                        if (!current(ctx) || phase != Phase.AUTH) return;
                        if (error != null || token == null) {
                            lifecycle.onCredentialRequired();
                            ctx.close();
                        } else {
                            ctx.writeAndFlush(new Auth(token));
                        }
                    });
                } catch (java.util.concurrent.RejectedExecutionException ignored) {
                    // EventLoop shutdown: coordinator xử lý cleanup.
                }
            });
        });
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ServerFrame msg) {
        if (!current(ctx)) return;

        if (phase == Phase.AUTH && msg instanceof AuthOk) {
            phase = Phase.RESUME;
            ctx.writeAndFlush(new Resume(
                snapshot.resumeTicket(), snapshot.committedOffsets()));
            return;
        }
        if (msg instanceof AuthDenied) {
            phase = Phase.CLOSED;
            lifecycle.onCredentialRequired();
            ctx.close();
            return;
        }
        if (phase == Phase.RESUME && msg instanceof ResumeOk) {
            ResumeOk ok = (ResumeOk) msg;
            // Ticket được lưu qua cơ chế bảo vệ secret, tránh disk I/O
            // đồng bộ trên EventLoop và tránh ghi đè từ attempt cũ.
            lifecycle.onResumeTicket(generation, ok.newTicket());
            pendingTopics.clear();
            pendingTopics.addAll(snapshot.desiredTopics());
            phase = Phase.SUBSCRIBE;
            for (String topic : pendingTopics) {
                long cursor = snapshot.committedOffsets()
                    .getOrDefault(topic, -1L);
                ctx.writeAndFlush(new Subscribe(topic, cursor));
            }
            if (pendingTopics.isEmpty()) phase = Phase.WAIT_SYNC;
            return;
        }
        if (phase == Phase.RESUME && msg instanceof ResumeRejected) {
            phase = Phase.RESYNC_REQUIRED;
            lifecycle.onFullResyncRequired(generation);
            ctx.close();
            return;
        }
        if (phase == Phase.SUBSCRIBE && msg instanceof SubOk) {
            String topic = ((SubOk) msg).topic();
            if (!pendingTopics.remove(topic)) {
                lifecycle.onProtocolViolation("Unexpected SUB_OK");
                ctx.close();
                return;
            }
            if (pendingTopics.isEmpty()) phase = Phase.WAIT_SYNC;
            return;
        }
        if (phase == Phase.WAIT_SYNC && msg instanceof SyncDone) {
            // Production: kiểm tra watermark và checkpoint trước READY.
            phase = Phase.READY;
            lifecycle.onReady(generation, ctx.channel());
            return;
        }
        if (msg instanceof SubDenied) {
            lifecycle.onSubscriptionDenied(generation,
                ((SubDenied) msg).topic());
            ctx.close();
            return;
        }
        if (phase == Phase.READY && msg instanceof EventData) {
            // Offload xử lý chặn, commit trước khi gửi ACK.
            lifecycle.onEvent(generation, (EventData) msg);
            return;
        }
        lifecycle.onProtocolViolation("Unexpected frame in " + phase);
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        phase = Phase.CLOSED;
        lifecycle.onDisconnected(generation, ctx.channel());
        ctx.fireChannelInactive();
    }
}
~~~

Các **giả định** của khung code: server phát SyncDone chỉ sau các SUB_OK hợp lệ và sau khi hoàn tất catch-up theo watermark; SUBSCRIBE được định nghĩa idempotent; tất cả state của handler chỉ được đụng tới trên EventLoop; codec đã validate kích thước và cấu trúc frame. Nhánh ResumeRejected được giao cho coordinator để tạo snapshot mới và quyết định có retry hay không; nếu cứ tái kết nối với ticket cũ sẽ tạo vòng lặp vô hạn.

Trong production phải bổ sung timeout cho từng pha AUTH/RESUME/SUB, các listener xử lý write failure, kiểm tra watermark thực, xử lý các event replay đến trong giai đoạn RESTORING, giám sát task/credential future khi shutdown và chính sách cho subscription tùy chọn. Nếu nhận data trước SyncDone, handler cần cơ chế buffer có giới hạn hoặc phát vào bộ xử lý catch-up chứ không coi đó là frame lỗi đơn thuần. Không để bất kỳ thao tác blocking nào chạy trên EventLoop, đặc biệt Future.get(), join(), JDBC đồng bộ hay Thread.sleep().

### 7.1. Tại sao phải kiểm tra generation?

Mỗi kết nối mới được cấp **generation** tăng đơn điệu: 7, 8, 9... Khi generation 8 đã trở thành current owner, một callback AUTH, timeout, token refresh hay kết quả worker của generation 7 không được:

- Đánh dấu READY cho phiên 8;
- Ghi đè resume ticket/cursor mới bằng dữ liệu cũ;
- Đăng ký lại topic hoặc gửi ACK trên Channel hiện hành;
- Đóng Channel 8 vì lỗi ở Channel 7.

Handler trên kiểm tra lifecycle.isCurrent(generation, channel) trước khi chấp nhận callback. Với server nhiều Channel trên nhiều EventLoop, generation/owner phải được kiểm soát bằng **CAS hoặc cơ chế fencing trong session store**, không dựa vào một biến mutable thiếu đồng bộ.

### 7.2. Đảm bảo callback và TLS đúng ranh giới

Không gửi credential ngay khi channelActive() nếu TLS handshake chưa hoàn tất. Đặt SslHandler đúng vị trí trong pipeline, bật xác minh trust/hostname và dùng handshakeFuture() trước khi bắt đầu AUTH. EventLoop xử lý trạng thái Channel; token provider có thể chạy trên executor riêng rồi schedule kết quả về eventLoop.execute(...). Sau mỗi ranh giới async kiểm tra Channel còn active và generation còn current.

writeAndFlush() trả về ChannelFuture, thể hiện quá trình write, không phải ACK nghiệp vụ. Nên có listener theo dõi write failure và deadline chờ AUTH_OK, RESUME_OK, SUB_OK. Khi server từ chối credential, coordinator phải phân biệt với disconnect mạng để không thử lại mãi cùng credential.

## 8. Server phải kiểm chứng lại danh tính, phiên và từng subscription

Quy trình server sau TLS handshake:

1. **AUTH:** xác minh token, tenant, expiry, revocation và auth policy; nếu cần gọi database/HTTP blocking, chuyển sang executor có hàng đợi và giới hạn thay vì chặn EventLoop.
2. **Bind identity:** lưu đối tượng principal đã xác thực vào trạng thái gắn với Channel mới (ví dụ Channel AttributeKey). Không tin trực tiếp userId/tenantId do client tự khai.
3. **RESUME:** kiểm tra ticket còn hạn, chưa revoke, ràng buộc đúng principal/tenant/client/protocol, đúng generation/owner. Có chính sách xoay ticket sau thành công.
4. **Fencing:** atomically chọn chủ phiên hiện hành. Yêu cầu hoặc callback từ owner cũ không còn hiệu lực, kể cả lệnh vẫn chạy trong worker.
5. **SUBSCRIBE:** xác minh quyền đối với **từng topic** theo quyền hiện hành. Idempotency hoặc replace tránh nhân bản subscription nếu ACK bị mất.
6. **Replay/Full Sync:** phát dữ liệu từ cursor đã kiểm tra; nếu cursor nằm ngoài replay retention, trả trạng thái gap/resync rõ ràng.
7. **SYNC_COMPLETE:** phát sau khi server đã đảm bảo giao thức về watermark, không chỉ sau khi enqueue dữ liệu ra outbound buffer.

Resume ticket hợp lệ **không có nghĩa** subscription cũ vẫn được cấp phép. Quyền có thể bị thu hồi trong thời gian mất kết nối. Những topic đã mất quyền phải trả SUB_DENIED hoặc xuất hiện trong danh sách partial restore có thể hiểu được; không dùng dữ liệu phân quyền cũ để phát stream nhạy cảm.

Một lỗi race điển hình: callback xác thực cũ hoàn tất sau khi client ngắt và mở Channel mới. Có thể giữ tham chiếu cụ thể đến Channel và epoch tại lúc submit:

~~~java
Channel target = ctx.channel();
long attemptedEpoch = sessionEpoch;
authVerifier.verifyAsync(token).whenComplete((identity, error) -> {
    try {
        target.eventLoop().execute(() -> {
            if (!target.isActive()) return;
            if (!sessionStore.isCurrent(attemptedEpoch, target)) return;
            if (error != null) {
                rejectAuthentication(ctx);
            } else {
                bindVerifiedIdentity(ctx, identity);
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException ignored) {
        // Shutdown: cleanup theo lifecycle server.
    }
});
~~~

Các tên method trong ví dụ đại diện cho thành phần ứng dụng; sessionStore phải đảm bảo đồng bộ khi xác định owner trên nhiều EventLoop và nhiều node. Một Channel cũ đã bị đóng không chứng minh mọi tác vụ async của nó đã kết thúc.

## 9. Replay, snapshot và bảo đảm không mất sự kiện

| Cơ chế | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| **Replay từ offset** | Broker lưu lịch sử theo topic/partition | Cần kiểm tra retention, gap, duplicate, checkpoint |
| **Snapshot + event stream** | Cần trạng thái mới nhất và tiếp tục nhận thay đổi | Phải có watermark nhất quán giữa snapshot và luồng |
| **Full refresh** | Chỉ quan tâm trạng thái hiện tại, không cần mỗi event trung gian | Không phù hợp nếu mọi event đều tạo side effect nghiệp vụ |

Khi snapshot kết hợp stream, server cần mốc **W** liên kết nhất quán với snapshot:

1. Tạo/tải snapshot thể hiện trạng thái đến W.
2. Client áp dụng snapshot và ghi checkpoint W theo quy trình phù hợp.
3. Đăng ký stream từ **sau W** hoặc buffer event trong thời gian snapshot đang tải.
4. Bỏ event đã bao gồm trong snapshot, áp dụng event sau W đúng thứ tự.
5. Chỉ báo synced khi bắt kịp watermark đã công bố.

Nếu snapshot database không có mối liên hệ nhất quán với event store, có thể tồn tại **khoảng hở giữa snapshot và subscription**. Cần primitive snapshot/cursor đáng tin hoặc quy trình đối soát/full sync; không thể chỉ dùng một thời điểm đồng hồ để đoán offset.

Ngay cả khi Netty giữ thứ tự callback trên một Channel, tác vụ gửi sang thread pool vẫn có thể hoàn thành lệch thứ tự. Commit offset 103 trước 102 không cho phép ACK tới 103 nếu server coi ACK là mốc liên tục. Giữ bộ quản lý committed gap theo topic, cập nhật checkpoint sau transaction và replay eventId một cách idempotent.

## 10. Backoff, backpressure và quá tải khi nhiều client cùng phục hồi

Khi server restart hoặc mạng khu vực gặp sự cố, hàng chục nghìn client reconnect cùng lúc có thể tạo **reconnect storm**: auth service, session store và broker bị đánh cùng một thời điểm.

Một chính sách thông dụng:

~~~text
baseDelay = 500 ms
capDelay  = 30 s
maxDelay(attempt) = min(capDelay, baseDelay * 2^attempt)
retryDelay = random(0, maxDelay(attempt))  // full jitter
~~~

Đây là công thức minh họa; code thật cần chặn overflow ở phép nhân. Dùng EventLoopGroup scheduler đang hoạt động để lên lịch retry, không Thread.sleep() trên EventLoop. Mỗi logical client chỉ có **một retry timer và một connection attempt active**, kèm generation để bỏ timer cũ. Khi logout/stop thì hủy timer và không tiếp tục thử lại. Có thể reset bộ đếm backoff sau khi ở READY ổn định một khoảng đủ dài.

Phục hồi còn gây tải lên tầng ứng dụng:

- Giới hạn số AUTH/RESUME/SUB đang chờ, đặt timeout từng bước và deadline tổng.
- Không xếp hàng replay vô hạn; giới hạn số event chưa ACK và tổng byte đang chờ ghi.
- Theo dõi Channel.isWritable() và watermark của outbound buffer; tạm giảm tốc độ replay nếu client nhận chậm.
- Cần cơ chế chống flood subscribe và rate limit theo principal/IP/tenant phù hợp.
- Nếu không còn replay history, trả mã gap/resync thay vì lặng lẽ bắt đầu phát từ “now”.
- Không cho policy CallerRunsPolicy đẩy tác vụ blocking từ executor đầy trở về EventLoop.

Chỉ số quan trọng: thời gian từ disconnect đến READY, AUTH/RESUME success rate, số full resync, số subscription bị từ chối, replay lag, số gap và duplicate, số retry đang chờ, lượng backlog per topic, số lần channelInactive và độ trễ EventLoop. Đo “TCP connected” tách khỏi “business ready” để thấy đúng thời gian phục hồi.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| UI báo online nhưng không có dữ liệu | Chỉ dùng channelActive() làm READY | Đợi AUTH + SUB ACK + SYNC_COMPLETE |
| Reconnect vô hạn với cùng token sai | Không phân loại AUTH_DENIED | Refresh có kiểm soát hoặc yêu cầu đăng nhập |
| Mất event sau 20 giây rớt mạng | Subscribe từ offset hiện tại | Replay từ durable cursor hoặc full resync |
| Một EVENT gây side effect hai lần | ACK mất, server replay lại | Dedupe/idempotency bằng eventId |
| Phiên cũ ghi đè ticket của phiên mới | Callback trễ không kiểm generation | Fencing theo Channel + generation |
| Sau deploy auth service bị ngập | Tất cả client retry ngay | Exponential backoff + jitter + admission control |
| Người dùng bị thu hồi quyền vẫn nhận topic | Resume tin quyền cũ | Re-authorize trên mỗi SUBSCRIBE |
| READY dù vẫn còn event chưa commit | Chỉ tin frame SYNC_COMPLETE | Kiểm tra watermark và committed cursor |
| ByteBuf báo lỗi reference count | Tái dùng payload/decoder Channel cũ, thiếu retain/release | Chuyển DTO sở hữu riêng; tạo pipeline mới, quản lý refcount |
| ACK bỏ qua lỗ trong stream | Worker commit out of order | Checkpoint theo đoạn offset liên tục, từng partition |

## 12. Kiểm thử với EmbeddedChannel và tích hợp thực

**EmbeddedChannel** phù hợp để kiểm thử handler/state machine với fake codec, fake credential provider, event executor được điều khiển và fake session store. TLS/hostname verification và reconnect thật nên có thêm integration test dùng transport thật; EmbeddedChannel đơn thuần không thay thế toàn bộ các điều kiện socket/TLS.

Các ca kiểm thử cần có:

1. **Đúng trình tự:** chưa gửi AUTH trước TLS; chưa RESUME trước AUTH_OK; chưa SUBSCRIBE trước RESUME_OK; chưa READY trước khi đủ ACK và catch-up.
2. **Token hết hạn:** nhận AUTH_DENIED, không spam reconnect với token cũ, phát sự kiện cần reauth.
3. **Ticket hết hạn:** RESUME_REJECTED làm yêu cầu full sync; ticket cũ không tiếp tục sử dụng.
4. **Hai topic:** SUB_OK của topic thứ hai về muộn; chưa báo READY; SUB_DENIED không được coi là thành công.
5. **Event trùng:** commit offset 10 rồi nhận lại 10 và 11; offset 10 không tạo side effect lần nữa.
6. **Worker lệch thứ tự:** offset 21 commit trước 20; checkpoint không nhảy qua 20.
7. **Channel cũ về muộn:** callback generation 7 sau khi generation 8 đã active; không làm phiên mới READY hoặc đổi ticket mới.
8. **Disconnect khi replay:** giải phóng promise, timer, buffer, ByteBuf; reconnect theo đúng checkpoint.
9. **Thay đổi quyền:** topic trước hợp lệ nay bị SUB_DENIED; không phát tiếp dữ liệu nhạy cảm.
10. **Reconnect storm:** mô phỏng nhiều logical client và kiểm tra giới hạn attempt, jitter, queue cùng retry timer.

Tránh test chỉ dựa vào Thread.sleep(). Dùng fake clock, Promise/Future được điều khiển và kiểm tra outbound message/sự kiện trạng thái tại những mốc xác định. Với hệ thống thực, kết hợp load test để kiểm tra session store và broker dưới tải phục hồi đồng loạt.

### Bài tập tình huống

Xây Netty client nhận cập nhật từ hai topic **inventory/warehouse-A** và **inventory/warehouse-B**, mỗi topic có cursor độc lập. Client ghi database qua executor rồi mới ACK. Mạng đứt 15 giây trong khi token hết hạn và server chuyển sang node khác. Sau reconnect, client phải lấy token mới ngoài EventLoop, AUTH, RESUME, SUBSCRIBE, catch-up; nếu broker đã xóa history, tải snapshot nhất quán. Trong lúc đó một SUB_OK đến muộn, một event bị replay trùng và callback của Channel cũ hoàn tất.

**Tiêu chí đạt:** không báo READY trước khi cả hai topic đạt watermark; không ACK vượt dữ liệu đã commit; không lặp side effect; không để callback cũ ảnh hưởng Channel mới; không rò rỉ token, ByteBuf hay timer; có retry hữu hạn và chính sách shutdown rõ ràng.

## 13. Checklist triển khai

- Kết nối mới có pipeline/decoder mới và TLS hợp lệ trước khi gửi credential?
- Có tách CONNECTED, AUTHENTICATED, RESTORING, READY, DEGRADED và REAUTH_REQUIRED?
- Resume ticket có TTL, ràng buộc principal/tenant, generation và cơ chế thu hồi?
- Từng subscription được xác nhận bằng ACK, có idempotency và authorization mới?
- Cursor chỉ tiến sau khi commit bền vững, theo từng topic/partition?
- Có cách replay, phát hiện gap và full resync khi mất lịch sử?
- Tất cả callback/timer được fence theo Channel và generation?
- Có backoff + jitter, timeout từng pha, backpressure và giới hạn queue?
- Logging/tracing có correlation ID nhưng không để lộ credential?
- Đã thử mất mạng, auth lỗi, ticket hết hạn, quyền đổi, event trùng, out-of-order, reconnect storm và shutdown?

Một client/server Netty phục hồi đúng phải bảo đảm **kết nối mới đã có danh tính hợp lệ, những đăng ký cần thiết đã được xác nhận và dữ liệu đã bắt kịp mốc đồng bộ**. Giữ session nghiệp vụ tách khỏi Channel, quản lý checkpoint đáng tin và dùng generation để cô lập callback cũ là nền tảng để đáp ứng điều đó.
