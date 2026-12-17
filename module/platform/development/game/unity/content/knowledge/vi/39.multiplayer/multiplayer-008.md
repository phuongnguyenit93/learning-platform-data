# Đánh giá package mạng và khả năng tương thích nền tảng trong Unity

Một trò chơi Unity co-op cho bốn người chạy ổn khi thử Host và Client trên hai cửa sổ Editor. Nhưng bản WebGL không kết nối được vì transport đang dùng UDP, người chơi Android mất phiên khi ứng dụng vào nền, còn bản dedicated server không khởi tạo đúng dịch vụ xác thực. **Package mạng phù hợp không chỉ là package có nhiều tính năng**, mà là giải pháp hoạt động được với **kiến trúc gameplay, các nền tảng phát hành, topology, transport và chi phí vận hành** của trò chơi.

Bài thuộc chương **Trò chơi nhiều người** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, lập trình C#/MonoBehaviour, phối hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là xây một **quy trình lựa chọn có bằng chứng**, thử các ứng viên ở quy mô nhỏ rồi mới khóa công nghệ cho dự án.

> **Phạm vi:** Tên API, package version, giấy phép, hỗ trợ console/WebGL và giá dịch vụ có thể thay đổi. Các so sánh dưới đây là **định hướng kiểm tra**, không phải cam kết rằng mọi phiên bản đều hỗ trợ mọi target. Đối với từng dự án, phải đối chiếu tài liệu của đúng Unity Editor, package, transport, graphics/runtime backend và dịch vụ đang dùng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **netcode, transport, Relay, Lobby, Matchmaking, Authentication và hosting**.
2. Phân tích yêu cầu trước khi chọn **Netcode for GameObjects, Netcode for Entities, Mirror, FishNet hoặc Photon Fusion**.
3. So sánh **Host/Client, dedicated server và shared/distributed authority**.
4. Xác định yêu cầu WebGL, mobile, PC, console, cross-play và dedicated server.
5. Nhận diện hạn chế **UDP/TCP sockets, WebSocket bảo mật (WSS), browser lifecycle, NAT và firewall**.
6. Tạo ma trận **hard gates + bằng chứng + đánh giá định lượng**, không cho điểm dựa trên quảng cáo.
7. Xây **smoke test kết nối thực** chạy lại được với các package khác nhau.
8. Kiểm tra **sync scene, prefab, ownership, input, reconnect, serialization và authority**.
9. Ước lượng bandwidth, CPU, GC, chi phí vận hành và mức độ phụ thuộc nhà cung cấp.
10. Đưa ra quyết định có thể kiểm chứng, kèm **rủi ro, điều kiện loại và phương án fallback**.

## 2. Tách từng lớp của hệ multiplayer

Các thuật ngữ dễ bị gộp thành “networking package” nhưng nằm ở những lớp khác nhau.

~~~mermaid
flowchart TD
    A[GamePlay: di chuyển, combat, inventory] --> B[Netcode: spawn, state sync, RPC, prediction]
    B --> C[Transport: UDP, WebSockets, reliability/channels]
    C --> D[Relay hoặc kết nối trực tiếp]
    D --> E[Host / Dedicated Server / Cloud network]
    F[Auth/Identity] --> G[Session/Lobby/Matchmaking]
    G --> B
    H[Hosting/Scaling/Monitoring] --> E
~~~

| Lớp | Làm gì? | Không tự làm gì? |
| --- | --- | --- |
| **Netcode** | Đồng bộ objects/state, RPC, authority, prediction theo framework | Không tự cấp server hosting, auth, matchmaking ở mọi package |
| **Transport** | Đưa byte/packet giữa endpoints; reliability, ordering, protocol | Không hiểu enemy HP hay quy tắc bắn |
| **Relay** | Chuyển tiếp lưu lượng, hỗ trợ vượt một số rào cản kết nối/NAT | Không mặc nhiên là server kiểm soát gameplay |
| **Lobby/Session** | Tạo/phát hiện/tham gia phiên chơi, thông tin người chơi | Không thay thế replication combat |
| **Matchmaking** | Chọn bạn chơi theo tiêu chí | Không đảm bảo độ trễ nếu vùng/transport không phù hợp |
| **Authentication** | Xác nhận danh tính/tài khoản/phiên | Không bảo đảm client gửi gameplay state đáng tin |
| **Dedicated server hosting** | Chạy process authoritative, quản lý tài nguyên/scale | Không tự triển khai logic anti-cheat hay netcode |
| **Monitoring/operations** | RTT, loss, disconnect, server health, chi phí | Không sửa lỗi authority hoặc net serialization |

**Ví dụ:** dùng Unity Relay với một Host trên máy người chơi vẫn có thể là **host-authoritative**. Relay chỉ giúp chuyển gói tin; nó không biến host thành máy chủ chuyên dụng đáng tin cậy.

## 3. Bắt đầu bằng bảng yêu cầu của trò chơi

Trước khi cài package nào, nhóm phát triển điền **Game Networking Requirements**:

| Câu hỏi | Ví dụ co-op | Ví dụ hành động cạnh tranh |
| --- | --- | --- |
| Quy mô phiên | 2–4 người | 8–32 người |
| Nhịp gameplay | Theo lượt hoặc real-time nhẹ | Bắn súng, hit validation nhạy độ trễ |
| Cần server-authoritative? | Có thể tùy mức chống gian lận | Thường rất quan trọng |
| Host người chơi được không? | Có thể chấp nhận | Dễ tạo ưu thế và gian lận cho host |
| Prediction/rollback | Có thể không cần cho prototype | Cần đánh giá kỹ |
| Cross-play | Windows + Android + Web | PC + console + mobile theo kế hoạch |
| Chịu được host rời game? | Có thể kết thúc phiên | Cần host migration hoặc dedicated |
| Offline/LAN | Có/không, phải nói rõ | Tùy sản phẩm |
| Mỗi tháng dự kiến có bao nhiêu CCU/giờ server? | Ước lượng theo dữ liệu sản phẩm | Phụ thuộc tăng trưởng |
| Đội có vận hành backend không? | Ít người, muốn giảm vận hành | Có hạ tầng/DevOps |

**Phải ghi riêng hai yêu cầu**: “Game chạy được trên Android” và “Android có thể kết nối cùng phiên với Windows” là **hai kiểm thử khác nhau**. Tương tự, “WebGL build thành công” chưa chứng minh WebGL client tham gia được phiên live qua mạng thật.

### Hard gates và nice-to-have

- **Hard gate:** điều kiện không đạt là loại ứng viên, ví dụ phải kết nối từ WebGL browser tới server, phải hỗ trợ target console có SDK được cấp phép, hoặc phải chạy dedicated server trên môi trường hosting đã chọn.
- **Nice-to-have:** profiler đẹp, ví dụ mẫu phong phú, editor multiplayer simulation thuận tiện, dễ mở rộng API, hỗ trợ voice tích hợp.

**Đừng bù một hard gate thất bại bằng nhiều điểm tiện ích.** Package “dễ học” không cứu được dự án nếu target bắt buộc không thể dùng transport của nó.

## 4. Các nhóm giải pháp cần đưa vào shortlist

| Giải pháp | Điểm xuất phát | Cần xác minh trước khi chọn |
| --- | --- | --- |
| **Unity Netcode for GameObjects (NGO)** | Game xây với `GameObject`, `NetworkBehaviour`; co-op/nhóm nhỏ | Phiên bản Unity/NGO/UTP tương thích; authority, Relay, WebGL transport, dedicated server |
| **Unity Netcode for Entities (NfE)** | DOTS/Entities, server-authoritative và prediction cho hệ nhiều entity | Entities package/version, baking, transport, target, chuyển đổi GameObject ↔ ECS |
| **Mirror** | Networking cho GameObject, server/client, transport có thể thay thế | KCP/TCP/WebSockets phù hợp target; Relay/hosting và cách tích hợp thêm |
| **FishNet** | Networking GameObject với kiến trúc transport có thể thay thế | Tính năng nằm ở edition/package nào, transport Bayou/WebGL, prediction, hỗ trợ build đích |
| **Photon Fusion 2** | Nhiều topology (Host/Server/Shared), hệ Photon và networking workflow riêng | Đúng topology/SDK version, WebGL mode, Photon Cloud/AppId, CCU/bandwidth, server hosting nếu dùng dedicated |

**Không nên so tên package như so “một thư viện với một hệ sinh thái đầy đủ”**: ví dụ Netcode for GameObjects + Unity Transport + Multiplayer Services là **một stack có nhiều thành phần**, còn Photon Fusion có bộ SDK và các dịch vụ liên quan theo cách phân chia khác. Chi phí và độ phức tạp của các phần chưa có sẵn phải được cộng vào ứng viên tương ứng.

### Những nhận định kỹ thuật có cơ sở

- Tài liệu Unity phân biệt **Netcode for GameObjects** cho workflow GameObject/MonoBehaviour và **Netcode for Entities** cho DOTS với server authority/client prediction.
- Unity Transport là lớp thấp hơn Netcode; Multiplayer Services/Relay hỗ trợ kết nối phiên nhưng không thay gameplay netcode.
- Mirror có các transport **KCP, Telepathy, WebSockets** và một cơ chế Multiplex để server nhận client khác loại transport.
- FishNet liệt kê các transport theo nhu cầu, trong đó có **Bayou cho WebGL** và các transport kết hợp; phải xác nhận version đang dùng.
- Photon Fusion có **Dedicated Server, Client Host, Shared Authority**; không nên suy rằng các topology có **hành vi WebGL và chi phí vận hành giống nhau**.

Những thông tin này là **điểm bắt đầu**. Để ký quyết định, hãy lập bảng bằng chứng cho đúng phiên bản và build target.

## 5. Topology và authority tác động trực tiếp tới lựa chọn

| Topology | Nguồn quyết định gameplay | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| **Host/Client** | Máy một người chơi giữ vai trò host/server | Vận hành đơn giản, ít cần thuê server | Host quit, latency không đối xứng, host cheat |
| **Dedicated Server** | Process server riêng | State authority rõ, phù hợp đối kháng | Hosting/scale/monitoring, build server riêng |
| **Shared/Distributed authority** | Quyền sở hữu phân bố theo mô hình framework | Có thể phù hợp game ít cạnh tranh và kết nối qua cloud | Phức tạp xác minh state, handoff, giải quyết tranh chấp |
| **P2P trực tiếp** | Các peer trao đổi trực tiếp theo thiết kế | Ít hạ tầng trung tâm ở một số kịch bản | NAT/firewall, chống gian lận, đồng bộ và platform policy |

**Không coi RPC chạy được là đã có authority an toàn.** Nếu client tự gửi `health = 9999`, server không nên tin chỉ vì RPC có nguồn đúng phiên. Định nghĩa luật server thực hiện, input nào được client gửi, ownership của network object và validation/rate limiting.

### Khi host rời

Đặt câu hỏi: phiên bị kết thúc, chuyển host hay tiếp tục trên server khác? **Host migration** không có nghĩa tự xảy ra trong mọi stack, và có thể cần snapshot/state handoff. Test scenario host rời khác với **client mất kết nối rồi reconnect**.

### Dedicated server không phải Relay

Một dedicated server chạy simulation/authority; Relay giúp gói tin đi qua các rào cản kết nối. Một stack có thể dùng dedicated server kết nối trực tiếp qua IP/port, hoặc có relay vì yêu cầu hạ tầng, nhưng hai chức năng **không hoán đổi**.

## 6. Tương thích nền tảng: WebGL là phép thử loại sớm

WebGL/browser không cho ứng dụng Unity dùng **raw TCP/UDP .NET sockets** như desktop. Browser networking thường đi qua API được trình duyệt cho phép như WebSockets/WebRTC hoặc HTTP/Fetch, tùy SDK/transport hỗ trợ. WebGL client vì vậy không thể chỉ sử dụng một transport UDP desktop mà kỳ vọng nó tự chạy.

### Bảng platform – không dùng “dấu tích giả”

| Target | Điều kiện bắt buộc cần kiểm tra | Ví dụ phép thử |
| --- | --- | --- |
| **Windows/macOS/Linux** | IL2CPP/Mono, firewall, NAT, UDP/TCP/WSS, server reachability | Client ngoài LAN kết nối tới Host/dedicated |
| **Android** | Permission/network, NAT mạng di động, background/suspend, IL2CPP | Wi-Fi ↔ 4G, foreground/background, reconnect |
| **iOS** | iOS networking/TLS, background policy, ký ứng dụng, IL2CPP | App switch, khóa màn hình, restore session |
| **WebGL** | Transport **WSS/WebSocket** hay đường browser phù hợp, TLS, hosting, browser restrictions | Web client ↔ desktop/server thật qua HTTPS/WSS |
| **Console** | SDK/devkit/approval, account/online-service policies, package support có điều kiện | Build + cert smoke test trên devkit |
| **Dedicated server Linux/Windows** | Headless/server role, build backend, ports, SDK dependencies, deployment | Client nối từ hai thiết bị thật, stop/restart server |

**Không ghi “hỗ trợ console” chỉ vì một package quảng cáo cross-platform.** Ngoài package netcode còn có platform holder SDK, quyền devkit, phân phối plugin native, tài khoản, online services và certification. Chỉ đánh dấu **PASS** sau khi có build/test phù hợp trong môi trường được cấp quyền.

### WebGL: một vài khác biệt thực tế

- Dùng **WSS** khi trang web/triển khai yêu cầu kết nối bảo mật; một trang HTTPS thường không thể tùy tiện kết nối đến endpoint WebSocket không bảo mật theo policy trình duyệt.
- Với Unity Transport + Relay, tài liệu chính thức hướng dẫn dùng **WebSockets/WSS** khi cần WebGL; kiểm tra phiên bản UTP và cấu hình `UseWebSockets` tương ứng.
- Với Mirror, **Simple Web/WebSockets Transport** hỗ trợ browser client; một server có thể cần **Multiplex Transport** nếu nhận WebGL qua WebSocket và desktop qua UDP.
- Với Photon Fusion, tài liệu khuyến nghị **Shared Mode** cho WebGL trong nhiều kịch bản và không khuyến nghị Host/Server chạy trong tab browser do các giới hạn vòng đời/hiệu năng.
- Web tab background có thể bị giảm/tạm dừng hoạt động; **đừng chọn WebGL player làm Host quan trọng** khi phiên phải liên tục tồn tại lúc tab bị ẩn.
- HTTP API cross-origin chịu các quy tắc như **CORS**; WebSocket có origin/security policy riêng. Không suy rằng “nếu UnityWebRequest thành công thì gameplay transport chắc chắn thành công”.

**Kết luận:** chọn package, chọn topology và chọn transport phải được **chứng minh cùng một lúc trên browser thật**.

## 7. Ma trận hard gates theo ứng viên

Ví dụ một game cần **Windows + Android + WebGL**, co-op 4 người và một server authoritative. Dưới đây là bảng **mẫu để điền kết quả**, không phải đánh giá thật của từng nhà cung cấp.

| Điều kiện bắt buộc | NGO + UTP + Services | Mirror + transport chọn | FishNet + transport chọn | Fusion topology chọn |
| --- | --- | --- | --- | --- |
| Windows client build/joins | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Android client joins cùng session | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| WebGL browser joins qua endpoint bảo mật | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Dedicated/authority đúng game design | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Reconnect sau mất mạng | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Cross-version/protocol policy | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Giấy phép, chi phí và team chấp nhận | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

**Không có giá trị “Hỗ trợ = Có” khi chưa chạy bản build thích hợp.** Các hàng này cần dẫn tới issue/proof: build ID, package version, device, test log, kết quả test.

### Trạng thái đánh giá

- **PASS:** có bằng chứng kỹ thuật phù hợp đúng target và scenario.
- **FAIL:** thử đúng điều kiện và không đạt; ghi root cause hay limitation.
- **UNKNOWN:** chưa kiểm tra, không tính thành PASS.
- **NOT REQUIRED:** không thuộc yêu cầu của phiên bản phát hành này; ghi rõ vì sao.

Với hard gate, **UNKNOWN chưa đủ để chốt lựa chọn**. Nếu hai ứng viên đều UNKNOWN ở WebGL, hãy làm **spike** web client → server trước khi viết gameplay replication sâu.

## 8. Quy trình đánh giá hai vòng: loại kỹ thuật rồi chấm điểm

### Vòng 1 – Hard gate

Kiểm tra các điều kiện buộc phải đạt:

1. Các build targets bắt buộc thực sự build được với SDK/transport/version đã khóa.
2. Client của mọi nền tảng có thể kết nối cùng một phiên.
3. Topology phù hợp mức authority, số người, reconnect và host migration policy.
4. Phân phối packet/serialization phù hợp nhu cầu gameplay.
5. Giấy phép, quyền sử dụng, SDK bên thứ ba, điều kiện console và ngân sách có thể chấp nhận.
6. Không có blocker bảo mật/đáng tin cậy không thể giải quyết trong phạm vi dự án.

Ứng viên FAIL một hard gate **bị loại hoặc cần kế hoạch thay đổi requirements có phê duyệt**; không được dùng điểm đẹp ở vòng hai để vượt qua.

### Vòng 2 – Chấm điểm có trọng số

Một ví dụ trọng số cho game co-op nhỏ:

| Tiêu chí | Trọng số | Bằng chứng |
| --- | ---: | --- |
| API phù hợp GameObject/prefab/scene | 20% | Thời gian làm prototype và đổi scene |
| Transport/hosting/Relay dễ vận hành | 20% | Triển khai staging, NAT, reconnect |
| Prediction/interpolation/authority | 15% | Gameplay test có latency/loss |
| Bandwidth/CPU/GC | 15% | Network/CPU Profiler ở tải chuẩn |
| Debug/test tooling | 10% | Multiple clients, packet simulation |
| Chi phí/giấy phép/CCU | 10% | Báo giá/số liệu đo và hợp đồng hiện hành |
| Tài liệu, support, bảo trì | 10% | Changelog, issue response, package ownership |
| **Tổng** | **100%** | |

Thang điểm từng tiêu chí có thể là **0–5**, nhưng phải định nghĩa rõ “3” và “5” bằng tiêu chuẩn kiểm chứng. Với điểm `s_i` và trọng số `w_i`, tính:

\[
S = \sum_i \frac{w_i}{100} \times \frac{s_i}{5}.
\]

Ví dụ **giả định** ứng viên đạt 4, 4, 3, 5, 3, 4, 4 theo thứ tự trên:

\[
S =
0.20(4/5) + 0.20(4/5) + 0.15(3/5) +
0.15(5/5) + 0.10(3/5) + 0.10(4/5) +
0.10(4/5) = 0.78.
\]

Tổng **0,78/1** chỉ có ý nghĩa với cùng tiêu chí, bằng chứng và trọng số. Nó **không thay hard gates**, và không phải điểm chính thức của package nào.

## 9. Script đánh giá hard gates không phụ thuộc SDK

Để không vô tình đánh dấu UNKNOWN thành PASS, ta dùng một lớp C# thuần. Dữ liệu đầu vào do nhóm QA nhập từ kết quả build/smoke test, **không được hard-code là package hỗ trợ target chỉ vì tên package**.

### NetworkStackDecision.cs

~~~csharp
using System;

public enum EvidenceStatus
{
    Unknown,
    Pass,
    Fail,
    NotRequired
}

public enum CandidateGateResult
{
    Qualified,
    RequiresEvidence,
    Rejected
}

[Serializable]
public sealed class NetworkStackEvidence
{
    public string candidate;
    public EvidenceStatus desktopJoin;
    public EvidenceStatus androidJoin;
    public EvidenceStatus webGlJoin;
    public EvidenceStatus serverAuthority;
    public EvidenceStatus reconnect;
    public EvidenceStatus licenseApproved;
}

public static class NetworkStackDecision
{
    public static CandidateGateResult Evaluate(
        NetworkStackEvidence evidence)
    {
        if (evidence == null)
            throw new ArgumentNullException(nameof(evidence));

        EvidenceStatus[] required =
        {
            evidence.desktopJoin,
            evidence.androidJoin,
            evidence.webGlJoin,
            evidence.serverAuthority,
            evidence.reconnect,
            evidence.licenseApproved
        };

        bool missingEvidence = false;

        foreach (EvidenceStatus item in required)
        {
            if (item == EvidenceStatus.Fail)
                return CandidateGateResult.Rejected;

            // Game ví dụ bắt buộc mọi tiêu chí này.
            if (item != EvidenceStatus.Pass)
                missingEvidence = true;
        }

        return missingEvidence
            ? CandidateGateResult.RequiresEvidence
            : CandidateGateResult.Qualified;
    }
}
~~~

**Phân biệt model và thực tế:** code này không kiểm tra UDP/WSS, API, console hoặc server thật. Nó là **cổng ra quyết định**: chỉ khi một tiêu chí đã có evidence PASS thì mới được đánh dấu Qualified. Với dự án không cần WebGL/Android, hãy tạo một **requirements profile** có các hard gates tương ứng, không sửa trực tiếp tiêu chí thành PASS giả.

### EditMode tests

~~~csharp
using NUnit.Framework;

public sealed class NetworkStackDecisionTests
{
    private static NetworkStackEvidence AllPass()
    {
        return new NetworkStackEvidence
        {
            candidate = "candidate-from-real-test",
            desktopJoin = EvidenceStatus.Pass,
            androidJoin = EvidenceStatus.Pass,
            webGlJoin = EvidenceStatus.Pass,
            serverAuthority = EvidenceStatus.Pass,
            reconnect = EvidenceStatus.Pass,
            licenseApproved = EvidenceStatus.Pass
        };
    }

    [Test]
    public void UnknownWebGl_NeedsEvidence()
    {
        var evidence = AllPass();
        evidence.webGlJoin = EvidenceStatus.Unknown;

        Assert.AreEqual(
            CandidateGateResult.RequiresEvidence,
            NetworkStackDecision.Evaluate(evidence));
    }

    [Test]
    public void FailedAuthority_RejectsCandidate()
    {
        var evidence = AllPass();
        evidence.serverAuthority = EvidenceStatus.Fail;

        Assert.AreEqual(
            CandidateGateResult.Rejected,
            NetworkStackDecision.Evaluate(evidence));
    }

    [Test]
    public void AllGatesPassed_Qualifies()
    {
        Assert.AreEqual(
            CandidateGateResult.Qualified,
            NetworkStackDecision.Evaluate(AllPass()));
    }
}
~~~

Test trên chỉ xác minh **logic đánh giá**, chưa chứng minh package chạy được. Kết quả PASS cần đến từ **Player build/transport smoke test thật** ở mục tiếp theo.

## 10. Smoke test kết nối thực: cùng kịch bản cho mọi ứng viên

Không so package A bằng ví dụ chat đơn giản rồi package B bằng gameplay đầy đủ. Hãy định nghĩa một **kịch bản thống nhất**, sau đó triển khai adapter tối thiểu cho mỗi ứng viên:

~~~text
Client A (Windows)        Server/Host thử nghiệm       Client B (WebGL/Android)
       |                           |                              |
       |-- Authenticate/Join ------>|<------ Authenticate/Join ---|
       |-- Ping(id, timestamp) ---->|                              |
       |<--------- Pong(id) --------|                              |
       |-- RequestSpawn ------------>|------ NetworkObject spawn -->|
       |-- Move input -------------->|------ Position sync ------->|
       |-- RequestHit -------------->|------ HP state ------------>|
       |-- Disconnect -------------->|                              |
       |-- Reconnect --------------->|------ State restore ------->|
~~~

### Tiêu chí pass của một lượt

1. **Join**: client vào đúng session, không nhầm vùng hoặc version.
2. **Roundtrip**: gửi request có **sequence ID**, server phản hồi đúng ID; không đếm echo local như gói đã đến server.
3. **Spawn**: mỗi client thấy cùng network object ID và lifetime.
4. **State**: server-authoritative HP chỉ đổi khi request hợp lệ.
5. **Scene**: chuyển scene và late join có cơ chế dựng state nhất quán.
6. **Disconnect/reconnect**: khi rớt mạng, client không bị giữ ở “Connected” mãi; reconnect policy rõ ràng.
7. **Cleanup**: đóng session không giữ event callbacks, sockets, network prefabs hoặc native buffers ngoài ý muốn.
8. **Metrics**: ghi RTT, loss simulation, gửi/nhận bytes, CPU/GC và log lỗi theo từng device/build.

### Một interface dùng chung cho phép thử

~~~csharp
using System;
using System.Collections;
using UnityEngine;

[Serializable]
public sealed class NetworkSmokeResult
{
    public string candidate;
    public string platform;
    public bool joined;
    public bool echoedFromRemote;
    public bool stateConsistent;
    public bool reconnected;
    public int packetsSent;
    public int packetsReceived;
    public float rttP95Milliseconds;
    public string errorCode;
}

public interface INetworkSmokeAdapter
{
    // Adapter PHẢI thực hiện kết nối thật; không tự trả Pass.
    IEnumerator RunSmoke(Action<NetworkSmokeResult> completed);
}

public sealed class NetworkSmokeRunner : MonoBehaviour
{
    [SerializeField] private MonoBehaviour adapterBehaviour;

    private IEnumerator Start()
    {
        INetworkSmokeAdapter adapter =
            adapterBehaviour as INetworkSmokeAdapter;

        if (adapter == null)
        {
            Debug.LogError(
                "Chưa gắn adapter triển khai INetworkSmokeAdapter.");
            yield break;
        }

        NetworkSmokeResult result = null;

        yield return StartCoroutine(
            adapter.RunSmoke(r => result = r));

        if (result == null)
        {
            Debug.LogError(
                "Smoke adapter không trả kết quả.");
            yield break;
        }

        bool success =
            result.joined &&
            result.echoedFromRemote &&
            result.stateConsistent &&
            result.reconnected;

        Debug.Log(
            $"NetworkSmoke candidate={result.candidate} " +
            $"platform={result.platform} " +
            $"pass={success} " +
            $"RTT_p95_ms={result.rttP95Milliseconds:F1} " +
            $"sent={result.packetsSent} " +
            $"received={result.packetsReceived} " +
            $"error={result.errorCode}");
    }
}
~~~

**Điểm thiết kế quan trọng:**

- `NetworkSmokeRunner` **không import NGO/Mirror/Fusion/FishNet**: có thể tái sử dụng cho nhiều ứng viên.
- Adapter triển khai giao thức thật để Join, gửi/nhận remote echo, đo số liệu rồi trả `NetworkSmokeResult`; **đừng viết fake tự trả `true` khi dùng làm bằng chứng tương thích**.
- Test phải có **timeout/deadline và cleanup** nếu connection không hoàn thành. Một adapter không trả kết quả có thể khiến coroutine chờ mãi; bản production nên dùng state machine/timeout ở owner test.
- `rttP95Milliseconds` chỉ có ý nghĩa khi adapter thu **đủ nhiều roundtrips**, lưu cùng cách tính percentile; không điền một lần ping rồi gọi là p95.
- `success` là cổng tối thiểu của bài thử; kết quả thực còn cần test auth, security, cross-play matrix và chi phí.
- Không log access token, cookie, private player identifiers hoặc payload có thông tin cá nhân.

### Khi xây adapter thật

| SDK | Phần adapter cần dùng | Bằng chứng mong muốn |
| --- | --- | --- |
| NGO + Unity Transport | `NetworkManager`, network objects/messages theo phiên bản, Relay nếu chọn | Kết nối host/server, server RPC/replication, client state |
| Mirror | `NetworkManager`, `NetworkIdentity` và Transport được chọn | WebGL dùng WebSocket; Desktop dùng protocol được cấu hình |
| FishNet | Network manager, transports, ownership/replication APIs tương ứng | Join, object state, scene load, mất mạng |
| Fusion | `NetworkRunner`, topology/mode, session APIs và state authority | Host/Server/Shared đúng cấu hình, mobile/web lifecycle |

Tên API là **điểm định hướng**, không phải đoạn tích hợp hoàn chỉnh: version SDK và architecture cần được khóa trước khi viết adapter.

## 11. Đo bandwidth và tick rate trước khi chọn dịch vụ

Một package có thể “đồng bộ hoạt động” nhưng tạo lưu lượng hoặc CPU quá lớn khi số object tăng. Ước lượng sơ bộ:

\[
\text{payload bytes/giây/client}
\approx \text{bytes/update} \times
\text{updates/giây} \times
\text{objects nhận từ xa}.
\]

**Ví dụ giả định:** bốn người, mỗi client cần nhận state 60 bytes của **ba người còn lại**, 20 updates/s:

\[
60 \times 20 \times 3 =
3600\ \text{bytes/giây/client}.
\]

Đó mới là **payload thô**, chưa gồm header, ACK/reliable channel, encryption, snapshots, retransmissions, input gửi ngược, RPC, voice/chat, join và reconnect. Không dùng 3.600 bytes/s làm dự báo hóa đơn dịch vụ thực.

### Chỉ số tối thiểu

| Chỉ số | Vì sao cần |
| --- | --- |
| RTT median/p95 | Cảm giác điều khiển và late hit confirmation |
| Packet loss/reordering | Prediction/interpolation và reliable retransmit |
| Bytes sent/received | Bandwidth/traffic cost |
| Packets per second | Overhead packet processing/fragmentation |
| CPU main thread/worker | Serialize/deserialize, interpolation, networking tick |
| GC Alloc | RPC allocations, managed buffers, string serialization |
| Tick rate | Tốc độ replication, latency và CPU/bandwidth |
| Object count | Số NetworkObjects/Entities đang đồng bộ |
| Disconnect/reconnect rate | Kết nối thực tế trên mobile và mạng yếu |
| Server memory/CPU/CCU | Hosting capacity và cost |

**Không thể tối ưu chỉ bằng giảm tick rate**: giảm 30 Hz xuống 10 Hz có thể tiết kiệm bandwidth nhưng tăng độ trễ và gây giật. Tùy gameplay cần **delta compression, interest management, prediction, interpolation, state quantization** và phân chia reliable/unreliable hợp lý.

## 12. Bảo mật, authority, serialization và versioning

### Không tin client

- Client nên gửi **input/intention**, không tự quyết định vật phẩm quý/HP/tiền được cấp nếu thiết kế đòi server authority.
- Server validate **vị trí, khoảng cách hit, cooldown, tốc độ, rate limit và quyền owner** theo game rules.
- Không dùng client-side kiểm tra làm security boundary; client build có thể bị chỉnh sửa.
- Relay/TLS bảo vệ một số phần truyền tải nhưng **không kiểm tra tính hợp lệ của gameplay commands**.

### Serialization và ABI/AOT

- Kiểm tra serializer của SDK với structs, collections, enums, nullable/reference, generic types và các yêu cầu AOT/IL2CPP.
- Đồng bộ **version của protocol và content** giữa client/server; không giả định build v1 và v2 cùng tham gia được phiên khi prefab/network field layout khác.
- Làm **roundtrip test** cho một state điển hình gồm HP, pose, inventory IDs, quest flags và timestamp/tick.
- Thử packet vượt kích thước mong đợi: fragmentation, unreliable loss hoặc message rejection không được làm app crash.
- Không serialize cả GameObject graph hoặc gửi texture/audio raw mỗi tick nếu không có thiết kế streaming riêng.

### Late join và reconnect

Một client mới vào phải nhận **authoritative world state**: đã nhặt item nào, boss đã chết chưa, checkpoint nào, object nào đang tồn tại. RPC “đã xảy ra một lần” không tự thay thế snapshot state cho late join.

**Host migration** và **reconnect** là hai bài toán khác nhau. Một client reconnect tới server còn tồn tại thường có đường khôi phục dễ hơn khi **host cũ đã biến mất hoàn toàn** và toàn bộ state cần chuyển sang host mới.

## 13. Chi phí không chỉ là license package

Bảng tổng chi phí cần tính cho **sản phẩm sau khi phát hành**, không chỉ lúc tạo prototype.

| Thành phần chi phí | Câu hỏi kiểm tra |
| --- | --- |
| Package license/edition | Những tính năng cần có thuộc tier nào? Có giới hạn redistribution? |
| CCU | Concurrent users/peak traffic tính và định giá ra sao? |
| Bandwidth | Chi phí ingress/egress/Relay, tính theo vùng và traffic profile? |
| Dedicated servers | CPU/RAM/instance hours, autoscaling, region, idle time? |
| Authentication/Lobby/Matchmaking | Có tính phí hoặc quota riêng? |
| NAT/relay | Bao nhiêu phiên cần relay, latency và traffic tính thế nào? |
| Voice/chat | SDK/dịch vụ riêng, moderation/privacy/retention? |
| Monitoring/analytics | Logs, metrics, alerts và lưu trữ? |
| Console/platform support | Hợp đồng, SDK/license, devkit/certification, support plan? |
| Vendor migration | Chi phí thay API, rewrite authority, protocol, backend/hosting? |

**Tránh chốt con số giá cố định trong bài học**: báo giá, free tier, CCU/bandwidth pricing và điều kiện dịch vụ thay đổi theo thời gian. Ghi ngày, tên plan, link và giả định khi làm bảng TCO thực tế.

### Ước lượng TCO theo kịch bản

Thay vì chỉ hỏi “thư viện nào miễn phí?”, hãy lập ba kịch bản:

- **Prototype:** vài người online, một region, không cần hoạt động 24/7.
- **Soft launch:** nhiều máy/region, theo dõi disconnect và latency thật.
- **Live operations:** CCU cao, nhiều phiên liên tục, autoscaling, support và SLA nếu có.

Một giải pháp “rẻ ở prototype” có thể đắt khi cần dedicated hosting hoặc vận hành anti-cheat. Ngược lại, dịch vụ managed có phí nhưng giảm công vận hành có thể hợp với nhóm nhỏ. **Quyết định dựa trên chi phí tổng có chứng cứ**, không chỉ package download price.

## 14. Các điều kiện tương thích phải kiểm tra trên build thật

| Tình huống | Lỗi thường gặp | Cách thử |
| --- | --- | --- |
| Windows Host + Windows Client | NAT, firewall, port forward | Thử khác mạng, không chỉ localhost |
| Windows Server + Android Client | Wi-Fi/4G NAT, app background | Chuyển mạng, suspend/resume, reconnect |
| Linux headless server + Windows/WebGL | Server dependency, transport, TLS/port | Build dedicated, deployment staging |
| WebGL trên HTTPS | WebSocket endpoint không WSS, browser policy | Browser devtools + WSS thật |
| Android + iOS cross-play | IL2CPP, build versions, auth providers | Hai thiết bị thật chung session |
| Console + PC | Online services/entitlements, platform restrictions | Devkit và SDK đúng quyền |
| Host bị kill | Session mất state hoặc client treo | Kill process, kiểm tra migration/exit policy |
| Client vào muộn | Không sync state đã thay đổi | Late join sau boss và item pickups |
| Sai protocol version | Deserialize lỗi hoặc state sai | Client v1 vào server v2 theo policy |
| Thử 100 ms RTT và loss | Movement giật, RPC lặp, timeouts | Network simulation có seed |
| Disconnect giữa scene load | Object duplicate hoặc session cũ | Cancel/cleanup, reconnect lại |
| 16–32 clients stress | CPU/bandwidth/GC tăng đột biến | Load test tại server và device |

**Không dùng kết quả Multiplayer Play Mode trên một máy để chứng minh WebGL/mobile/network WAN đã được hỗ trợ.** Công cụ đó rất hữu ích cho vòng lặp phát triển, nhưng bằng chứng target phải đến từ **build thực ở target đó**.

## 15. Test protocol, transport và topology riêng

Một lỗi “không kết nối được” có thể xảy ra trước khi gameplay RPC chạy. Hãy xác định tầng hỏng:

~~~text
Launch build
  ├── Package compile / IL2CPP AOT / native dependency
  ├── Auth / identity / permission
  ├── Session discovery / join / region
  ├── Transport handshake / WSS / UDP / firewall
  ├── Netcode spawn, ownership, serialize
  ├── Gameplay authority / RPC / prediction
  └── Reconnect / cleanup / server shutdown
~~~

### Phép thử tách tầng

- **Không join được:** xem transport logs, firewall, Relay allocation, endpoint và TLS trước khi sửa `NetworkBehaviour`.
- **Join được, state không sync:** xem network prefab registrations, spawn permissions, authority, serialization và version.
- **Chỉ WebGL lỗi:** kiểm tra WSS/WebSocket, browser console, HTTPS deployment, CORS cho HTTP APIs và tab lifecycle.
- **Chỉ Android lỗi:** kiểm tra permissions, mobile NAT, IL2CPP, background policies, region và power constraints.
- **Chỉ dedicated server lỗi:** kiểm tra headless/server role, service initialization, ports, scene setup và authority bootstrap.
- **Host rời, clients đơ:** xem host migration/leave policy; Relay không tự giải quyết authority takeover.

Mỗi log nên có **build version, package versions, platform, transport, topology, session ID đã ẩn danh và error category**. Không log bearer token, API secret, private user data hay thông tin định danh nhạy cảm.

## 16. Bài thực hành: chọn stack cho game co-op đa nền tảng

**Bối cảnh:** game co-op Unity 3D có bốn người cùng đánh boss. Gameplay dùng GameObject/MonoBehaviour, scene riêng cho MainMenu và Arena, có vật phẩm nhặt một lần, HP của boss là state authoritative. Dự kiến phát hành trên **Windows, Android và WebGL**, trong đó WebGL **chỉ làm client**. Nhóm muốn đánh giá ba ứng viên thực tế (ví dụ NGO, Mirror và Photon Fusion) trước khi chọn; có thể thêm FishNet nếu có thời gian.

### Thông số cố định

| Hạng mục | Dữ kiện |
| --- | --- |
| Người chơi/phiên | **4** |
| Nền tảng bắt buộc | Windows desktop, Android, WebGL browser |
| WebGL topology | **Client only**, không chọn browser làm Host |
| Gameplay tick thử | **20 Hz** |
| State sync | Player position, boss HP, item picked flags |
| Authority | Server hoặc Host xác nhận hit/item, không tin Client tự cấp |
| Network conditions | LAN, WAN, RTT 100 ms, packet loss 2% |
| Vòng kết nối | Join → move → hit → pickup → scene reload → disconnect → reconnect |
| Máy phục vụ | Host desktop hoặc dedicated test server theo ứng viên |
| Load test | 4 clients cùng phiên, có stress test ngoài phạm vi |
| Đầu ra | Ma trận PASS/FAIL/UNKNOWN, số đo và khuyến nghị |

### Phần A – Chuẩn bị và loại sớm

1. Ghi version Unity, platform build targets, backend IL2CPP/Mono, SDK và transport của **mỗi ứng viên**.
2. Với NGO, quyết định dùng Unity Transport trực tiếp hay **Multiplayer Services/Relay**; nếu WebGL, đối chiếu cấu hình WSS theo tài liệu đúng phiên bản.
3. Với Mirror/FishNet, chọn **transport WebGL phù hợp** và test server nhận đồng thời desktop/mobile/browser.
4. Với Fusion, chọn **topology có tài liệu hỗ trợ WebGL theo phiên bản**; không coi mọi mode tương đương.
5. Build một scene mạng tối thiểu trên Windows/Android/WebGL. Nếu một ứng viên không build, ghi FAIL + nguyên nhân trước khi làm gameplay.
6. Chỉ khi join thử hoạt động, triển khai boss HP và pickup synchronization.
7. Kiểm tra giấy phép/giá/quyền sử dụng cho soft launch; ghi **UNKNOWN** nếu chưa có bằng chứng, không tự PASS.

### Phần B – Smoke test và đo

8. Chạy cùng một kịch bản Roundtrip/Spawn/Hit/Pickup/Scene/Disconnect/Reconnect.
9. Test **Windows ↔ Android**, **Windows ↔ WebGL** rồi phiên **Windows + Android + WebGL** đồng thời.
10. Gây RTT 100 ms và 2% loss bằng simulator/harness phù hợp; ghi input lag, state correction, reconnect time và p95 RTT.
11. Thử Host thoát giữa trận; nếu chọn Host/Client, ghi rõ game kết thúc hay cần host migration.
12. Dùng Multiplayer Tools/Profiler hoặc công cụ của package để đo bytes/s, packets/s, CPU, GC và server resource.
13. Chạy qua nhiều scene transitions, xác nhận network objects không nhân đôi và scene event handlers được cleanup.
14. Trên WebGL, kiểm tra HTTPS/WSS deployment thật, page refresh, background tab và lỗi browser console.
15. Trên Android, chuyển Wi-Fi → mobile data, khóa màn hình rồi quay lại, kiểm tra reconnect policy.

### Phần C – Bảng báo cáo tự điền

| Tiêu chí | Ứng viên A | Ứng viên B | Ứng viên C |
| --- | --- | --- | --- |
| Unity/package/transport version | … | … | … |
| Windows build + join | PASS/FAIL/? | PASS/FAIL/? | PASS/FAIL/? |
| Android join | PASS/FAIL/? | PASS/FAIL/? | PASS/FAIL/? |
| WebGL WSS join | PASS/FAIL/? | PASS/FAIL/? | PASS/FAIL/? |
| Cross-platform 4 players | PASS/FAIL/? | PASS/FAIL/? | PASS/FAIL/? |
| Authority/pickup test | PASS/FAIL/? | PASS/FAIL/? | PASS/FAIL/? |
| Host exit policy | … | … | … |
| Reconnect succeeds | PASS/FAIL/? | PASS/FAIL/? | PASS/FAIL/? |
| RTT p95, 100 ms simulated | … | … | … |
| Bandwidth sent/received | … | … | … |
| CPU/GC peak | … | … | … |
| Licenses and operations | … | … | … |
| **Hard gate result** | **…** | **…** | **…** |
| Weighted score, nếu đủ bằng chứng | … | … | … |

Dấu “?” ở bảng này là **UNKNOWN** chứ không phải PASS. Số đo phải lấy từ **Player build và backend/transport thật**. Kết luận cần giải thích vì sao một ứng viên bị loại hoặc vượt trội ở đúng nhu cầu của game.

### Nghiệm thu

- Có danh sách **hard gates rõ ràng** trước khi chấm điểm.
- Test WebGL dùng đúng đường browser network, không ép UDP socket.
- Có ít nhất hai ứng viên được đưa qua cùng smoke scenario.
- Đã kiểm tra server-authoritative HP/item state, late join và reconnect.
- Có log của Windows, Android, WebGL và server/host kèm package/transport versions.
- Có đo RTT/loss, bandwidth, CPU, GC, không chỉ FPS.
- Có đánh giá **Host exit** và chi phí vận hành.
- Không có token/secret hoặc player data nhạy cảm trong báo cáo.
- Kết luận ghi đủ **lợi ích, giới hạn, rủi ro và thử nghiệm còn UNKNOWN**.

## 17. Những sai lầm thường gặp khi chọn package mạng

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chọn vì sample video trông mượt | Không biết khả năng cross-play/hosting | Requirements + hard gate |
| Đồng nhất Relay với dedicated server | Tin nhầm Relay kiểm soát gameplay | Phân biệt connectivity và authority |
| Chỉ chạy hai Editor instances | Không phát hiện browser/socket/mobile/IL2CPP | Player builds trên target |
| Cho rằng transport UDP dùng được trong WebGL | Web client không kết nối | WebSockets/WSS transport phù hợp |
| Chọn package nhưng bỏ qua topology | Host/Server/Shared có tính đúng/chi phí khác | Chốt topology trước khi implement |
| Dùng phiên bản docs khác SDK | API compile lỗi, behavior khác | Pin versions và đọc docs đúng |
| Đánh dấu UNKNOWN thành PASS | Lock stack quá sớm | Evidence gate không bù điểm |
| Tin client tự gửi HP/reward | Cheat và desync | Server validation, ownership |
| Không đo bandwidth | Chi phí Relay/hosting lớn khi CCU tăng | Workload + traffic math + profiler |
| Không thử Host quit/reconnect | Mất phiên hoặc dữ liệu | Test failure/lifecycle |
| Không thử version mismatch | Client cũ gây deserialize lỗi | Protocol/version gating |
| Giả định console có sẵn | Gặp rào cản SDK/cert/license | Devkit và chính sách nền tảng |
| So A có prediction với B không có prediction | Không công bằng | Cùng tính năng/quality/authority |
| Thử LAN rồi công bố ổn định Internet | NAT/firewall/region chưa được đo | WAN, mobile network, Relay/port |
| Không budget thời gian migrate | Vendor lock-in cao | Adapter + decision log + fallback |

**Đường sửa:** đặt câu hỏi “test nào chứng minh điều này đúng?” trước mỗi khẳng định “package X hỗ trợ Y”.

## 18. Câu hỏi ôn tập

1. Netcode khác Transport, Relay và Matchmaking ở trách nhiệm nào?
2. Vì sao một game dùng Relay vẫn có thể là Host-authoritative?
3. Tại sao phải quyết định topology trước khi so sánh packet synchronization?
4. Vì sao **WebGL build thành công** không chứng minh mạng chạy trong browser?
5. WSS khác UDP như thế nào về khả năng dùng trên WebGL?
6. Những điều gì khiến Mirror phải chọn WebSocket transport riêng cho browser client?
7. Vì sao không được suy rằng mọi topology của Fusion phù hợp WebGL như nhau?
8. Netcode for GameObjects và Netcode for Entities khác nhau về kiến trúc game dữ liệu?
9. Server-authoritative HP cần validate thông tin gì do Client gửi?
10. Hard gate khác weighted score thế nào?
11. Vì sao UNKNOWN không được xem là PASS?
12. Bạn sẽ tạo bằng chứng gì để xác nhận Android và Windows chơi cùng một phiên?
13. Nếu RPC hoạt động nhưng state không cập nhật cho người vào muộn, bạn sẽ kiểm tra điều gì?
14. Tại sao reconnect khác host migration?
15. Tại sao 3.600 bytes/s payload không bằng traffic billing thực?
16. Những số liệu nào cần đo khi packet loss 2% và RTT 100 ms?
17. Chi phí của package chỉ gồm license download price không? Hãy nêu các khoản khác.
18. Vì sao thử WebGL sau khi đã xây toàn bộ gameplay network sẽ rủi ro?
19. Cần làm gì khi Unity Editor, netcode package và transport docs không trùng phiên bản?
20. Một kết luận chọn stack đáng tin cần có những bằng chứng và điều kiện chưa kiểm tra nào?

## 19. Tài liệu chính thức để đối chiếu phiên bản

Những trang sau giúp xác minh **phiên bản và topology thực tế**. Khi triển khai, kiểm tra ngày cập nhật và tài liệu của đúng SDK đang khóa:

- [Unity: Netcode for GameObjects và Netcode for Entities](https://docs.unity.com/en-us/multiplayer/netcode/netcode) — định hướng hai mô hình netcode.
- [Unity: Multiplayer Services/Relay với Netcode for GameObjects](https://docs.unity.com/en-us/mps-sdk/tutorials/relay-and-ngo) — các bước kết nối và lưu ý WebSocket/WebGL.
- [Unity: Relay limitations](https://docs.unity.com/en-us/mps-sdk/relay-limitations) — các giới hạn về WebGL, protocol, session và Relay.
- [Unity: Multiplayer Tools và Multiplayer Play Mode](https://docs.unity.com/en-us/multiplayer/netcode/networking-utilities) — công cụ thử và profiling.
- [Mirror: Transports](https://mirror-networking.gitbook.io/docs/manual/transports) và [WebSockets Transport](https://mirror-networking.gitbook.io/docs/manual/transports/websockets-transport) — lựa chọn KCP/TCP/WebSockets.
- [Mirror: Multiplex Transport](https://mirror-networking.gitbook.io/docs/manual/transports/multiplex-transport) — nhiều loại client transport cùng kết nối server.
- [FishNet: Transports](https://fish-networking.gitbook.io/docs/guides/high-level-overview/transports) — lựa chọn transport và WebGL-specific solution.
- [Photon Fusion: Topology choices](https://doc.photonengine.com/fusion/v2/fusion-choose) — Dedicated Server, Host và Shared Mode, lưu ý WebGL.
- [Photon Fusion: SDK requirements/platforms](https://doc.photonengine.com/fusion/v2/getting-started/sdk-download) — version, platforms và requirements.

**Kết luận:** Chọn package mạng cho Unity là bài toán **phù hợp kiến trúc và khả năng triển khai**, không phải cuộc thi số lượng tính năng. Trước tiên xác định gameplay authority, topology, target platforms, WebGL transport và ngân sách. Sau đó dùng **hard gates, smoke tests đa nền tảng, network simulation, Profiler và phép tính TCO** để loại rủi ro sớm. Chỉ chốt stack khi các yêu cầu bắt buộc đã có bằng chứng trên **Player build của thiết bị đích**, và ghi rõ những giới hạn còn lại.

