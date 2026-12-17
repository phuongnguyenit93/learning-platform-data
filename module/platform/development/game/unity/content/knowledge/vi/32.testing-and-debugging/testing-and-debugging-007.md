# Sử dụng mock hoặc thành phần thay thế cho dịch vụ ngoài trong Unity

Một game Unity có bảng xếp hạng trực tuyến, cloud save, đăng nhập, phân tích sự kiện hoặc xác nhận giao dịch. Trong lúc phát triển, máy kiểm thử có thể mất mạng, API đối tác tạm ngừng hoạt động, tài khoản test bị khóa hoặc yêu cầu đến chậm. Nếu `MonoBehaviour` vừa điều khiển gameplay vừa gọi trực tiếp SDK bên ngoài, bạn sẽ khó kiểm tra những trường hợp này một cách ổn định.

Bài thuộc chương **Kiểm thử và gỡ lỗi** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, quản lý scene, GameObject, prefab, lập trình hành vi C#/MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta dùng **mock, stub, fake và các thành phần thay thế (test doubles)** để kiểm thử luật chơi và phản hồi UI mà không phải gọi mạng trong mọi bài test.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **ranh giới dịch vụ ngoài** và tách nó khỏi luật gameplay.
2. Phân biệt **stub, fake, mock, spy** và khi nào cần từng loại.
3. Thiết kế một interface `IScoreGateway` có request/response rõ ràng, không phụ thuộc UnityWebRequest.
4. Dùng **constructor injection** cho lớp C# thuần, và **composition root** cho MonoBehaviour.
5. Viết fake có thể trả **Accepted, Rejected, Unavailable**, ghi lại lời gọi và giữ phản hồi ở trạng thái chờ.
6. Viết EditMode tests với NUnit mà không chạm internet, không phụ thuộc thời gian thực.
7. Tổ chức PlayMode tests cho scene, HUD, lifecycle và cancellation.
8. Phân biệt unit tests với **contract/integration tests** để phát hiện sai khác giữa fake và API thật.
9. Giữ dữ liệu test, khóa API và chế độ giả lập khỏi sản phẩm phát hành.
10. Xử lý retry, timeout, idempotency, logging và trạng thái hiển thị khi dịch vụ ngoài gặp lỗi.

## 2. Dịch vụ ngoài là gì trong một game?

**Dịch vụ ngoài** là thành phần mà game không trực tiếp kiểm soát trạng thái, thời gian đáp ứng hoặc tính sẵn sàng. Ví dụ:

| Dịch vụ | Công việc game cần | Rủi ro khi kiểm thử trực tiếp |
| --- | --- | --- |
| **Leaderboard** | Gửi điểm và đọc bảng xếp hạng | Mạng chậm, dữ liệu test gây bẩn bảng thật |
| **Cloud save** | Đồng bộ tiến trình theo tài khoản | Conflict, API tạm dừng, dữ liệu ngoài ý muốn |
| **Identity/login** | Lấy danh tính hoặc token | Thiếu tài khoản, token hết hạn, UI phụ thuộc SDK |
| **Analytics** | Gửi sự kiện gameplay | Không thể khẳng định request đến server trong unit test |
| **In-app purchase** | Xử lý purchase result từ nền tảng | Ràng buộc sandbox, giao dịch không được tự giả lập thành hàng thật |
| **Remote config** | Đọc cờ tính năng, giá và thông số | Kết quả thay đổi theo thời điểm/nhóm người dùng |
| **Ads/notifications** | Yêu cầu hiển thị hoặc đăng ký | Bất định theo SDK, network và chính sách thiết bị |

Không phải mọi plugin là “dịch vụ ngoài” theo nghĩa mạng: SDK đăng nhập nền tảng có thể trả kết quả cục bộ nhưng vẫn có hành vi khó kiểm soát trong test. Điểm chung là **phụ thuộc không đáng tin cậy và khó tái lập**.

**Nguyên tắc:** gameplay nên xử lý **kết quả của một interface**, không phụ thuộc trực tiếp vào callback SDK hay mã trạng thái HTTP ở mọi GameObject.

## 3. Test double: stub, fake, mock và spy khác nhau thế nào?

Một **test double** là đối tượng thay thế một dependency trong test. Những thuật ngữ sau mô tả **vai trò** chứ không bắt buộc phải là class/framework riêng:

| Kiểu | Cách hoạt động | Tình huống |
| --- | --- | --- |
| **Stub** | Trả kết quả cố định đã cấu hình | Giả lập cloud trả `Unavailable` |
| **Fake** | Có logic/biểu diễn đơn giản nhưng chạy được | Bảng điểm in-memory, dịch vụ cấp item giả |
| **Mock** | Thiết lập kỳ vọng lời gọi/đối số, có thể do framework tạo | Khẳng định gửi đúng một request sau khi thắng |
| **Spy** | Ghi lại lời gọi để test tự kiểm tra | Đếm số lần Submit và lưu request cuối |
| **Dummy** | Được truyền vào cho đủ tham số nhưng không dùng | Dependency không tham gia ca kiểm thử |

Một class có thể đồng thời là **fake** và **spy**: vừa trả kết quả theo quy tắc, vừa ghi lại request nhận được. Trong nhiều dự án Unity, một fake C# nhỏ có thể dễ duy trì hơn việc thêm mocking framework chỉ để đếm một lời gọi.

### Không nhầm với các khái niệm khác

- **Offline mode** của sản phẩm không nhất thiết là “fake”: nó có thể là một chức năng thật, cần lưu dữ liệu và đồng bộ sau.
- **Sandbox/staging backend** vẫn là dịch vụ thật trong môi trường thử; latency và lỗi mạng vẫn tồn tại.
- **Record/replay** dùng phản hồi đã ghi lại để tái hiện tình huống, nhưng có rủi ro lệch schema khi API đổi.
- **Mock không bảo đảm hợp đồng server đúng**: unit test có thể xanh dù adapter thật gửi sai header hoặc server đã đổi JSON.

## 4. Kiến trúc: gameplay không biết đến HTTP hay SDK

Ta chọn tình huống **gửi điểm sau một lượt chơi**. Gameplay xác nhận điểm, use case kiểm tra điều kiện, gateway gửi request, presenter phản hồi cho người chơi.

~~~mermaid
flowchart TD
    A[Gameplay/GameFlow xác nhận kết thúc lượt] --> B[ScoreSubmitUseCase]
    B --> C[IScoreGateway]
    C --> D[FakeScoreGateway trong unit test]
    C --> E[UnityWebRequestScoreGateway trong bản chạy thật]
    B --> F[ScorePresenter: trạng thái UI]
    D --> G[Accepted/Rejected/Unavailable]
    E --> G
~~~

Ba lớp trách nhiệm:

1. **GameFlow/Score System:** xác định run đã kết thúc, điểm đã chốt và một `runId` ổn định.
2. **ScoreSubmitUseCase:** kiểm tra input, không cho hai lời gọi song song cho cùng luồng UI, gọi gateway và trả kết quả có kiểu.
3. **Gateway adapter:** dịch request theo SDK/HTTP, xử lý response/timeout/lỗi kết nối. Use case không biết endpoint, header, UnityWebRequest hay token.

**Không giao quyền quyết định chiến thắng cho server response** trong ví dụ này. Người chơi thắng vì gameplay đã xác nhận; bảng xếp hạng có thể cập nhật muộn hoặc tạm thất bại mà **không hủy kết quả trận đấu**.

## 5. Thiết kế hợp đồng cho dependency ngoài

Một interface tốt biểu diễn ý nghĩa nghiệp vụ thay vì chi tiết thư viện bên dưới.

### IScoreGateway.cs

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;

[Serializable]
public sealed class ScoreSubmission
{
    public string playerId;
    public int points;
    public string requestId;

    public ScoreSubmission(string player, int score, string id)
    {
        playerId = player;
        points = score;
        requestId = id;
    }
}

public enum ScoreSubmitStatus
{
    Accepted,
    Rejected,
    Unavailable,
    AlreadySending,
    Invalid
}

public sealed class ScoreSubmitResult
{
    public ScoreSubmitStatus Status { get; }
    public string Message { get; }

    public ScoreSubmitResult(
        ScoreSubmitStatus status, string message)
    {
        Status = status;
        Message = message;
    }
}

public interface IScoreGateway
{
    Task<ScoreSubmitResult> SubmitAsync(
        ScoreSubmission request,
        CancellationToken cancellationToken);
}
~~~

**Điểm cần quan sát:**

- `IScoreGateway` không có `MonoBehaviour`, `GameObject` hoặc `UnityWebRequest`.
- `ScoreSubmission` là dữ liệu đơn giản có thể serialize; `requestId` được tạo **một lần cho mỗi lượt đã hoàn thành**, không tạo lại mỗi lần retry.
- `ScoreSubmitStatus` phân biệt từ chối nghiệp vụ, không khả dụng và input không hợp lệ; không gộp mọi lỗi thành một `bool`.
- `CancellationToken` cho phép UI/scene owner hủy thao tác không còn cần thiết. Nó không đảm bảo server đã dừng xử lý một request đã gửi.
- Kết quả được hiển thị cho người chơi qua `Message`; không đưa token, nội dung cá nhân nhạy cảm hoặc stack trace của nhà cung cấp vào UI.

Với dự án lớn, có thể mở rộng các mã lỗi có kiểu như `Timeout`, `Unauthorized`, `RateLimited` hoặc `Conflict`. Ở bài này, nhóm lỗi vừa đủ để tập trung vào **điểm tiêm dependency và test cases**.

## 6. Use case C# thuần: điểm nào được gửi?

`ScoreSubmitUseCase` chỉ nhận interface qua constructor. Nó không gọi `FindObjectOfType`, không đọc scene hay truy cập Inspector để chọn provider.

### ScoreSubmitUseCase.cs

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;

public sealed class ScoreSubmitUseCase
{
    private readonly IScoreGateway gateway;
    private bool sending;

    public bool IsSending => sending;

    public ScoreSubmitUseCase(IScoreGateway gateway)
    {
        this.gateway = gateway ??
            throw new ArgumentNullException(nameof(gateway));
    }

    public async Task<ScoreSubmitResult> SubmitAsync(
        string playerId,
        int points,
        string requestId,
        CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(playerId) ||
            string.IsNullOrWhiteSpace(requestId) ||
            points < 0)
        {
            return new ScoreSubmitResult(
                ScoreSubmitStatus.Invalid,
                "Thông tin điểm không hợp lệ.");
        }

        if (sending)
        {
            return new ScoreSubmitResult(
                ScoreSubmitStatus.AlreadySending,
                "Yêu cầu trước vẫn đang xử lý.");
        }

        cancellationToken.ThrowIfCancellationRequested();
        sending = true;

        try
        {
            var request = new ScoreSubmission(
                playerId, points, requestId);

            return await gateway.SubmitAsync(
                request, cancellationToken);
        }
        finally
        {
            sending = false;
        }
    }
}
~~~

### Vì sao cần tách use case?

- Kiểm tra input không làm phát sinh network request.
- UI bấm nút hai lần khi request chưa xong không gửi song song.
- Test có thể truyền fake và kiểm tra **số lần gọi gateway**.
- Một gateway từ chối điểm không làm `ScoreSubmitUseCase` tự sửa HP, Coins hoặc điểm đã chốt.
- Dữ liệu `requestId` đi xuyên từ gameplay tới provider để hỗ trợ **idempotency** trên backend thật.

**Giới hạn:** cờ `sending` chỉ bảo vệ **một instance use case** được gọi tuần tự từ Unity main thread. Đây không phải synchronization primitive dùng chung nhiều thread, không ngăn hai client hoặc hai game sessions gửi cùng requestId, và cũng không tự retry network. Chỉ backend mới có thể xác nhận **yêu cầu đã được xử lý một lần** theo chính sách idempotency của nó.

### Xử lý lỗi bất ngờ

Use case để exception không dự kiến truyền lên caller, và dùng `finally` để mở khóa cờ. UI/adapter phải phân biệt `OperationCanceledException` với lỗi hệ thống; **không dùng `async void` ở lớp nghiệp vụ**. Lớp UI có thể dùng event handler kiểu `void` để gọi một phương thức `Task` chứa `try/catch` rõ ràng.

## 7. Fake gateway: kiểm tra mà không cần mạng

Fake sau trả một kết quả định trước, đếm số lần gọi và giữ lại request cuối. Ta có thể cấu hình nó như stub (trả cố định) và dùng như spy (ghi lời gọi).

### FakeScoreGateway.cs

~~~csharp
using System.Threading;
using System.Threading.Tasks;

public sealed class FakeScoreGateway : IScoreGateway
{
    public int SubmitCallCount { get; private set; }
    public ScoreSubmission LastRequest { get; private set; }

    public ScoreSubmitResult NextResult { get; set; } =
        new ScoreSubmitResult(
            ScoreSubmitStatus.Accepted,
            "Điểm đã được ghi nhận (giả lập).");

    public Task<ScoreSubmitResult> SubmitAsync(
        ScoreSubmission request,
        CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();

        SubmitCallCount++;
        LastRequest = request;

        return Task.FromResult(NextResult);
    }
}
~~~

### Những kịch bản giả lập

~~~csharp
// Thành công.
fake.NextResult = new ScoreSubmitResult(
    ScoreSubmitStatus.Accepted, "Đã gửi điểm.");

// Server từ chối theo luật.
fake.NextResult = new ScoreSubmitResult(
    ScoreSubmitStatus.Rejected, "Điểm không hợp lệ.");

// Mất mạng, timeout hoặc nhà cung cấp không phản hồi.
fake.NextResult = new ScoreSubmitResult(
    ScoreSubmitStatus.Unavailable, "Chưa thể kết nối.");
~~~

**Điểm mạnh:** cùng một test luôn nhận kết quả giống nhau, không cần tài khoản, không làm bẩn leaderboard staging, không mất thời gian chờ API. **Điểm yếu:** fake không kiểm tra URL, HTTP method, xác thực hoặc JSON contract thật.

### Không dùng fake tự động trả Accepted cho mọi request sản phẩm

Nếu bản build chính thức có thể bị đổi provider sang `FakeScoreGateway`, người chơi có thể thấy “gửi thành công” dù server chưa nhận gì. Cần ngăn chế độ giả lập rơi vào release và không dùng kết quả fake để cấp thưởng/đơn hàng có giá trị.

## 8. Fake điều khiển thời điểm trả lời để test bất đồng bộ

Fake ở mục trước trả lời **ngay lập tức**. Nó chưa kiểm tra trường hợp người chơi bấm Submit lần nữa trong khi request đầu tiên còn đang chờ.

### ControlledScoreGateway.cs

~~~csharp
using System.Threading;
using System.Threading.Tasks;

public sealed class ControlledScoreGateway : IScoreGateway
{
    private readonly TaskCompletionSource<ScoreSubmitResult> pending =
        new TaskCompletionSource<ScoreSubmitResult>(
            TaskCreationOptions.RunContinuationsAsynchronously);

    public int SubmitCallCount { get; private set; }

    public Task<ScoreSubmitResult> SubmitAsync(
        ScoreSubmission request,
        CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        SubmitCallCount++;
        return pending.Task;
    }

    public void Complete(ScoreSubmitResult result)
    {
        pending.TrySetResult(result);
    }
}
~~~

**Cách test:** gọi use case lần đầu nhưng chưa `await`; gateway trả một Task còn chờ. Gọi lần hai, use case trả `AlreadySending` ngay. Cho fake `Complete`, rồi kiểm tra lần đầu trả `Accepted` và `IsSending` về false.

Fake này **cố tình chưa tự hủy task khi CancellationToken bị cancel**, vì nó dùng để kiểm tra phản hồi chậm và chặn submit trùng. Khi test cancellation, hãy dùng một fake khác hỗ trợ hủy, hoặc mở rộng fake theo hợp đồng và dispose token registration có chủ sở hữu. Một fake không mô phỏng mọi hành vi của provider; **mỗi test double cần khai báo điều nó thực sự giả lập**.

## 9. EditMode tests với Unity Test Framework và NUnit

Trong Unity, mở **Window → General → Test Runner** (vị trí menu có thể khác theo phiên bản). Tạo **EditMode Test Assembly** có tham chiếu tới runtime assembly chứa interface/use case và test framework. Khi dùng `asmdef`, cấu hình assembly references và test assemblies đúng theo package Unity Test Framework đang cài.

### ScoreSubmitUseCaseTests.cs

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using NUnit.Framework;

public sealed class ScoreSubmitUseCaseTests
{
    [Test]
    public async Task ValidScore_CallsGatewayOnce()
    {
        var fake = new FakeScoreGateway();
        var subject = new ScoreSubmitUseCase(fake);

        ScoreSubmitResult result = await subject.SubmitAsync(
            "player-test", 1200, "run-001",
            CancellationToken.None);

        Assert.AreEqual(
            ScoreSubmitStatus.Accepted, result.Status);
        Assert.AreEqual(1, fake.SubmitCallCount);
        Assert.AreEqual("player-test",
            fake.LastRequest.playerId);
        Assert.AreEqual(1200, fake.LastRequest.points);
        Assert.AreEqual("run-001",
            fake.LastRequest.requestId);
    }

    [Test]
    public async Task InvalidScore_DoesNotContactGateway()
    {
        var fake = new FakeScoreGateway();
        var subject = new ScoreSubmitUseCase(fake);

        ScoreSubmitResult result = await subject.SubmitAsync(
            "player-test", -2, "run-002",
            CancellationToken.None);

        Assert.AreEqual(
            ScoreSubmitStatus.Invalid, result.Status);
        Assert.AreEqual(0, fake.SubmitCallCount);
    }

    [Test]
    public async Task Unavailable_IsNotReportedAsAccepted()
    {
        var fake = new FakeScoreGateway
        {
            NextResult = new ScoreSubmitResult(
                ScoreSubmitStatus.Unavailable,
                "Mạng không khả dụng.")
        };
        var subject = new ScoreSubmitUseCase(fake);

        ScoreSubmitResult result = await subject.SubmitAsync(
            "player-test", 900, "run-003",
            CancellationToken.None);

        Assert.AreEqual(
            ScoreSubmitStatus.Unavailable, result.Status);
        Assert.AreEqual(1, fake.SubmitCallCount);
    }

    [Test]
    public async Task WhileWaiting_SecondSubmitIsRejectedLocally()
    {
        var fake = new ControlledScoreGateway();
        var subject = new ScoreSubmitUseCase(fake);

        Task<ScoreSubmitResult> first = subject.SubmitAsync(
            "player-test", 1200, "run-004",
            CancellationToken.None);

        Assert.IsTrue(subject.IsSending);

        ScoreSubmitResult second = await subject.SubmitAsync(
            "player-test", 1200, "run-004",
            CancellationToken.None);

        Assert.AreEqual(
            ScoreSubmitStatus.AlreadySending,
            second.Status);
        Assert.AreEqual(1, fake.SubmitCallCount);

        fake.Complete(new ScoreSubmitResult(
            ScoreSubmitStatus.Accepted, "OK"));

        ScoreSubmitResult completed = await first;
        Assert.AreEqual(
            ScoreSubmitStatus.Accepted, completed.Status);
        Assert.IsFalse(subject.IsSending);
    }

    [Test]
    public void AlreadyCancelled_DoesNotCallGateway()
    {
        var fake = new FakeScoreGateway();
        var subject = new ScoreSubmitUseCase(fake);
        using (var cts = new CancellationTokenSource())
        {
            cts.Cancel();

            Assert.ThrowsAsync<OperationCanceledException>(
                async () => await subject.SubmitAsync(
                    "player-test", 100, "run-005",
                    cts.Token));
        }

        Assert.AreEqual(0, fake.SubmitCallCount);
    }
}
~~~

**Điểm cần kiểm tra khi cấu hình test assembly:**

- Runtime classes không phụ thuộc trực tiếp vào scene hoặc `GameObject`; EditMode tests chạy nhanh và có tính quyết định.
- Dùng `[Test]` và NUnit assertions; khả năng test trả `Task` hoặc async tests phụ thuộc Unity Test Framework/NUnit version, nên **chạy trên phiên bản dự án**, không chỉ copy mã.
- Test chỉ dùng `FakeScoreGateway`, `ControlledScoreGateway` và `CancellationTokenSource`; **không tạo request mạng**.
- `Assert.ThrowsAsync` áp dụng cho phương thức trả Task. Nếu Test Framework version không hỗ trợ cú pháp này, dùng mẫu kiểm tra exception/cancellation tương thích với framework hiện tại.
- Test không phụ thuộc `DateTime.UtcNow`, `Time.time`, ngẫu nhiên, mạng hay tài khoản thật.

**Không được khẳng định adapter HTTP đúng chỉ vì 5 test trên đều xanh.** Những bài này kiểm tra **luật dùng gateway**, không kiểm tra chính xác protocol với server.

## 10. Adapter thật: dùng UnityWebRequest sau interface

Adapter sản phẩm thực sự cần gọi SDK/HTTP. Sau đây là **mẫu ranh giới kỹ thuật**, giả định backend của riêng dự án có endpoint HTTPS cho request JSON `{playerId, points, requestId}` và response JSON `{schemaVersion:1, accepted:true/false, message}`.

**Không có endpoint thật đi kèm bài học.** Bạn phải triển khai và xác minh hợp đồng với backend thực tế; không tự gửi điểm đến một URL ví dụ.

### UnityWebRequestScoreGateway.cs

~~~csharp
using System;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Networking;

[Serializable]
public sealed class ScoreServerReply
{
    public int schemaVersion;
    public bool accepted;
    public string message;
}

public sealed class UnityWebRequestScoreGateway : IScoreGateway
{
    private readonly string endpoint;

    public UnityWebRequestScoreGateway(string endpoint)
    {
        this.endpoint = endpoint;
    }

    public async Task<ScoreSubmitResult> SubmitAsync(
        ScoreSubmission submission,
        CancellationToken cancellationToken)
    {
        if (!Uri.TryCreate(
                endpoint, UriKind.Absolute, out Uri uri) ||
            uri.Scheme != Uri.UriSchemeHttps)
        {
            return new ScoreSubmitResult(
                ScoreSubmitStatus.Unavailable,
                "Endpoint chưa hợp lệ.");
        }

        // Gọi từ Unity main thread; Task.Yield giữ
        // SynchronizationContext của Unity khi khả dụng.
        using (var request =
            new UnityWebRequest(endpoint, "POST"))
        {
            byte[] payload = Encoding.UTF8.GetBytes(
                JsonUtility.ToJson(submission));

            request.uploadHandler =
                new UploadHandlerRaw(payload);
            request.downloadHandler =
                new DownloadHandlerBuffer();

            request.SetRequestHeader(
                "Content-Type", "application/json");
            request.timeout = 10;

            UnityWebRequestAsyncOperation operation =
                request.SendWebRequest();

            while (!operation.isDone)
            {
                if (cancellationToken.IsCancellationRequested)
                {
                    // Chỉ gọi UnityWebRequest API từ main thread.
                    request.Abort();
                    cancellationToken.ThrowIfCancellationRequested();
                }

                await Task.Yield();
            }

            cancellationToken.ThrowIfCancellationRequested();

            if (request.result != UnityWebRequest.Result.Success)
            {
                // Cần phân loại 401/403, 409, 429, 5xx và
                // lỗi mạng theo hợp đồng backend thật.
                return new ScoreSubmitResult(
                    ScoreSubmitStatus.Unavailable,
                    "Chưa thể gửi điểm. Hãy thử lại.");
            }

            try
            {
                ScoreServerReply reply =
                    JsonUtility.FromJson<ScoreServerReply>(
                        request.downloadHandler.text);

                if (reply == null || reply.schemaVersion != 1)
                {
                    return new ScoreSubmitResult(
                        ScoreSubmitStatus.Unavailable,
                        "Phản hồi dịch vụ chưa tương thích.");
                }

                return reply.accepted
                    ? new ScoreSubmitResult(
                        ScoreSubmitStatus.Accepted,
                        "Điểm đã được server xác nhận.")
                    : new ScoreSubmitResult(
                        ScoreSubmitStatus.Rejected,
                        "Server không chấp nhận điểm.");
            }
            catch (Exception)
            {
                return new ScoreSubmitResult(
                    ScoreSubmitStatus.Unavailable,
                    "Phản hồi dịch vụ không hợp lệ.");
            }
        }
    }
}
~~~

### Giới hạn phải nói rõ

- Đây là **mẫu adapter HTTP minh họa**, không phải SDK leaderboard chính thức hay client hoàn chỉnh. API thực phải có xác thực, server-side validation, rate limiting, logging và contract riêng.
- `request.timeout = 10` là chính sách ví dụ; hành vi timeout/transport có thể khác theo platform. Đừng dựa vào một con số mà không test trên thiết bị và mạng thật.
- `Task.Yield` chỉ an toàn với Unity API nếu lời gọi bắt đầu trên main thread với synchronization context phù hợp. **Không gọi adapter này từ `Task.Run` hoặc dùng `ConfigureAwait(false)` rồi truy cập UnityWebRequest**.
- `UnityWebRequest.Result` và API networking có khác biệt giữa Unity versions; kiểm tra version và build target, nhất là WebGL/mobile.
- Một HTTP 2xx **không tự chứng minh** leaderboard chấp nhận điểm: adapter còn kiểm tra `schemaVersion` và `accepted`.
- Mẫu ánh xạ phần lớn lỗi HTTP sang `Unavailable` để đơn giản; sản phẩm cần phân loại **Unauthorized, RateLimited, Conflict, ValidationError, ServerError** theo hợp đồng thực.
- `requestId` giúp backend chống tạo giao dịch lặp **chỉ khi server thật triển khai idempotency**. Client không được tự tuyên bố “điểm đã lưu” nếu mất kết nối trước khi nhận xác nhận.

**Bảo mật:** không đặt API secret/token dài hạn trong serialized field, log hay source code của game client. Server phải xác minh danh tính, chống sửa điểm và kiểm tra request từ client. Mock trả Accepted không được dùng để xác nhận purchase, cloud currency hay thành tích có giá trị ngoài test.

## 11. Composition root: chọn fake hay HTTP ở một nơi

`MonoBehaviour` không phù hợp cho constructor injection theo cách tạo object thông thường của Unity. Giải pháp đơn giản là một **composition root** trong Bootstrap/GameServices scene tạo gateway và use case rồi đưa chúng cho presenter.

~~~mermaid
flowchart LR
    R[ScoreFeatureRoot: Awake] --> F{UNITY_EDITOR và fake được bật?}
    F -- Có --> G[FakeScoreGateway]
    F -- Không --> H[UnityWebRequestScoreGateway]
    G --> U[ScoreSubmitUseCase]
    H --> U
    U --> P[Score UI / End-of-run presenter]
~~~

### ScoreFeatureRoot.cs

~~~csharp
using UnityEngine;

public sealed class ScoreFeatureRoot : MonoBehaviour
{
    [SerializeField] private string endpointUrl;
#if UNITY_EDITOR
    [SerializeField] private bool useFakeInEditor;
#endif

    private ScoreSubmitUseCase useCase;

    public ScoreSubmitUseCase UseCase => useCase;

    private void Awake()
    {
        IScoreGateway gateway =
            new UnityWebRequestScoreGateway(endpointUrl);

#if UNITY_EDITOR
        if (useFakeInEditor)
            gateway = new FakeScoreGateway();
#endif

        useCase = new ScoreSubmitUseCase(gateway);
    }
}
~~~

**Cách phối hợp:** scene controller/presenter lấy `UseCase` từ một reference tới `ScoreFeatureRoot` được gán trong Inspector hoặc được composition root cung cấp lúc khởi tạo. Không gọi `FindObjectOfType<ScoreFeatureRoot>()` mỗi frame; tránh tạo thêm root khi load lại scene.

### Vì sao giới hạn fake ở Editor?

Trong ví dụ trên, `useFakeInEditor` được biên dịch **chỉ ở Unity Editor**. Bản Player không chọn fake qua toggle này. Tuy nhiên, điều đó không tự ngăn mọi test double khác được ship: dự án cần **build validation, code review và kiểm tra cấu hình development/release**.

Nếu QA cần test mất mạng trong bản build, có thể cung cấp **development-only injection** hoặc test backend chuyên dụng, có xác thực và gate rõ. Không biến tùy chọn “fake accepted” thành một đường tắt người dùng production có thể bật.

## 12. Presenter: cancellation khi đóng màn hình

Khi UI Result Screen bị ẩn hoặc game chuyển scene, thao tác gửi điểm có thể vẫn đang chờ. Presenter cần hủy việc **sử dụng kết quả cho UI cũ** và không giữ reference tới GameObject đã bị Destroy.

Mẫu này là adapter UI tối giản: Button `OnClick` trong Inspector gọi `SubmitFromButton`; `runId` được tạo một lần bởi GameFlow lúc kết thúc lượt và gán vào presenter trước khi người chơi bấm.

~~~csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;

public sealed class ScoreSubmitPresenter : MonoBehaviour
{
    [SerializeField] private ScoreFeatureRoot root;

    private CancellationTokenSource lifetime;
    private string playerId;
    private string runId;
    private int finalScore;

    private void OnEnable()
    {
        lifetime = new CancellationTokenSource();
    }

    public void SetRunResult(
        string stablePlayerId, string stableRunId, int score)
    {
        playerId = stablePlayerId;
        runId = stableRunId;
        finalScore = score;
    }

    public void SubmitFromButton()
    {
        if (root == null || root.UseCase == null ||
            lifetime == null)
            return;

        // Unity Button event là void. Task xử lý lỗi ở bên trong.
        _ = SubmitAndPresentAsync(lifetime.Token);
    }

    private async Task SubmitAndPresentAsync(
        CancellationToken token)
    {
        try
        {
            ScoreSubmitResult result =
                await root.UseCase.SubmitAsync(
                    playerId, finalScore, runId, token);

            if (!isActiveAndEnabled || token.IsCancellationRequested)
                return;

            // Demo: log status. Trong game thật, cập nhật HUD.
            Debug.Log($"Submit: {result.Status} — {result.Message}");
        }
        catch (OperationCanceledException)
        {
            // Màn hình đóng hoặc người chơi hủy.
        }
        catch (Exception ex)
        {
            // Không hiển thị exception raw/token cho người chơi.
            Debug.LogWarning(
                "Submit thất bại ngoài dự kiến: " +
                ex.GetType().Name);
        }
    }

    private void OnDisable()
    {
        if (lifetime == null)
            return;

        lifetime.Cancel();
        lifetime.Dispose();
        lifetime = null;
    }
}
~~~

### Điều cần lưu ý

- `SubmitFromButton` là event entry point `void`, nhưng phần async có `try/catch`; không dùng `async void` trôi nổi trong use case.
- `OnDisable` hủy token khi panel đóng. Khi request đã gửi, **hủy phía client không chắc hủy thao tác ở server**; nếu retry, giữ nguyên `runId`.
- Trong sản phẩm có thể gửi điểm dù Result UI đã đóng. Khi đó nên sở hữu task tại **Session/Leaderboard service sống xuyên scene**, còn UI chỉ subscribe/unsubscribe để hiển thị trạng thái.
- Ví dụ `ScoreSubmitUseCase` chỉ có một cờ `sending` dùng cho một luồng gửi. Nếu nhiều runs/players đồng thời, cần quản lý trạng thái theo `requestId`, không dùng chung một boolean toàn cục.
- Trong scene có thể có nút Submit được click khi `SetRunResult` chưa chạy. Use case trả `Invalid`, không gửi request rỗng. Cần disable nút cho đến khi có kết quả gameplay hợp lệ.

## 13. Những test nào nên dùng mock, những test nào dùng server thật?

| Loại test | Mục đích | Dependency nên dùng |
| --- | --- | --- |
| **EditMode unit** | Kiểm tra validation, số lần gọi, trạng thái use case | Fake/stub/spy, không mạng |
| **PlayMode** | Kiểm tra UI Button, scene lifecycle, callback, cancel | Fake được inject vào scene test |
| **Integration/contract** | Kiểm tra HTTP method, JSON, auth, status mapping | Test server/staging hoặc transport test harness |
| **End-to-end** | Gửi một điểm thực vào môi trường QA, xem trên leaderboard | Backend sandbox có dữ liệu test cách ly |
| **Platform test** | TLS, network timeout, suspend/resume, SDK platform | Player build trên thiết bị đích |
| **Failure-injection** | Mất mạng, 429, 5xx, slow response, request đến trễ | Controlled fake/transport proxy trong QA |

**Unit tests không nên phụ thuộc staging backend luôn hoạt động.** Nếu một test đang đỏ do server staging bảo trì, đó không nhất thiết là lỗi gameplay. Tách bộ test thành các tầng để biết lỗi nằm ở contract, transport hay ứng dụng.

### Contract tests nhằm phát hiện “fake nói dối”

Fake có thể trả Accepted với `requestId = ""` hoặc với điểm âm nếu use case không validate. Backend thật có thể trả HTTP 400 và field `errorCode` khác giả định. Một contract test nên xác nhận:

- HTTP method/endpoint và header/content type đúng.
- Request JSON có đúng tên field và kiểu dữ liệu; giới hạn điểm/ID và auth hợp lệ.
- Response 2xx chỉ được coi Accepted khi **server xác nhận**.
- 400/401/403/409/429/5xx được phân loại theo đặc tả, không phải mọi thứ thành “đã gửi”.
- Timeout/network error không tự sinh điểm thành công.
- Retry cùng `requestId` không cộng điểm hai lần nếu backend hứa hỗ trợ idempotency.
- Thay đổi phiên bản SDK/schema có test để cập nhật cả fake và adapter.

Không dựa vào `JsonUtility.FromJson` thành công để chứng minh server contract đúng nếu JSON thiếu field bắt buộc; cần schema version và validation ứng dụng.

## 14. Thiết kế failure scenarios có thể lặp lại

Một fake tốt cho phép tái hiện **đúng lỗi muốn kiểm tra**, thay vì tạo ngẫu nhiên một xác suất lỗi khiến CI thỉnh thoảng đỏ.

| Tình huống | Cách giả lập | Kỳ vọng của game |
| --- | --- | --- |
| Accepted | Fake trả Accepted | Hiển thị “đã gửi”; không submit lại vô cớ |
| Rejected | Fake trả Rejected | Thông báo từ chối, không coi là thành công |
| Offline | Fake trả Unavailable | Gameplay vẫn hoàn tất; UI gợi ý thử lại |
| Chờ lâu | Controlled fake chưa Complete | Spinner/disabled button, không gửi trùng |
| Hủy khi đổi scene | CancellationTokenSource.Cancel | Không sửa UI của scene đã đóng |
| Timeout | Fake/adapter trả Unavailable hoặc hủy theo policy | Không treo UI vĩnh viễn |
| Retry sau mất mạng | Gửi lại **cùng requestId** | Server xử lý idempotency đúng hợp đồng |
| Response đến muộn | Complete sau khi UI đã đóng | Không overwrite trạng thái của lượt mới |
| Hai client song song | Integration test trên backend sandbox | Không cấp thưởng/trùng bản ghi sai |
| Schema thay đổi | Fixture response thiếu/đổi field | Adapter báo lỗi tương thích, không tự Accepted |

### Đừng dùng `Thread.Sleep` để mô phỏng mạng

`Thread.Sleep` trong EditMode/PlayMode có thể chặn main thread và làm test chậm hoặc treo. Thay bằng `TaskCompletionSource` (như ControlledScoreGateway) hoặc đồng hồ ảo `IClock`/scheduler khi cần thử backoff. Điều kiện trong test nên là **“khi tôi cho fake hoàn tất”**, không phải “sau 5 giây máy chạy CI”.

### Retry không được vô hạn

Khi gateway trả Unavailable, một chính sách sản phẩm có thể dùng số lần retry tối đa, backoff, jitter và hủy khi session kết thúc. Đừng retry ngay vô hạn trong `Update`. Với kết quả `Rejected` do lỗi nghiệp vụ, retry cùng dữ liệu thường không có ích.

**Idempotency không thay xác thực:** cùng một requestId chỉ giúp chống xử lý lặp khi backend triển khai; server phải xác minh player identity và điểm theo luật trò chơi hoặc bằng cơ chế phù hợp.

## 15. Mock các dependency khác mà không làm bẩn gameplay

Cùng mẫu interface/adapter áp dụng cho nhiều dịch vụ:

### Cloud save

~~~csharp
public interface ICloudSaveGateway
{
    Task<CloudSaveResult> UploadAsync(
        string slotId, byte[] payload,
        CancellationToken token);
}
~~~

Fake có thể lưu byte[] vào dictionary in-memory và mô phỏng conflict revision. Nhưng phải giữ những giới hạn đúng hợp đồng: kích thước, version, conflict policy. Khi test cloud, **không biến cache fake thành dữ liệu authoritative ngoài đời**.

### Analytics

~~~csharp
public interface IGameTelemetry
{
    void Track(string eventName, string payload);
}
~~~

Spy lưu `eventName` và payload để xác nhận “đã bấm Start” chỉ được gửi một lần. Test không cần chờ mạng. Tránh gửi dữ liệu cá nhân nhạy cảm trong event payload khi không có cơ sở và chính sách bảo vệ dữ liệu.

### Authentication

~~~csharp
public interface IPlayerIdentity
{
    Task<string> GetPlayerIdAsync(
        CancellationToken token);
}
~~~

Fake trả `test-player` giúp test UI. **Không dùng ID từ fake để xác minh giao dịch hoặc thành tích có giá trị**; production cần xác thực bằng token/session provider thật theo backend.

### Purchasing

Ở hệ mua hàng, fake có thể kiểm tra **UI flow** và logic “chờ xác minh” nhưng **không được tự cấp vật phẩm trả tiền dựa trên một chuỗi Accepted từ client giả**. Giao dịch có giá trị cần **xác minh receipt/transaction phía server hoặc nền tảng** theo API chính thức. Một mock test được phép mô phỏng kết quả xác minh đã hoàn tất nhưng không phải minh chứng production an toàn.

## 16. Kiểm thử trong Unity Editor, CI và Player build

### EditMode

- Đặt lớp domain/use case/fakes trong assembly C# thuần hoặc runtime asmdef.
- Đặt NUnit tests trong **EditMode test asmdef** có references cần thiết.
- Dùng fake/spy thay external gateway; test nhanh, không load scene hay bật internet.
- Tách test dữ liệu/validation khỏi Unity runtime API khi có thể.

### PlayMode

- Tạo một scene test có GameFlow, ScorePresenter, prefab UI và composition root **inject fake**.
- Kích hoạt hoàn tất run, kiểm tra Button Submit gửi một lần.
- Gọi disable/destroy UI trong khi Controlled fake còn pending, sau đó Complete; không được có MissingReferenceException hoặc UI của scene cũ bị sửa.
- Kiểm tra task được hủy/cleanup, event subscription được gỡ và scene reload không thêm một presenter mới nghe trùng.

### CI

- Chạy EditMode suite ở mỗi commit/PR.
- Chạy PlayMode integration tests cho các luồng cần Unity lifecycle.
- Tách bộ test gọi staging backend thành **job riêng**, có secrets injection, sandbox data và cleanup.
- Lưu artifact kết quả NUnit/test report/log; tránh chứa access tokens hoặc dữ liệu cá nhân.
- Khi test flaky, kiểm tra **time, thread, shared state, live service dependence** trước khi tăng timeout.

### Player build

Một test xanh ở Editor chưa chứng minh kết nối thật trên Android/iOS/WebGL/console:

- TLS/certificate, DNS, proxy và network permission.
- App suspend/resume, hủy request khi đổi scene.
- Sự khác nhau giữa Mono/IL2CPP, stripping, SDK native, async behavior.
- Offline mode, captive portal, mất mạng giữa chừng.
- CPU/GC allocations, số request/giây, kích thước payload, frame spikes khi parse JSON.

**Giới hạn thực hành:** STEP 4 tạo bài học và mã mẫu, **không chạy build/test trong dự án người dùng**. Người học phải cấu hình Unity Test Framework, backend sandbox và thiết bị đích để xác minh thực tế.

## 17. Debug khi fake chạy nhưng bản thật thất bại

| Triệu chứng | Nguyên nhân cần xem | Hướng xử lý |
| --- | --- | --- |
| Unit test xanh, production HTTP 400 | Sai schema, thiếu field/headers | Contract test và log mã lỗi đã lọc |
| Fake Accepted nhưng không có điểm trên bảng | Build dùng fake hoặc không chờ xác nhận backend | Kiểm tra composition root và môi trường |
| Gửi 2 lần khi nhấn nút | Có hai use case/Presenter hoặc guard sai lifetime | Kiểm tra số instance, requestId và click events |
| UI đứng chờ mãi | Gateway không hoàn tất, không có timeout/cancel | Deadline, status state, log có request ID |
| Đóng scene gây MissingReference | Async completion sửa UI đã Destroy | Lifetime token, check isActiveAndEnabled |
| Retry làm điểm tăng hai lần | Server chưa có idempotency | Cùng request ID + server-side enforcement |
| Lỗi chỉ trên IL2CPP/mobile | SDK/linker/async/transport khác Editor | Build debug thiết bị, version check |
| Provider lỗi nhưng game coi Accepted | Adapter chỉ kiểm tra HTTP 2xx | Validate response schema/accepted field |
| Staging test lúc được lúc không | Live service/rate limiting/shared data | Fake cho unit; sandbox isolated cho integration |
| Lỗi 401 sau một lúc chơi | Token hết hạn hoặc clock/session issue | Auth service và refresh policy đúng |
| Lỗi 429 khi nhiều request | Thiếu throttle/rate-limit handling | Backoff và đo request count |
| Nhiều log chứa token | Logging nguyên HTTP headers/body | Redact secrets, dùng request correlation ID |

### Quy trình debug theo từng lớp

1. **Gameplay:** run đã kết thúc và điểm có được chốt một lần không?
2. **Use case:** input hợp lệ, `IsSending`, requestId và số lần gateway được gọi đúng không?
3. **Composition root:** đang chọn fake, sandbox hay provider thật? Editor toggle có bị ship không?
4. **Adapter:** HTTP method, path, JSON, content-type, auth/timeout/cancel thế nào?
5. **Server:** requestId có trong log? Response/rejection có đúng hợp đồng?
6. **Presentation:** callback còn sống, UI có cập nhật sau await không?
7. **Platform:** network/SDK/stripping/build target có tạo khác biệt không?

Đừng sửa luật gameplay vì một lỗi TLS. Ngược lại, đừng sửa server khi fake test chứng minh use case đã gửi hai request do click event gắn trùng.

## 18. Bài thực hành: bảng xếp hạng vẫn test được khi offline

**Bối cảnh:** một game Unity có màn `Result`, mỗi lượt chơi sinh **runId ổn định**, điểm cuối có thể là 0–5000. Khi người chơi bấm “Gửi điểm”, game cố gửi đến backend. Khi offline, trận đấu vẫn hoàn thành và có thể hiện thông báo thử lại.

### Dữ kiện

| Hạng mục | Giá trị |
| --- | --- |
| Điểm hợp lệ | 0–5000 theo luật game |
| playerId giả lập | `player-test` |
| runId | `run-001` cho một lượt, giữ nguyên khi retry |
| Dịch vụ | `IScoreGateway` |
| Kết quả cần thử | Accepted, Rejected, Unavailable, pending |
| Nút Submit | Không tạo hai request đồng thời |
| UI bị đóng | Không cập nhật UI scene cũ |
| API thật | Endpoint/sandbox do người học chuẩn bị |
| Bộ test | EditMode NUnit + PlayMode UI test |
| Build | Desktop và một thiết bị mục tiêu nếu có |

**Lưu ý:** use case mẫu kiểm tra `points >= 0`. Nếu game đặt **giới hạn 5000**, hãy thêm validation của luật riêng và test `points > 5000`; đừng dựa vào fake/backend để tự suy ra giới hạn game.

### Phần A — Unit tests

1. Tạo `IScoreGateway`, `ScoreSubmitUseCase` và hai fake như mã mẫu.
2. Test điểm 1200, playerId/runId hợp lệ → fake nhận đúng request, một lần.
3. Test điểm âm hoặc ID rỗng → `Invalid`, fake không được gọi.
4. Fake trả `Unavailable` → UI/use case không chuyển thành Accepted.
5. Dùng Controlled fake giữ request pending, bấm Submit lần hai → `AlreadySending`, gateway chỉ nhận một lời gọi.
6. Complete request đầu tiên → trạng thái `IsSending` phải về false.
7. Test cancellation trước request → không có lời gọi gateway.
8. Thêm fake ném exception bất ngờ; chứng minh cờ `IsSending` được reset trong `finally`.
9. Nếu thêm retry, kiểm tra số lần tối đa và giữ **cùng requestId**.

### Phần B — PlayMode và vòng đời

10. Tạo `ScoreFeatureRoot`, `ScoreSubmitPresenter` và Button Submit trong scene kiểm thử; dùng fake ở Editor.
11. Thử Accepted/Rejected/Unavailable, kiểm tra trạng thái hiển thị cho người chơi.
12. Khi request còn pending, disable panel/đổi scene rồi Complete; không sửa UI đã hủy.
13. Thử mở menu hai lần, không tạo hai event listeners hoặc hai use cases ngoài ý muốn.
14. Tạo hai runs khác nhau, đảm bảo runId thay **khi có run mới**, không thay theo mỗi lần retry.

### Phần C — Contract và build

15. Dùng sandbox backend thực có quyền truy cập, xác nhận JSON, auth, mã response, timeout và idempotency.
16. Tắt mạng giữa lúc Submit; gameplay không bị khóa hay crash, UI có trạng thái phù hợp.
17. Đo request count, duration, main-thread CPU/GC và frame spike trong Player build.
18. Tắt các đường fake/debug không dành cho release, chạy lại bài test integration cuối cùng.

### Bảng tự đối chiếu

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Điểm 1200, ID hợp lệ | Accepted, đúng một request |
| Điểm -1 | Invalid, không gọi gateway |
| Fake trả Rejected | Không thông báo gửi thành công |
| Fake trả Unavailable | Game vẫn kết thúc, có trạng thái retry |
| Request pending | Nút/lệnh thứ hai không tạo submit mới |
| Fake Complete | Có kết quả, `IsSending` được dọn |
| Token đã cancel | Không gửi request |
| UI đóng giữa request | Không truy cập view cũ sau await |
| Retry cùng run | Giữ requestId |
| Scene reload | Không sinh gateway/handler trùng |
| Backend contract đổi | Integration test báo sai khác |
| Bản build release | Không tự chọn FakeScoreGateway |
| Mất internet | Gameplay đúng, không treo/crash |
| CPU/GC | Không có spike không chấp nhận ở đường Submit |

**Tiêu chí nghiệm thu:** thay gateway từ fake sang adapter thật **không sửa gameplay use case**. EditMode test chạy không cần mạng; PlayMode chứng minh đúng lifecycle Unity; contract test chứng minh adapter và backend thực cùng hiểu request/response; build phát hành không dùng fake như nguồn xác thực.

## 19. Câu hỏi ôn tập

1. Tại sao gọi trực tiếp SDK leaderboard trong `PlayerController.Update` khiến hệ khó kiểm thử?
2. Fake, stub, spy và mock khác nhau về mục tiêu gì?
3. Vì sao interface `IScoreGateway` không nên phụ thuộc `UnityWebRequest`?
4. Constructor injection giúp thử `ScoreSubmitUseCase` trong EditMode thế nào?
5. Tại sao fake chỉ trả `Task.FromResult` chưa thử được click trùng khi request đang chờ?
6. `TaskCompletionSource` cho phép điều khiển tình huống bất đồng bộ ra sao?
7. Vì sao cần giữ nguyên `requestId` khi retry?
8. HTTP 2xx có đủ để kết luận server đã chấp nhận điểm không?
9. Hủy `CancellationToken` ở client có bảo đảm server chưa xử lý request không?
10. Khi nào một gateway trả `Rejected`, khi nào trả `Unavailable`?
11. Tại sao không nên dựa vào staging backend cho mọi EditMode unit test?
12. Contract tests bảo vệ điều gì mà fake unit tests không bảo vệ được?
13. Một test dùng `Thread.Sleep` để giả lập mạng có nhược điểm gì?
14. Vì sao cấu hình `UNITY_EDITOR` chưa thay thế kiểm tra build release?
15. Khi UI bị đóng lúc request chưa xong, cần xử lý callback và reference như thế nào?
16. Vì sao mock Accepted tuyệt đối không phải bằng chứng thanh toán thật đã được xác nhận?
17. Những sai khác nào có thể chỉ xuất hiện trên mobile/IL2CPP/WebGL?
18. Cần những số liệu nào để biết submit gây lag, GC hoặc retry quá mức?

**Kết luận:** Mock và các thành phần thay thế giúp biến lỗi dịch vụ ngoài thành **tình huống kiểm thử có thể điều khiển**. Hãy định nghĩa hợp đồng, đưa gateway vào use case qua dependency injection, dùng fake/stub/spy cho EditMode và PlayMode, rồi dùng contract/integration tests trên backend sandbox để xác minh adapter thật. Một test xanh với fake chứng minh luật chơi đã xử lý **kết quả giả lập** đúng, không tự chứng minh dịch vụ production đúng hay an toàn. Kiểm tra thêm lifecycle, timeout, retry, auth và Player build trên thiết bị đích để hoàn thiện quy trình gỡ lỗi.

