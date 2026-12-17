# Kiểm thử async-await, actor và task trên iOS

## Bối cảnh và mục tiêu học tập

Ứng dụng **Kho Di Động** chạy trên iPhone/iPad có luồng tải phiếu từ API, cập nhật SQLite/Core Data, lưu thao tác ngoại tuyến và đồng bộ lên server. Người dùng có thể mở nhiều màn, chuyển tài khoản, hủy tải ảnh, rời ứng dụng hoặc đổi kết nối mạng trong khi những tác vụ Swift đang chờ. Một bài unit test chỉ gọi `await repository.load()` rồi kiểm dữ liệu trả về chưa đủ chứng minh rằng hai lần tải đồng thời không tạo hai request thừa, một actor không bị **reentrancy** làm âm tồn kho, hay kết quả từ tài khoản A không cập nhật giao diện của tài khoản B.

Bài thuộc chương **Kiểm thử logic và dữ liệu** trong module **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền; đồng thời hiểu khi nào nên chọn giải pháp đa nền tảng. Bài **chỉ tập trung vào kiểm thử `async-await`, `actor` và `Task` trong Swift trên iOS**, kết nối với logic, dữ liệu và tác vụ thực tế. Không có `SPECIAL_NOTE` bổ sung. Mã, ID, thời gian và số liệu trong bài là ví dụ giảng dạy; cần chạy kiểm chứng bằng cấu hình Swift/Xcode của dự án khi đưa vào sản phẩm.

Sau bài, bạn có thể:

1. Phân biệt **hàm `async`**, **điểm treo `await`**, **structured tasks** và **unstructured tasks**, **actor isolation**, **MainActor** và **cooperative cancellation**.
2. Viết **XCTest `async throws`** và **Swift Testing `@Test` / `#expect`** để kiểm kết quả, lỗi, callback và asynchronous events mà không chờ bằng `sleep` tùy ý.
3. Thiết kế **fake service, actor recorder, test gate, injected clock/dispatcher**, kiểm soát thứ tự thực thi và assert sự kiện ổn định.
4. Chủ động tái hiện **actor reentrancy**, lost update, single-flight, stale response, session change và các race conditions hợp lệ.
5. Chứng minh task **bị hủy**, **quan sát cancellation**, **không ghi side effect sau khi hủy**, và giải phóng tài nguyên/continuation đúng cách.
6. Kiểm thử **`AsyncSequence`/`AsyncStream`, task group, MainActor-bound state, URLSession adapter** và persistence/offline qua các tầng unit/integration/UI.
7. Xây danh mục kiểm thử, ma trận rủi ro, bộ bài thực hành có đáp án và checklist CI cho Swift Concurrency trong ứng dụng di động.

## 1. Mô hình thực thi Swift Concurrency phải hiểu trước khi test

### 1.1. `async` không đồng nghĩa chạy nền

Hàm `async` **có thể treo** tại `await`; điều đó không tự bảo đảm chạy trên background thread hoặc giúp mọi thao tác CPU-heavy tự trở thành không chặn UI. Một hàm `@MainActor async` vẫn bị ràng buộc với MainActor ở các đoạn actor-isolated, và synchronous CPU work dài trong đó vẫn có thể gây giật màn hình.

```swift
struct Product: Codable, Sendable, Equatable {
    let id: String
    let title: String
}

protocol ProductAPI: Sendable {
    func fetchProduct(id: String) async throws -> Product
}

struct ProductRepository: Sendable {
    let api: any ProductAPI

    func load(id: String) async throws -> Product {
        // await đánh dấu điểm hàm có thể suspend.
        try await api.fetchProduct(id: id)
    }
}
```

Khi unit test `ProductRepository.load`, injected fake có thể trả ngay một sản phẩm; không cần simulator, mạng hay `Task.sleep`. Nhưng riêng test này chưa kiểm logic **hủy task, request đua nhau hoặc HTTP thật**.

### 1.2. Bốn khái niệm dễ bị gọi chung là “async”

| Khái niệm | Cách hoạt động | Điều test cần kiểm |
|---|---|---|
| `async/await` | Thực thi có các điểm treo và lỗi async | Giá trị, lỗi, điểm chuyển state |
| `actor` | Bảo vệ state mutable qua actor isolation; có thể **reentrant** khi suspend | Invariant khi nhiều lời gọi xen kẽ, account scope |
| `Task { … }` | Tạo unstructured task; có handle để await/cancel | Lifetime, ownership, cancellation, cleanup |
| `withTaskGroup / withThrowingTaskGroup` | Structured child tasks nằm trong scope group | Kết quả, lỗi, cancel children, bảo đảm kết thúc scope |
| `Task.detached { … }` | Task độc lập với actor context; không kế thừa actor isolation/task-local context như task thông thường | Chứng minh không vô tình cập nhật UI/đọc context sai |
| `MainActor` | Global actor dành cho công việc UI/main-isolated | Không rò state sau navigation/logout, cập nhật UI đúng isolation |

**Không nhầm:** `Task { … }` tạo bên trong một async function **không** tự trở thành child của structured task đang gọi theo cách `async let`/task group; nó là unstructured task và cần quản lý lifetime/cancel rõ ràng. Task do `Task { }` tạo trong actor context thường **kế thừa actor context**; `Task.detached` không nên được dùng tùy tiện để “né” isolation.

### 1.3. Điểm `await` làm actor có thể reentrant

Một actor bảo đảm **không có hai đoạn actor-isolated chạy cùng lúc trên actor đó**, nhưng khi một method actor **treo tại `await`**, lời gọi khác có thể vào và thay state trước khi method ban đầu tiếp tục.

```text
Actor Stock:
    available = 1

Task A: read available = 1
Task A: await server/fixture  <-- actor được giải phóng
Task B: read available = 1
Task B: await server/fixture  <-- actor được giải phóng
Task A: decrement -> available = 0
Task B: decrement -> available = -1  [sai invariant]
```

Actor isolation **chặn data race trên actor state**, nhưng không tự chặn **logic race** do giả định state vẫn như cũ sau `await`. Unit test về reentrancy phải cưỡng bức được lịch xen kẽ gây lỗi, thay vì chạy 1.000 lần rồi hy vọng scheduler tự tạo đúng timing.

### 1.4. Sơ đồ các lớp cần kiểm

```mermaid
flowchart TD
    UI["SwiftUI / UIKit @MainActor"] --> VM["ViewModel / Coordinator"]
    VM --> TASK["Task handles, cancellation, task groups"]
    TASK --> ACT["Actor: state / session / inflight cache"]
    ACT --> REPO["Repository async functions"]
    REPO --> DB["Local persistent store"]
    REPO --> NET["URLSession / network adapter"]
    NET --> API["Backend / provider"]
    UNIT["Unit: fake + deterministic gate"] -.-> VM
    UNIT -.-> TASK
    UNIT -.-> ACT
    INT["Integration: URLProtocol / DB"] -.-> REPO
    DEVICE["UI / device tests"] -.-> UI
    DEVICE -.-> API
```

Trong unit tests, **điều khiển phụ thuộc và scheduler** khi có thể; integration tests xác nhận adapter, DB, URLSession và concurrency boundary; một số UI/device tests xác nhận scene lifecycle, navigation, background work và MainActor-facing behavior.

### 1.5. `Sendable` và strict concurrency checking không phải framework test

`Sendable` là cam kết kiểu dữ liệu có thể di chuyển an toàn qua ranh giới concurrency. Swift strict concurrency checking có thể phát hiện vấn đề **ở compile time** (actor-isolated access, closure captures không Sendable). Test runner và runtime vẫn cần xác minh **business invariants**, cancellation và reentrancy. Không tắt warnings bằng `@unchecked Sendable` cho toàn bộ code test chỉ để compiler im lặng; cần thiết kế actor/fake bảo vệ mutable state và chỉ dùng unchecked khi đã có cơ chế synchronization thật, document rõ.

## 2. Viết XCTest async cơ bản: kết quả, lỗi và callback

### 2.1. Test method `async throws`

XCTest hỗ trợ test method `async` / `async throws`. Có thể await function trực tiếp; không tạo một expectation khi API đang test **đã trả về bằng async**.

```swift
import XCTest

struct FakeProductAPI: ProductAPI {
    let response: Product

    func fetchProduct(id: String) async throws -> Product {
        response
    }
}

final class ProductRepositoryTests: XCTestCase {
    func testLoadsExpectedProduct() async throws {
        let fake = FakeProductAPI(
            response: Product(id: "P-9", title: "Hàng mẫu")
        )
        let sut = ProductRepository(api: fake)

        let actual = try await sut.load(id: "P-9")

        XCTAssertEqual(
            actual,
            Product(id: "P-9", title: "Hàng mẫu")
        )
    }
}
```

**Lợi ích:** khi `load` throw, XCTest ghi nhận failure thay vì test treo; khi trả đúng dữ liệu, test ổn định không phụ thuộc tốc độ CPU. Nhưng với fake trả bất kỳ product cho mọi ID, test trên **không xác minh request parameter**; muốn chứng minh repository gửi đúng `id`, dùng recorder fake/spy có bảo vệ state.

### 2.2. Test lỗi bằng `do/catch`

```swift
import XCTest

enum CatalogError: Error, Equatable, Sendable {
    case unavailable
}

struct FailingProductAPI: ProductAPI {
    func fetchProduct(id: String) async throws -> Product {
        throw CatalogError.unavailable
    }
}

final class ProductFailureTests: XCTestCase {
    func testPropagatesServiceFailure() async {
        let sut = ProductRepository(api: FailingProductAPI())

        do {
            _ = try await sut.load(id: "P-9")
            XCTFail("Cần ném lỗi khi API unavailable")
        } catch let error as CatalogError {
            XCTAssertEqual(error, .unavailable)
        } catch {
            XCTFail("Loại lỗi không mong đợi: \(error)")
        }
    }
}
```

Không bắt `catch { }` rỗng rồi cho test xanh vì có **bất kỳ lỗi**: điều đó dễ che lỗi cancellation/decoding/unauthorized dưới dạng “expected error”. Phải assert **loại lỗi hoặc contract** mong đợi.

### 2.3. XCTest async assertions: tránh đặt `await` trong autoclosure

Một số XCTest assertions nhận `@autoclosure` **không hỗ trợ gọi async trực tiếp**. Cách an toàn, dễ đọc:

```swift
let value = await actor.currentCount()
XCTAssertEqual(value, 1)
// Không mặc định viết XCTAssertEqual(await actor.currentCount(), 1)
// khi autoclosure của assertion không hỗ trợ async.
```

Tương tự với `Task.value`: lấy kết quả trước, rồi assert. Swift 6/Xcode có thể siết concurrency checking hơn các mẫu test cũ; kiểm build test target thực thay vì copy lời giải trên một phiên bản SDK khác.

### 2.4. Khi vẫn cần XCTest expectations

Một số API truyền thống trả kết quả qua **completion handler/delegate/NotificationCenter**. Dùng expectation khi không có API async thích hợp và cần chờ callback theo timeout.

```swift
import XCTest

protocol LegacyDownloadService {
    func fetch(completion: @escaping (Result<Data, Error>) -> Void)
}

final class LegacyCallbackTests: XCTestCase {
    func testLegacyCompletionArrives() async {
        let finished = expectation(description: "download completed")
        let fake = ImmediateLegacyDownloader()

        fake.fetch { result in
            if case .success(let bytes) = result {
                XCTAssertEqual(bytes, Data([1, 2, 3]))
            } else {
                XCTFail("Cần success từ fake")
            }
            finished.fulfill()
        }

        await fulfillment(of: [finished], timeout: 2.0)
    }
}

struct ImmediateLegacyDownloader: LegacyDownloadService {
    func fetch(completion: @escaping (Result<Data, Error>) -> Void) {
        completion(.success(Data([1, 2, 3])))
    }
}
```

`await fulfillment(of:timeout:enforceOrder:)` là lựa chọn **concurrency-safe** của XCTest trong async tests; không gọi synchronous `wait(for:timeout:)` trong một context có nguy cơ chặn main thread/actor và deadlock. `XCTestExpectation.expectedFulfillmentCount` có ích cho callback count, nhưng mỗi callback cần verify payload/ownership chứ không chỉ đếm số lần.

Nguồn Apple: [Asynchronous Tests and Expectations](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations), [fulfillment(of:timeout:enforceOrder:)](https://developer.apple.com/documentation/xctest/xctestcase/fulfillment%28of%3Atimeout%3Aenforceorder%3A%29).

### 2.5. Timeouts là cơ chế bảo vệ test, không thay test scheduler

Một test chờ vô hạn khi API bug sẽ làm CI treo. Có thể dùng expectation timeout, test execution time allowance và CI watchdog. Nhưng timeout **không quyết định thứ tự** giữa hai tasks; test một race bằng “chờ 100ms rồi assert” vẫn là nondeterministic. Phần tiếp theo dùng **test gate/barrier** để chắc chắn task đã đến đúng điểm treo trước khi ra lệnh tiếp.

## 3. Swift Testing: `@Test`, `#expect`, `#require` và `confirmation`

### 3.1. Async test trong Swift Testing

Nếu test target đã có Swift Testing framework:

```swift
import Testing

@Test("Repository trả đúng dữ liệu từ API giả")
func loadsProduct() async throws {
    let sut = ProductRepository(
        api: FakeProductAPI(
            response: Product(id: "P-9", title: "Hàng mẫu")
        )
    )

    let actual = try await sut.load(id: "P-9")
    #expect(actual.id == "P-9")
    #expect(actual.title == "Hàng mẫu")
}
```

`#expect` ghi issue khi điều kiện sai; `#require` hữu ích khi cần **unwrapping để tiếp tục test**. Swift Testing và XCTest có thể cùng tồn tại trong project khi môi trường hỗ trợ; chọn theo Xcode/Swift toolchain và yêu cầu dự án, không trộn hai bộ assertions trong cùng một test vô lý.

### 3.2. Dùng `confirmation` khi xác nhận sự kiện

Khác với XCTest expectation, Swift Testing **`confirmation` không tự chờ sự kiện xảy ra sau khi scope closure kết thúc**. Hàm cần gọi code dưới test và **await hành động** trước khi closure kết thúc; confirmation giúp đếm occurrences trong phạm vi đó.

```swift
import Testing

struct NotificationEmitter {
    func deliver(
        onEvent: @Sendable (Int) -> Void
    ) async {
        onEvent(4)
        onEvent(9)
    }
}

@Test("Hai sự kiện được gửi đúng một lần mỗi cái")
func emitsTwoEvents() async {
    let emitter = NotificationEmitter()

    await confirmation("deliver twice", expectedCount: 2) {
        confirm in
        await emitter.deliver { value in
            if value == 4 || value == 9 {
                confirm()
            }
        }
    }
}
```

Khi một callback đến **sau** closure `confirmation` đã return, không dùng cấu trúc trên với kỳ vọng nó sẽ đợi ngầm. Hãy dùng async API/AsyncSequence để đợi kết quả, điều khiển gate hoặc sử dụng XCTest expectation có timeout thích hợp. Nếu event chỉ xác nhận “được gọi hai lần”, cần thêm assertion về **payload values** khi logic phụ thuộc thứ tự/dữ liệu; hiện ví dụ đếm 2 values hợp lệ nhưng một giá trị trùng hai lần vẫn thỏa điều kiện đếm, nên nên assert expected sequence bằng recorder nếu muốn bảo vệ điều đó.

Nguồn Apple: [Testing asynchronous code](https://developer.apple.com/documentation/testing/testing-asynchronous-code), [Expectations and confirmations](https://developer.apple.com/documentation/testing/expectations).

### 3.3. Chọn XCTest hay Swift Testing theo mục tiêu

| Mục tiêu | XCTest | Swift Testing |
|---|---|---|
 Async function returning value | `async throws` + `XCTAssert…` | `@Test async throws` + `#expect` |
 Throwing/error cases | `do/catch`, `XCTAssertThrowsError` cho sync | `#expect(throws:)` và try/await theo API |
 Legacy callback later | `expectation` + `await fulfillment` | `confirmation` nếu event diễn ra trong closure; khác thì async bridge |
 UI automation | XCUIAutomation/XCTest UI target | Thông thường XCTest UI tooling |
 Mức độ hỗ trợ toolchain | Rộng trên Xcode đã dùng XCTest | Kiểm Swift/Xcode/test target hỗ trợ |
 Suite/parameterization | XCTest cases/helpers | `@Suite`, arguments/traits theo API |

Chất lượng test **không tăng tự động** vì đổi framework. Nên giữ ranh giới test và deterministic dependency injection trước khi chọn syntax.

## 4. Test gate: điều khiển điểm treo thay vì đoán timing

### 4.1. Vì sao dùng `Task.sleep` gây flaky?

Giả sử test muốn “Task A đã đọc tồn kho, rồi Task B xen vào trước khi A ghi”. Nếu viết `Task { … }; try await Task.sleep(for: .milliseconds(100))`, ta chỉ **hy vọng** A đã tới đúng dòng cần kiểm. Trên CI chậm, simulator bận hoặc code vừa refactor, A có thể chưa chạy hoặc đã chạy xong; test khi xanh khi đỏ.

Thay vào đó cần một **gate/barrier do test điều khiển** có hai tín hiệu riêng:

1. `arrived` — test biết tác vụ đã đến điểm chặn.
2. `release` — test cho tác vụ đi tiếp khi đã thiết lập đúng interleaving.

### 4.2. Một gate actor dùng trong test

Mẫu dưới đây phục vụ **fixture kiểm thử**, cho phép nhiều waiters và một lần release. Không dùng nó như một primitive production-ready: nó không có timeout/cancellation-aware waiter removal, nên test **phải release** tất cả tác vụ đã chờ và có CI watchdog cho bug/hang.

```swift
import Foundation

actor TestGate {
    private var isOpen = false
    private var arrivedCount = 0
    private var blocked: [CheckedContinuation<Void, Never>] = []

    private struct ArrivalObserver {
        let required: Int
        let continuation: CheckedContinuation<Void, Never>
    }

    private var observers: [ArrivalObserver] = []

    func enter() async {
        arrivedCount += 1

        let ready = observers.filter {
            arrivedCount >= $0.required
        }
        observers.removeAll {
            arrivedCount >= $0.required
        }
        ready.forEach { $0.continuation.resume() }

        if isOpen { return }

        await withCheckedContinuation {
            (continuation: CheckedContinuation<Void, Never>) in
            blocked.append(continuation)
        }
    }

    func waitForArrivals(_ required: Int) async {
        if arrivedCount >= required { return }

        await withCheckedContinuation {
            (continuation: CheckedContinuation<Void, Never>) in
            observers.append(
                ArrivalObserver(
                    required: required,
                    continuation: continuation
                )
            )
        }
    }

    func releaseAll() {
        isOpen = true
        let pending = blocked
        blocked.removeAll()
        pending.forEach { $0.resume() }
    }
}
```

**Bất biến của fixture:** mọi continuation chỉ được `resume()` một lần; gọi `releaseAll()` nhiều lần không resume lại cùng continuation. Vì `isOpen` được thiết lập trước khi lấy danh sách, lời gọi `enter()` đến sau release sẽ đi qua ngay. Mọi mutation ở trong actor, không có mảng waiters toàn cục bị nhiều thread sửa.

**Giới hạn:** nếu test dừng trước `releaseAll()` hoặc code under test không bao giờ gọi `enter()`, test có thể treo đến timeout ngoài. Đừng tự gọi `waitForArrivals(2)` nếu chỉ một task có thể tới gate; phải chọn expected arrivals dựa trên **control flow thật**. Trong production, cancellation-aware suspend points còn cần xử lý waiter cancellation/termination và tránh continuation leak.

### 4.3. Actor reentrancy: tái hiện một lỗi chủ động

Đây là **code cố ý sai**, minh họa kiểm tra/ghi state bị chia bởi `await`:

```swift
actor BrokenStock {
    private var available = 1

    func reserve(after gate: TestGate) async -> Bool {
        guard available > 0 else { return false }

        // BUG: await cho phép actor reentrant;
        // available có thể bị thay đổi trước dòng trừ.
        await gate.enter()

        available -= 1
        return true
    }

    func remaining() -> Int { available }
}
```

Test dưới đây **minh họa rằng lỗi có thể được tái hiện ổn định**, không phải regression test mong muốn cho mã production:

```swift
import XCTest

final class BrokenActorDemonstrationTests: XCTestCase {
    func testExposesBrokenReentrantCheckThenWrite() async {
        let gate = TestGate()
        let stock = BrokenStock()

        let a = Task { await stock.reserve(after: gate) }
        let b = Task { await stock.reserve(after: gate) }

        // Chờ cả hai task đã qua guard available > 0.
        await gate.waitForArrivals(2)
        await gate.releaseAll()

        let aReserved = await a.value
        let bReserved = await b.value
        let remaining = await stock.remaining()

        XCTAssertTrue(aReserved)
        XCTAssertTrue(bReserved)
        XCTAssertEqual(remaining, -1) // Bằng chứng của BUG.
    }
}
```

Trong một test chống regression cho mã **đã sửa**, cần assert **chỉ một đặt chỗ thành công** và `remaining == 0`, không giữ test mong `-1` như behavior hợp lệ. Bài minh họa intentionally-broken này nên nằm ở tài liệu hoặc test target dành riêng để dạy race, **không** coi actor `BrokenStock` là giải pháp giao hàng.

### 4.4. Sửa: đặt điều kiện và thay đổi state trong cùng đoạn actor

```swift
actor SafeStock {
    private var available = 1

    func reserve(after gate: TestGate) async -> Bool {
        guard available > 0 else { return false }
        available -= 1 // Update reservation trước điểm suspend.

        // Await chỉ để demo external operation; state đã được reserve.
        await gate.enter()
        return true
    }

    func remaining() -> Int { available }
}
```

Regression test deterministic:

```swift
import XCTest

final class SafeActorTests: XCTestCase {
    func testOnlyOneTaskReservesLastUnit() async {
        let gate = TestGate()
        let stock = SafeStock()

        let first = Task { await stock.reserve(after: gate) }
        await gate.waitForArrivals(1)

        // Trong lúc first đang suspend, actor cho second vào;
        // second thấy available = 0 và phải bị từ chối ngay.
        let secondReserved = await stock.reserve(after: gate)

        await gate.releaseAll()
        let firstReserved = await first.value
        let count = await stock.remaining()

        XCTAssertTrue(firstReserved)
        XCTAssertFalse(secondReserved)
        XCTAssertEqual(count, 0)
    }
}
```

**Cảnh báo nghiệp vụ:** nếu thao tác sau gate là **server reservation có thể thất bại** thì “trừ tồn kho trước rồi await” chưa phải lời giải hoàn chỉnh. Bạn cần trạng thái `RESERVED → COMMITTED/RELEASED`, idempotency key, compensation và phân biệt **server commit nhưng client timeout**. Test actor invariant là lớp đầu; DB/backend integration test phải chứng minh tính đúng trong thực tế.

### 4.5. Trật tự thực thi phải do test dẫn dắt

```mermaid
sequenceDiagram
    participant T as XCTest
    participant A as Task A
    participant S as Stock actor
    participant G as TestGate
    participant B as Task B
    T->>A: start reserve
    A->>S: check state / reserve
    S->>G: enter and suspend
    G-->>T: arrivedCount reached 1
    T->>B: call reserve while A suspended
    B->>S: observe updated state
    S-->>B: reject, no stock left
    T->>G: releaseAll
    G-->>A: resume
    A-->>T: first completed
    T->>S: remaining?
    S-->>T: 0
```

Test không cần kiểm thread ID hoặc dựa trên log “Task A chắc chạy trước Task B”. Điều kiện nhận biết là **đã tới gate sau khi reserve**. Đây là cách viết test race có thể lặp và có oracle rõ.

## 5. Kiểm thử cooperative cancellation của Task

### 5.1. Gọi `cancel()` không ép task dừng tức thì

Swift cancellation là **cooperative**: `task.cancel()` đặt trạng thái canceled, còn code phải kiểm `Task.isCancelled` hoặc `try Task.checkCancellation()` ở các đoạn phù hợp. Một `await` không nhất thiết tự ném `CancellationError`; ví dụ gate dựa trên continuation ở mục 4 chỉ thoát khi test gọi `releaseAll()`.

```swift
struct CooperativeStockWork: Sendable {
    let gate: TestGate

    func perform() async throws -> String {
        try Task.checkCancellation()
        await gate.enter() // Fixture cố tình suspend.
        try Task.checkCancellation()
        return "COMMITTED"
    }
}
```

### 5.2. Test hủy khi task đang treo

```swift
import XCTest

final class TaskCancellationTests: XCTestCase {
    func testCancellationPreventsCommitAfterSuspension() async {
        let gate = TestGate()
        let work = CooperativeStockWork(gate: gate)

        let task = Task {
            try await work.perform()
        }

        await gate.waitForArrivals(1)
        task.cancel()

        // Gate không cancellation-aware: phải release để task
        // đi tới Task.checkCancellation(), tránh treo.
        await gate.releaseAll()

        let result = await task.result
        switch result {
        case .success:
            XCTFail("Task đã hủy không được báo COMMITTED")
        case .failure(let error):
            XCTAssertTrue(error is CancellationError)
        }
    }
}
```

Ở đây test không dựa vào `Task.sleep`, và đã **đợi task thực sự tới gate trước khi cancel**. Nó chứng minh worker từ chối commit **sau** điểm treo, không tự khẳng định mọi side effect trước khi cancel đã được rollback. Nếu server đã ghi nghiệp vụ trước cancel, phải có **idempotency/transaction reconciliation** chứ không “rollback bằng cancel”.

### 5.3. Hủy trước khi bắt đầu

Một task được cancel trước lúc worker kiểm trạng thái có thể throw ngay tại `Task.checkCancellation()`. Nhưng chỉ tạo task rồi gọi `cancel()` lập tức đôi khi có race: task có thể hoàn thành trước cancel. Test deterministic nên **inject một gate trước đoạn xử lý trọng yếu**, hoặc kiểm pure cancellation policy qua input giả và test riêng phần runtime khi cần. Không chấp nhận test “thỉnh thoảng pass” làm bằng chứng toàn bộ cancellation flow an toàn.

### 5.4. Test không có side effect sau cancel

Nếu nhiệm vụ lưu dữ liệu có `recorder.record("commit")` sau gate, cần test:

```text
Arrange: task running, paused at controlled gate.
Act: cancel task; release gate.
Assert:
    task outcome = CancellationError
    recorder.commitCount = 0
    temporary resources cleaned up
    UI shows cancelled/idle, not success
```

**Trường hợp phụ thuộc backend:** một HTTP request đang gửi có thể đã commit dù client cancel trước khi nhận response. Thời điểm cancel không đủ để kết luận “không có record”; cần query idempotency/operation ID từ server trước khi tạo lại request.

### 5.5. Cancellation handler và continuation

`withTaskCancellationHandler(operation:onCancel:)` hữu ích khi cần **thông báo nhanh việc cancel** cho API callback/delegate, nhưng `onCancel` có thể chạy đồng thời với operation. Không cập nhật một biến mutable từ handler và callback mà không đồng bộ; không resume cùng continuation hai lần.

Khi bridge API legacy:

```swift
protocol LegacyPhotoLoader {
    func load(
        id: String,
        completion: @escaping (Result<Data, Error>) -> Void
    )
}

func loadPhoto(
    id: String,
    using loader: any LegacyPhotoLoader
) async throws -> Data {
    try await withCheckedThrowingContinuation {
        continuation in
        loader.load(id: id) { result in
            continuation.resume(with: result)
        }
    }
}
```

Hàm trên **chỉ hợp lệ nếu loader bảo đảm callback đúng một lần**. Nó **không tự hỗ trợ cancellation**: caller cancel mà loader không gọi callback có thể treo; callback gọi hai lần có thể gây lỗi runtime do checked continuation bị resume trùng. Trong ứng dụng thật cần contract của legacy API, cancellation token và một **state machine có lock/actor bảo vệ “đã resume?”** để phối hợp cancel/callback, đồng thời test các thứ tự: callback trước cancel, cancel trước callback và callback lặp.

**Tránh** nói “`withCheckedContinuation` tự chống race”. Nó giúp phát hiện misuse như double resume, **không** tự biến một callback API không an toàn thành cancellation-safe.

### 5.6. Khi nào không nên cancel?

Một request **mới tải danh sách** có thể cancel khi user rời màn. Nhưng một operation **đã ghi outbox** cần được gửi eventual khi có mạng, không được mất chỉ vì SwiftUI view biến mất. Tách:

- **View-lifetime task**: kết quả chỉ dùng để render, có thể cancel/ignore stale response.
- **Application/repository-lifetime task**: lưu outbox/refresh token/sync quan trọng, cần owner và persistence.
- **Backend transaction**: client cancel không bảo đảm rollback.

Test phải bảo vệ **đúng lifetime contract**, tránh “mọi task bị cancel ở onDisappear là tốt” hoặc “không bao giờ cancel task” một cách cứng nhắc.

## 6. `MainActor`, ViewModel và stale response khi người dùng rời màn

### 6.1. `@MainActor` bảo vệ UI state, không tự ngăn kết quả đến muộn

ViewModel SwiftUI/Coordinator UIKit có thể bị gọi `load` hai lần, người dùng thoát màn, hoặc đổi account trong khi call API đang chờ. `@MainActor` bảo vệ quyền truy cập state theo isolation, nhưng **sau `await`, điều kiện “màn vẫn đang hiển thị/account vẫn là A” có thể đã sai**.

```swift
import Foundation

enum ProductScreenState: Equatable {
    case idle
    case loading
    case loaded(Product)
    case failed
}

@MainActor
final class ProductScreenModel {
    private let api: any ProductAPI
    private var generation = 0

    private(set) var state: ProductScreenState = .idle

    init(api: any ProductAPI) {
        self.api = api
    }

    func load(id: String) async {
        generation += 1
        let requestGeneration = generation
        state = .loading

        do {
            let item = try await api.fetchProduct(id: id)
            guard requestGeneration == generation,
                  !Task.isCancelled else {
                return
            }
            state = .loaded(item)
        } catch {
            guard requestGeneration == generation,
                  !Task.isCancelled else {
                return
            }
            state = .failed
        }
    }

    func dismiss() {
        generation += 1
        state = .idle
    }
}
```

**Tại sao cần cả generation và cancellation check?** Generation chặn response cũ khi màn khác/phiên khác đã bắt đầu ngay cả nếu underlying API **không hỗ trợ cancel**; cancellation check tránh áp kết quả từ task đã bị hủy. Trong production, user/account ID cũng phải là một phần identity, và UI owner cần giữ task handle hoặc dùng SwiftUI `.task(id:)` theo lifecycle phù hợp.

### 6.2. Fake API treo có thể điều khiển

```swift
actor GatedProductAPI: ProductAPI {
    private let gate: TestGate
    private var requests = 0

    init(gate: TestGate) {
        self.gate = gate
    }

    func fetchProduct(id: String) async throws -> Product {
        requests += 1
        await gate.enter()
        return Product(id: id, title: "Hàng đã tải")
    }

    func requestCount() -> Int { requests }
}
```

### 6.3. Test response sau dismiss không “hồi sinh” màn cũ

```swift
import XCTest

final class ProductScreenModelTests: XCTestCase {
    func testDismissRejectsLateResponse() async {
        let gate = TestGate()
        let api = GatedProductAPI(gate: gate)
        let model = await MainActor.run {
            ProductScreenModel(api: api)
        }

        let loading = Task {
            await model.load(id: "P-9")
        }
        await gate.waitForArrivals(1)

        await model.dismiss() // Tăng generation khi request còn treo.
        await gate.releaseAll()
        await loading.value

        let state = await model.state
        XCTAssertEqual(state, .idle)
    }
}
```

**Chứng minh:** kết quả async đã về nhưng không được đổi state từ `idle` thành `loaded(P-9)`. **Chưa chứng minh:** logout account A rồi login B an toàn ở repository/DB/backend. Bài test auth cần thêm **account/session generation fencing** và integration security test; một `ProductScreenModel` không đủ bảo vệ toàn ứng dụng.

### 6.4. Test hai request về sai thứ tự

```text
T0: user searches "A" -> requestGeneration = 1
T1: user searches "B" -> requestGeneration = 2
T2: response B arrives -> UI shows B
T3: response A arrives late -> must NOT show A
```

Để làm test ổn định, injected fake phải có **hai cổng hoàn tất riêng A/B**, và test chỉ release B trước A sau khi biết **cả hai request đã được khởi tạo**. Không dùng thứ tự `Task.sleep` để “tình cờ” nhận B trước A. Có thể đặt test hooks trên fake API (`resume(id:)`, `waitUntilRequested(id:)`) hoặc sử dụng recorder actor để biết trạng thái.

### 6.5. `.task(id:)`, `Task { }` và test ownership

SwiftUI `.task(id:)` được framework quản lý theo lifetime/identity của view; task có thể được cancel khi view biến mất hoặc ID thay đổi. Nhưng callback được gọi qua **unstructured `Task { }` tạo sâu trong repository** không mặc định thuộc cùng structured cancellation tree. Test cần assert:

- View-specific load bị invalidated/canceled khi user rời màn.
- Application-level sync không bị mất chỉ vì view bị destroy.
- Kết quả từ user A không ghi state của B sau account switch.
- Không có task bị giữ sống vô hạn do closure retain cycle/delegate.
- MainActor chỉ nhận state update hợp lệ, không block bởi CPU-heavy synchronous work.

Không kiểm “UI ở MainActor” bằng so sánh thread IDs trong mọi chỗ: actor isolation là contract ngôn ngữ; test quan tâm **state/ordering** và strict concurrency compile checks, dùng Main Thread Checker/Concurrency Sanitizer/Thread Sanitizer khi phù hợp để bổ sung.

## 7. Single-flight: nhiều caller nhưng một request thực

### 7.1. Bài toán tải dữ liệu trùng

Hai màn đồng thời gọi `repository.load("P-9")`. Nếu yêu cầu sản phẩm là **tối đa một request đang chạy cho mỗi key**, actor cache có thể lưu một shared task để cả hai cùng await:

```text
Caller A -> ProductLoader.load(P-9) -> creates Task T1
Caller B -> ProductLoader.load(P-9) -> joins T1
HTTP requests = 1
Both callers eventually receive Product(P-9)
```

Đừng để mỗi caller có `defer { inflight[id] = nil }` vì follower có thể xóa task của owner khác khi đang chờ, làm một request mới xuất hiện. Chỉ owner của inflight entry được cleanup **đúng entry identity**, có xử lý lỗi/cancellation.

### 7.2. Một single-flight actor tối giản

```swift
import Foundation

actor ProductLoader {
    private struct Flight {
        let ticket: UUID
        let task: Task<Product, Error>
    }

    private let api: any ProductAPI
    private var inflight: [String: Flight] = [:]

    init(api: any ProductAPI) {
        self.api = api
    }

    func load(id: String) async throws -> Product {
        if let existing = inflight[id] {
            // Follower không sở hữu quyền xóa entry.
            return try await existing.task.value
        }

        let ticket = UUID()
        let api = self.api
        let task = Task {
            try await api.fetchProduct(id: id)
        }
        inflight[id] = Flight(ticket: ticket, task: task)

        do {
            let value = try await task.value
            if inflight[id]?.ticket == ticket {
                inflight.removeValue(forKey: id)
            }
            return value
        } catch {
            if inflight[id]?.ticket == ticket {
                inflight.removeValue(forKey: id)
            }
            throw error
        }
    }
}
```

Vì `Task { }` là unstructured task, **cancellation của một caller không tự cancel shared request**. Đó có thể là chủ đích tốt (nhiều màn cùng cần kết quả) nhưng phải có **policy**: bao nhiêu subscribers, hủy khi không còn ai, timeout, error caching, side effects và cleanup khi app logout. Ví dụ chỉ kiểm **dedup inflight**, chưa giải quyết cancellation propagation và cache sau khi hoàn thành.

### 7.3. Đảm bảo test single-flight không phụ thuộc may rủi

Một test đúng phải bảo đảm:

1. A đã tạo shared task và fake API đã treo.
2. B **đã join shared entry** trước khi test release fake API.
3. Sau release, A và B cùng nhận product.
4. Fake API đếm **đúng một lần gọi**.

Nếu chỉ viết `let a=Task…; let b=Task…; gate.releaseAll()` ngay, B có thể **bắt đầu sau khi A đã hoàn thành**, tạo request thứ hai, làm test flaky dù single-flight đúng. Để đồng bộ bước 2, có thể inject **test-only join observer/hook** sau khi actor lấy được `inflight[id]` hoặc dựng request coordinator có diagnostics actor-safely; không thêm `Task.sleep` để đoán B đã join. API production nên giữ hook quan sát tối thiểu và không làm tăng nguy cơ race.

### 7.4. Đơn vị test và integration cần tách

| Mục tiêu | Test phù hợp | Oracle |
|---|---|---|
 Same key during inflight joins | Actor unit với gated fake + join observer | One API invocation, both results |
 Different keys independent | Actor unit | Two API invocations |
 Underlying error propagates to all | Actor unit | Both see typed error, entry cleaned |
 Caller cancel while follower remains | Actor unit + cancellation policy | Follower still completes if policy requires |
 App logout A while B uses same ID | Account-scoped integration | No cross-account inflight cache reuse |
 URLSession malformed response/retry | Network integration | Correct error, no silent success |
 App relaunch after process death | Integration/device | Persistent state/recovery |

**Không dùng `id` của product đơn độc làm inflight key** nếu data phụ thuộc account/tenant/locale: key cần đủ request context để tránh A/B dùng chung response nhạy cảm.

## 8. Task groups và `async let`: kiểm concurrency có cấu trúc

### 8.1. `async let` cho số tác vụ cố định

```swift
func loadPair(
    api: any ProductAPI
) async throws -> (Product, Product) {
    async let first = api.fetchProduct(id: "P-1")
    async let second = api.fetchProduct(id: "P-2")

    return try await (first, second)
}
```

`async let` tạo **structured child tasks** nằm trong phạm vi lexical, cần được await hoặc được xử lý khi scope kết thúc. Đừng tự kết luận `P-1` luôn hoàn tất trước `P-2`: thứ tự task được scheduling là nondeterministic. Test chỉ nên assert **cả hai giá trị và mỗi ID được gửi đúng**, không dùng thời điểm hoàn tất trừ khi đó là yêu cầu nghiệp vụ.

### 8.2. Task group với số ID động

```swift
func loadMany(
    ids: [String],
    api: any ProductAPI
) async throws -> [Product] {
    try await withThrowingTaskGroup(of: Product.self) {
        group in
        for id in ids {
            group.addTask {
                try await api.fetchProduct(id: id)
            }
        }

        var products: [Product] = []
        for try await product in group {
            products.append(product)
        }
        return products.sorted { $0.id < $1.id }
    }
}
```

Nhóm con **không bảo đảm thứ tự kết quả** theo input IDs. Hàm chủ động sort theo `id` để cung cấp contract ổn định; nếu muốn giữ thứ tự người dùng nhập, gắn `index` với từng child và sort theo index, không sort theo product ID.

### 8.3. XCTest với task group

```swift
import XCTest

struct EchoProductAPI: ProductAPI {
    func fetchProduct(id: String) async throws -> Product {
        Product(id: id, title: "Sản phẩm \(id)")
    }
}

final class TaskGroupTests: XCTestCase {
    func testLoadingManyProducesStableSortedResult() async throws {
        let items = try await loadMany(
            ids: ["P-3", "P-1", "P-2"],
            api: EchoProductAPI()
        )
        XCTAssertEqual(
            items.map(\.id),
            ["P-1", "P-2", "P-3"]
        )
    }
}
```

Nếu test muốn kiểm **thực sự chạy đồng thời** (thay vì chỉ kết quả), dùng gate đếm các calls **đã tới trước khi release**: với ba IDs và không giới hạn concurrency, `waitForArrivals(3)` rồi release; nhưng phải bảo đảm API under test thật sự cho phép ba children tiến đến gate, nếu không test sẽ deadlock và tiết lộ một thiết kế tuần tự hoặc giới hạn concurrency trái kỳ vọng.

### 8.4. Test lỗi/hủy child tasks

Một child throw trong `withThrowingTaskGroup` khiến iteration có thể throw. Các child còn lại được xử lý theo **structured task group scope**, task group không trả ra ngoài khi children chưa hoàn tất; cancellation vẫn cooperative. Test cần bảo đảm:

- Lỗi quan trọng được propagate hoặc được aggregate theo contract.
- Children đang chạy được thông báo cancel khi scope/hàm bị hủy hoặc logic gọi `cancelAll()`.
- Mỗi child **quan sát cancellation** ở điểm phù hợp; đừng giả mọi `await` tự throw ngay.
- Resources và intermediate buffers được giải phóng; không tiếp tục ghi kết quả vào UI sau khi caller đã hủy.
- Nếu kết quả có thứ tự business, cần normalize/sort trước assertion; không lấy scheduling order làm output contract.

Một task không phản hồi cancellation có thể **giữ scope chờ lâu**; do đó test fail timeout là tín hiệu cần điều tra, không phải lý do tăng timeout vô hạn.

### 8.5. Testing `Task.detached` và task-local context

`Task.detached` không kế thừa actor isolation/task-local values giống `Task { }` được tạo trong context phù hợp. Nếu dùng task-local account/trace ID, test phải xác nhận detached work **được truyền context tường minh** cần thiết, không vô tình gửi request của account rỗng/sai. Không dùng `Task.detached` làm “fix” compiler error `MainActor isolation`; có thể gây data race và lost identity. Trong ứng dụng, ưu tiên structured concurrency/có owner trừ khi thực sự cần lifetime độc lập.

## 9. `AsyncSequence` và `AsyncStream`: kiểm luồng nhiều sự kiện

### 9.1. Kiểm một stream kết thúc đúng

Các nguồn dữ liệu có thể phát nhiều giá trị: trạng thái tải ảnh, sự kiện từ actor, tiến độ đồng bộ hoặc callback kết nối. Với `AsyncStream`, một consumer dùng `for await` để nhận các phần tử cho tới khi stream kết thúc (hoặc task bị hủy).

```swift
import XCTest

final class AsyncStreamTests: XCTestCase {
    func testReceivesBufferedValuesInOrderAndFinishes() async {
        let (stream, producer) = AsyncStream.makeStream(
            of: Int.self
        )

        let collection = Task { () -> [Int] in
            var values: [Int] = []
            for await value in stream {
                values.append(value)
            }
            return values
        }

        producer.yield(1)
        producer.yield(2)
        producer.yield(3)
        producer.finish()

        let result = await collection.value
        XCTAssertEqual(result, [1, 2, 3])
    }
}
```

Với **một producer** và buffering mặc định, thứ tự yield như trên là contract phù hợp. Với **nhiều producers concurrent**, thứ tự giữa các producer không được mặc định là deterministic; test cần assert **tập sự kiện / version reducer**, hoặc điều khiển thứ tự bằng gate nếu app contract đòi ordering.

### 9.2. Kiểm buffering/backpressure theo policy

`AsyncStream.BufferingPolicy` có thể giới hạn số phần tử được giữ khi consumer chưa đọc. Ví dụ minh họa có **5 sự kiện yield trước lúc consumer bắt đầu**, dùng `.bufferingNewest(2)`:

```swift
import XCTest

final class StreamBufferPolicyTests: XCTestCase {
    func testKeepsOnlyTwoMostRecentBufferedValues() async {
        let (stream, producer) = AsyncStream.makeStream(
            of: Int.self,
            bufferingPolicy: .bufferingNewest(2)
        )

        // Chưa có consumer: chỉ hai phần tử mới nhất được giữ.
        for value in 1...5 {
            producer.yield(value)
        }
        producer.finish()

        var values: [Int] = []
        for await value in stream {
            values.append(value)
        }

        XCTAssertEqual(values, [4, 5])
    }
}
```

**Tính đúng phụ thuộc loại dữ liệu:** progress 10%, 20%, 30%, 40%, 50% có thể chỉ cần giá trị mới nhất (coalescing). Nhưng **năm giao dịch thanh toán độc lập hoặc năm lệnh ghi tồn kho** không được bỏ ba sự kiện cũ chỉ vì buffer size=2; phải có persisted queue/server log và ack. Đây là **quyết định data-loss semantics**, không chỉ tối ưu hiệu năng.

### 9.3. Kết thúc stream và cleanup

Một stream không `finish()` khi producer đã dừng có thể khiến consumer chờ mãi. Test cần kiểm:

- Có kết thúc stream khi hết sự kiện?
- Khi caller cancel, producer có ngừng phát và cleanup nguồn delegate/timer?
- `onTermination` có được gọi đúng contract?
- Buffers có giới hạn thích hợp và có chính sách đối với sự kiện bị bỏ?
- Khi một account logout, stream của A có bị lẫn event vào stream B?

Một stream tạo từ callback có thể dùng `onTermination` để hủy delegate subscription. Đừng cập nhật mutable counters của XCTest từ callback termination khác actor mà không đồng bộ. Dùng actor recorder hoặc XCTest expectations nếu chỉ cần xác nhận callback.

### 9.4. Test stream không được nhầm với “giữ lịch sử nghiệp vụ”

`AsyncStream` là primitive in-memory và có buffering; nó **không tự persistence** sự kiện qua app kill và **không phải durable outbox**. Nếu event là thay đổi tài khoản, quyền mua hàng, ghi đơn hàng hoặc thông báo quan trọng, nguồn chuẩn nên là DB/server. Test stream ở unit chỉ chứng minh **cách consumer nhận**, cần integration test cho durability, dedup và account isolation.

## 10. Kiểm thời gian, retry và timeout với clock được inject

### 10.1. Tại sao test thời gian thật rất tốn và dễ sai?

Một retry policy “thử lại sau 30 giây” không cần chờ thật 30 giây trong unit test. Nếu dùng wall clock và `Task.sleep`, unit tests sẽ chậm, dễ lỗi trong CI và không thể kiểm chính xác ranh giới **trước/bằng/sau deadline**.

Nên tách **quy tắc tính deadline** và **cơ chế sleep/scheduling**:

```swift
import Foundation

struct RetryRule: Sendable {
    let delay: TimeInterval

    func dueAt(from failedAt: Date) -> Date {
        failedAt.addingTimeInterval(delay)
    }

    func mayRetry(now: Date, deadline: Date) -> Bool {
        now >= deadline
    }
}
```

### 10.2. Unit test dùng thời gian cố định

```swift
import XCTest

final class RetryRuleTests: XCTestCase {
    func testBeforeAtAfterDeadline() {
        let rule = RetryRule(delay: 30)
        let failedAt = Date(timeIntervalSince1970: 2_000_000_000)
        let deadline = rule.dueAt(from: failedAt)

        XCTAssertFalse(
            rule.mayRetry(
                now: deadline.addingTimeInterval(-0.001),
                deadline: deadline
            )
        )
        XCTAssertTrue(rule.mayRetry(now: deadline, deadline: deadline))
        XCTAssertTrue(
            rule.mayRetry(
                now: deadline.addingTimeInterval(1),
                deadline: deadline
            )
        )
    }
}
```

Test này **không cần async** vì quy tắc thời gian là pure function. Một test `async` không có `await` và không cần concurrency chỉ làm suite phức tạp hơn.

### 10.3. Inject Sleeper/Clock cho retry loop

Ở tầng adapter:

```swift
protocol RetrySleeper: Sendable {
    func sleepBeforeRetry() async throws
}

struct GateSleeper: RetrySleeper {
    let gate: TestGate

    func sleepBeforeRetry() async throws {
        await gate.enter()
        try Task.checkCancellation()
    }
}

struct RealRetrySleeper: RetrySleeper {
    func sleepBeforeRetry() async throws {
        try await Task.sleep(for: .seconds(30))
    }
}
```

Mẫu `GateSleeper` chỉ phục vụ test, không mô phỏng tốc độ 30 giây thật; nó cho phép “đi tới điểm chờ, gọi cancel, rồi release” một cách deterministic. `Task.sleep(for:)` có thể ném do cancellation, nên code production phải giữ nguyên phân biệt `CancellationError` với lỗi HTTP timeout và không retry vô hạn khi user đã hủy.

Nếu cần kiểm điều khiển thời gian cho **toàn bộ state machine async** (delay, debounce, throttle), có thể dùng một virtual clock/test scheduler **được inject** tương thích với Swift Clock API và toolchain. Một số thư viện cộng đồng cung cấp `TestClock`; **đừng giả Swift standard library luôn có một test clock cùng tên**. Dù dùng công cụ nào, tránh expose clock mock không đồng bộ giữa các tasks.

### 10.4. Test timeout đúng nghĩa

Phân biệt:

- **Product timeout:** một request quá thời hạn theo nghiệp vụ, cần trả lỗi/đánh dấu retry.
- **Test timeout/watchdog:** test runner thoát khi code bị hang.

Không dùng test watchdog thay product timeout. Kiểm product timeout bằng injected clock/gate hoặc một test integration có server giữ request theo kịch bản xác định; kiểm test timeout như bảo hiểm chống mã lỗi treo CI.

### 10.5. Cẩn thận khi tự cài timeout bằng task group

Một pattern phổ biến là race `operation` với `Task.sleep(timeout)` trong throwing task group. Nhưng **group scope phải chờ structured children kết thúc**; nếu operation không cooperative cancellation hoặc mắc kẹt trong non-cancellable continuation, timeout child throw không tự giúp scope trả về ngay. Vì vậy test phải bao gồm **uncooperative child** để phát hiện thiết kế timeout sai, và production phải có cancellation-aware network adapter/legacy bridge. Không trình bày “task group timeout luôn dừng mọi công việc tức thì” như contract của Swift.

## 11. URLSession async và test ranh giới mạng

### 11.1. Tách logic khỏi URLSession để có unit tests nhanh

Một API client thật có thể dùng:

```swift
import Foundation

struct URLSessionProductAPI: ProductAPI {
    let session: URLSession
    let baseURL: URL

    func fetchProduct(id: String) async throws -> Product {
        let url = baseURL
            .appendingPathComponent("products")
            .appendingPathComponent(id)

        let (data, response) = try await session.data(from: url)
        guard let http = response as? HTTPURLResponse else {
            throw URLError(.badServerResponse)
        }
        guard (200...299).contains(http.statusCode) else {
            throw URLError(.badServerResponse)
        }
        return try JSONDecoder().decode(Product.self, from: data)
    }
}
```

Đoạn code dùng `Product: Codable, Sendable, Equatable` đã định nghĩa đầu bài. Trong app thực tế cần typed HTTP error mapping (401, 403, 409, 429, 500), authentication, URL building/percent encoding, cancellation, header và logging redaction; đây là **adapter tối giản**. `URLSession` async function có behavior cancellation, nhưng test của adapter phải kiểm **không nuốt cancellation thành lỗi retryable** theo contract của ứng dụng.

### 11.2. Không gọi API production trong unit tests

- **Unit:** inject `ProductAPI` fake để kiểm ViewModel/reducer/backoff/cancellation.
- **Network integration:** dùng `URLProtocol` stub hoặc local test server để kiểm URL/HTTP status/JSON decoding và cancellation contract.
- **Staging end-to-end:** chạy một số luồng app→backend với test account/tenant cô lập; không phụ thuộc đây như một điều kiện để mọi pure unit test xanh.

Tránh fixture backend Production hoặc token người thật trong CI. URLSession background configurations, redirects, TLS/ATS và file transfer có đặc thù riêng; một `URLProtocol` stub đơn giản **không chứng minh tất cả**.

### 11.3. HTTP 401, 409 và 503 khác nhau

| Response / điều kiện | Behavior cần kiểm |
|---|---|
| 200 + JSON hợp lệ | Decode và trả `Product` |
| 200 + JSON sai schema | Throw `DecodingError`/typed mapping, không tự trả default product |
| 401 | Refresh token theo policy, single-flight, không dùng session đã logout |
| 403 | Không retry vô hạn/không tiết lộ resource trái quyền |
| 409 | Xử lý conflict/version theo contract, không overwrite |
| 429 | Backoff theo policy, quota/rate limit |
| 503/timeouts | Retry bounded/idempotent, giữ operation ID |
| Cancellation | Không tự biến thành HTTP 503 rồi retry |

**Một race dễ bỏ sót:** hai screens nhận HTTP 401 cùng lúc, đều tạo token-refresh riêng; một token cũ trả về muộn lại ghi đè token mới. Test cần có **actor single-flight** hoặc refresh coordinator với gate, và session fencing để không cập nhật credentials của account B bằng refresh của A.

### 11.4. Network stub không chứng minh server-side side effect

```text
POST /forms with idempotency key OP-42
First attempt: backend commits, response is dropped
Second attempt: same OP-42, server returns accepted result

Client test oracle:
    retry keeps operationId = OP-42
    result is not shown twice

Server integration oracle:
    exactly one logical form committed
```

Một actor/unit test cho retry và một URLProtocol mock không đủ chứng minh **server unique index/transaction**. Cần integration với backend/database thật cô lập và một số E2E có fault injection để thử mất ACK. Không assert HTTP request count bằng 1 nếu policy yêu cầu retry; assert **một logical operation**.

## 12. Actor, dữ liệu lưu bền vững và offline-first

### 12.1. Actor không thay DB

Trong ứng dụng kiểm kê, actor có thể quản lý **inflight requests, cache, concurrency coordination**, nhưng actor sống trong process. Nếu app bị OS kill:

- Actor state mất.
- Unstructured tasks chưa hoàn tất không tự khôi phục.
- Continuations/AsyncStreams in-memory không lưu lịch sử.
- DB, outbox, server records mới là nguồn để phục hồi.

Do đó test actor unit cần đi cùng integration test **SQLite/Core Data/SwiftData** và một số device tests **process death → relaunch → eventual sync**.

### 12.2. Kiểm transaction qua điểm treo

Đây là một ví dụ **cố ý sai**:

```swift
actor BrokenFormCoordinator {
    private var localFormCount = 0
    let api: any ProductAPI

    init(api: any ProductAPI) {
        self.api = api
    }

    func createFormWithLookup() async throws {
        let before = localFormCount
        _ = try await api.fetchProduct(id: "P-9")
        // BUG: 'before' có thể stale do actor reentrancy.
        localFormCount = before + 1
    }

    func count() -> Int { localFormCount }
}
```

Hai calls có thể cùng đọc `before=0`, suspend rồi ghi `localFormCount=1`, gây **lost update**. Test gate chủ động chặn cả hai ở `api.fetchProduct` rồi release, assert count cuối **chỉ 1 dù có hai calls** để **phơi lỗi**; sau khi sửa, assert 2. Cách sửa có thể là **update state không xuyên `await`**, sử dụng operation ID/actor commit phase, hoặc thực hiện transaction ở DB và sau `await` revalidate phiên bản/state.

### 12.3. Testing session account isolation

```text
Account A/G11:
    starts request GET /forms/F-19
    request suspended at fake API

User logs out; B/G12 logs in.
Old A request completes with private data F-19.

Required:
    A response cannot become B UI state.
    A response cannot be inserted into B cache namespace.
    B cannot open F-19 through deep link without authorization.
```

Test ở ba tầng:

1. **Unit:** MainActor generation/session reducer bỏ response A cũ.
2. **Integration:** repository/DB dùng account-scoped keys, query theo B không trả dữ liệu A.
3. **Device/E2E:** back stack/deep link sau logout/login không làm lộ nội dung A; backend trả authorization đúng.

Không coi một unit test `guard generation == current` là giải pháp đầy đủ cho việc lộ dữ liệu.

### 12.4. Actor cancellation và outbox không được đồng nhất

Nếu user bấm “Lưu offline” và transaction local đã commit:

```text
DB transaction:
    form = PENDING_SYNC
    outbox OP-42 = ENQUEUED

Task cancelled because view disappears.
```

**Không xóa OP-42** chỉ vì view task cancel: theo contract offline-first, nó phải được gửi eventual qua app-level sync khi có mạng. Test:

- Local DB có OP-42 sau transaction (integration).
- App relaunch vẫn query OP-42 được.
- Worker retry giữ cùng operation ID và account scope.
- Backend idempotent commit đúng một logical form.
- Cancellation view không tạo side effect sai hoặc làm mất nháp.

### 12.5. Actor với callback/delegate cần test memory và cleanup

Khi một camera/location/background adapter chuyển delegate callbacks thành AsyncStream/continuation:

- Test **có callback một lần** và **callback đến sau cancel**.
- Test `finish`/termination khi view đóng.
- Test không giữ resource lâu hơn lifecycle được phép.
- Test không tạo hai streams phát trùng sau mỗi lần view appear.
- Test không resume continuation hai lần.
- Test API permission denied/restricted và resume sau Settings thay đổi nếu app dùng.

Pure actor test mô phỏng logic, còn camera/permission/background OS cần **device integration/UI tests** theo rủi ro; không viết “mock camera permission pass nên app đã test được camera thật”.

## 13. Chọn loại test, mức chạy CI và cách đo chất lượng

### 13.1. Risk-to-test matrix cho Swift Concurrency

| Failure mode | Unit actor/Task | Integration | UI/device/E2E |
|---|---|---|---|
| Reentrancy làm stock âm | TestGate + two concurrent calls | DB transaction/inventory | E2E reserve last item khi critical |
| Cancel nhưng vẫn update UI | MainActor generation/cancel | API adapter cancellation | SwiftUI navigation/disappear |
| Hai màn cùng gọi API | Single-flight actor + join observer | HTTP request recorder | Không cần E2E mọi key |
| Refresh token trùng | Actor task dedup, session fencing | Auth API + 401/refresh | Login account switch |
| AsyncStream mất events | Buffered policy & termination | Persistent event store | Background relaunch |
| Task group child throw | Typed error/cancel child | Adapter cleanup | Chọn một journey nếu tác động dữ liệu |
| Server commit, client mất ACK | Retry ID logic | Server unique DB | Offline→reconnect E2E |
| File upload bị cancel | Worker cancellation | URLSession/background adapter | Device transfer + relaunch |
| DB migration async | Mapping/reducer | Persistent migration fixture | Upgrade-from-old-build |
| Actor account leakage | Per-account cache key | Repository DB/auth | A logout→B login E2E |

Không phải mỗi failure mode đều cần **cả ba cột**; một test nhỏ có oracle rõ đôi khi đủ. Với privacy/data loss/payment, thường cần **nhiều lớp độc lập**. Tránh đặt quota cố định “x% unit/y% UI” rồi bỏ qua ranh giới dữ liệu quan trọng.

### 13.2. CI test lanes gợi ý

| Giai đoạn | Ưu tiên | Tính chất |
|---|---|---|
| Local/PR | Pure async XCTest/Swift Testing, actor deterministic gates, domain cancellation, compiler strict concurrency | Nhanh, deterministic, always-run core |
| Merge | Network/DB integration, URLProtocol, concurrency stress có kiểm soát | Bắt contract boundary |
| Nightly | Device/simulator UI, background, multiple account, targeted randomized scheduling tests | Bao phủ OS và variation |
| Pre-release | Real iPhone/iPad, migration from released build, camera/push/billing sandbox, auth account switch | Gate theo rủi ro |
| Production | Crash/hang/failed sync metrics, audit alerts, canary/rollback | Phát hiện lỗ hổng ngoài test lab |

Không dùng random stress tests làm **bằng chứng duy nhất** cho một race: chúng hữu ích để phát hiện trường hợp mới, nhưng **test deterministic có gate** mới nên là guard sau khi root cause được hiểu.

### 13.3. XCTest test isolation và concurrent execution

- Mỗi test tạo **mới** actor/fake/gate; không dùng global singleton mutable state.
- Không để tasks từ test trước tiếp tục chạy và ghi vào fixtures của test sau.
- Await task completion, close stream, release gate trong cleanup.
- Có timeout/watchdog cho test có nguy cơ hang; không mở rộng timeout vô hạn.
- Nếu suite chạy song song, test accounts/DB/files có namespace riêng.
- Swift strict concurrency warnings nên được kiểm trong build; không bỏ qua actor isolation bằng `@unchecked Sendable` tùy tiện.

### 13.4. Cách diễn giải một test flaky

Một test reentrancy **thỉnh thoảng âm kho** có thể là **product bug thật**, không phải “CI không ổn”. Không `rerun pass` rồi bỏ qua. Ngược lại, test dùng `Task.sleep(50ms)` chỉ để đoán thứ tự có thể là **test design flaw**. Phân loại theo failure trace và reproduction; sửa test để tạo điểm treo deterministically, không chỉ thêm giây chờ.

### 13.5. Thước đo phù hợp

| Chỉ số | Cách hiểu |
|---|---|
 Initial red executions / all executions | Tín hiệu thô, gồm product và environment issues |
 Confirmed race regressions | Số lỗi thật trong concurrency logic; cần root cause và test guard |
 Test runtime p50/p95 | Chi phí hồi đáp CI; tránh chỉ nhìn lần chạy nhanh nhất |
 Critical actor invariant coverage | Những bất biến actor/race nào có test có chủ đích |
 Async cancellation path coverage | Cancel trước/sau await, bên ngoài/giữa side effects |
 Resource leak/open task findings | Task/stream/continuation chưa cleanup |
 End-to-end duplicate/unauthorized incidents | Số lỗi nghiệp vụ dù unit tests xanh |

Code coverage cao không chứng minh actor không reentrant sai. Ví dụ hai nhánh if đã được chạy nhưng chưa từng được **xen kẽ** đúng thứ tự để lộ lost update. Cần coi **interleaving coverage và invariant evidence** là một khái niệm khác line coverage.

## 14. Ma trận 100 tình huống kiểm thử async-await, actor và Task

Các test IDs `ASY-001` đến `ASY-100` mô tả **mục tiêu kiểm và oracle**, không phải 100 bài UI automation hay 100 dòng test luôn phải chạy đồng thời. Một case có thể triển khai bởi nhiều assertions; chỉ tính test đã bao phủ khi có **môi trường, data fixture, expected outcome, test evidence**.

### 14.1. Async methods, typed errors và XCTest

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-001 | Fake ProductAPI trả P-9 | `await load()` cho đúng Product; XCTest unit |
| ASY-002 | Fake trả typed `CatalogError.unavailable` | Test catch đúng loại lỗi, không pass với mọi Error |
| ASY-003 | Fake trả một product khác request ID | Recorder phát hiện request parameter sai |
| ASY-004 | Async function throw trước khi await | XCTest ghi fail/throw rõ, không treo |
| ASY-005 | Async function return ngay | Không cần expectation/sleep; unit |
| ASY-006 | Legacy completion gọi một lần | XCTest expectation fulfill đúng, timeout bounded |
| ASY-007 | Legacy callback không bao giờ gọi | Test watchdog/expectation báo timeout, không hang CI vô hạn |
| ASY-008 | Callback hai lần trái contract | Test phát hiện overfulfill/double-result |
| ASY-009 | XCTest actor method cần await trong assert | Lấy value trước, assert ngoài autoclosure |
| ASY-010 | Test method chỉ kiểm pure logic | Dùng sync test, không gắn async thừa |

### 14.2. Swift Testing và continuations

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-011 | Swift Testing `@Test async throws` load product | `#expect` nhận đúng giá trị |
| ASY-012 | Dữ liệu nil cần unwrap để test tiếp | `#require`/throw có thông tin |
| ASY-013 | Hai callback trong scope `confirmation` | Exact expectedCount 2 |
| ASY-014 | Một callback đến sau scope confirmation | Không giả confirmation tự đợi; dùng async bridge hoặc XCTest |
| ASY-015 | Legacy continuation resume .success một lần | Async caller nhận Data đúng |
| ASY-016 | Legacy callback ném lỗi | `withCheckedThrowingContinuation` propagate error |
| ASY-017 | Legacy callback được gọi hai lần | Detect contract violation; không resume hai lần trong production |
| ASY-018 | Cancel trước khi legacy callback đến | Bridge cleanup/resume một lần và cancel underlying work |
| ASY-019 | Cancel và callback đồng thời | State machine xử lý race, một terminal result |
| ASY-020 | Legacy API không gọi callback | Timeout/cancellation recovery, không leak forever |

### 14.3. Actor isolation và reentrancy

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-021 | Hai tasks cùng reserve unit cuối | Chỉ một thành công, available không âm |
| ASY-022 | Broken actor check → await → write | TestGate tái hiện lỗi logic race deterministically |
| ASY-023 | Safe actor reserve trước await | Available vẫn 0, không double-reserve |
| ASY-024 | Ba requests cùng đọc available=2 trước await | Broken implementation có thể thành -1 |
| ASY-025 | 100 concurrent increments actor không await giữa read/write | Count đúng 100 |
| ASY-026 | Read state rồi await, actor state bị đổi | Revalidate state/version sau await |
| ASY-027 | Actor cache hai keys độc lập | Không dùng entry key A cho B |
| ASY-028 | Actor state khi một child throw | Không để invariant nửa chừng |
| ASY-029 | Actor receives callback duplicate | Business side effect idempotent |
| ASY-030 | Actor method bị cancel sau await | Không commit khi policy yêu cầu abort |
| ASY-031 | Actor transaction đã commit trước cancel | Không giả rollback; reconcile |
| ASY-032 | Actor mutable property truy cập ngoài isolation | Strict concurrency compile diagnostics |
| ASY-033 | Shared fixture mutable không `Sendable` | Type checking phát hiện hoặc actor isolate |
| ASY-034 | TestGate đủ 2 arrivals rồi release | Test cưỡng bức interleaving đúng |
| ASY-035 | Gate release hai lần | Không resume continuation hai lần |

### 14.4. Task cancellation và ownership

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-036 | Task cancel trước điểm commit | Sau checkCancellation throw, không commit |
| ASY-037 | Task cancel trong gate | Release gate rồi quan sát CancellationError |
| ASY-038 | Task không check canceled sau await | Test phát hiện side effect bị ghi |
| ASY-039 | `Task.sleep` bị cancel | Canceled result không bị map thành HTTP 503 |
| ASY-040 | `Task.cancel()` gọi hai lần | Idempotent cancellation path |
| ASY-041 | Task đã hoàn tất rồi mới cancel | Kết quả trước đó không tự rollback |
| ASY-042 | View disappears khi load chỉ để render | Cancel/ignore stale response |
| ASY-043 | View disappears sau local outbox commit | Durable outbox vẫn tồn tại |
| ASY-044 | Unstructured Task bị bỏ handle | Ownership/cleanup test phát hiện leak |
| ASY-045 | Detached task thiếu explicit account | Session context phải được truyền rõ |
| ASY-046 | Task group có child lỗi | Typed error propagate theo contract |
| ASY-047 | Task group cancelAll nhưng child không kiểm canceled | Test timeout chỉ ra uncooperative child |
| ASY-048 | Task group scope kết thúc | Không còn child chạy ngoài scope |
| ASY-049 | TaskLocal trace ID trong Task thường | Context kế thừa theo semantics đã chọn |
| ASY-050 | TaskLocal không tự xuất hiện trong detached task | Explicit context injection hoặc deny |

### 14.5. `MainActor` và stale responses

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-051 | Load P-9 rồi dismiss khi API treo | Response đến muộn không hồi sinh screen |
| ASY-052 | Search A rồi B, B về trước A | UI cuối là B, không bị A rollback |
| ASY-053 | Search A/B/C, completion C/B/A | UI cuối là C, hai kết quả cũ ignored |
| ASY-054 | Logout A/G11, login B/G12, A response tới | B không thấy product/PII của A |
| ASY-055 | MainActor state set từ nonisolated code | Code phải hop đúng actor |
| ASY-056 | `Task { }` chạy trong MainActor context | Không giả CPU-heavy work tự background |
| ASY-057 | Dismiss rồi reappear screen | Không dùng stale generation trước |
| ASY-058 | SwiftUI `.task(id:)` ID đổi | Old task canceled/ignored theo contract |
| ASY-059 | Loading error của request A tới khi request B active | Không overwrite state B bằng error A |
| ASY-060 | Canceled render request vs app-level sync | Chỉ render bị hủy, outbox còn |

### 14.6. Single-flight, task groups và data races

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-061 | Hai callers cùng key join một inflight task | One API call, both results |
| ASY-062 | Caller B join trước khi fake release | Có join observer/barrier, không sleep đoán |
| ASY-063 | Hai keys khác nhau | Two API calls, cache riêng |
| ASY-064 | Một inflight API throw | All waiters thấy typed error; cleanup |
| ASY-065 | New request sau khi inflight hoàn tất | Tạo task mới theo cache policy |
| ASY-066 | Follower error path | Không xóa task của owner khác |
| ASY-067 | One caller canceled, another still awaits | Follower được hoàn tất theo shared task policy |
| ASY-068 | Same product ID thuộc hai accounts | Không gộp inflight cross-account |
| ASY-069 | `async let` P-1/P-2 | Cả hai results đúng, không assume completion order |
| ASY-070 | Task group 3 IDs trả khác thứ tự | Sorted/ordered contract đúng |
| ASY-071 | Task group child throw | Cancellation, cleanup và error expected |
| ASY-072 | Group cancel trong lúc child treo | Child cooperative, scope hoàn tất |

### 14.7. Streams, clock và deadlines

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-073 | AsyncStream yield 1/2/3 và finish | Consumer nhận [1,2,3], không treo |
| ASY-074 | AsyncStream bufferingNewest(2), yield 1..5 trước consume | Nhận [4,5] |
| ASY-075 | AsyncStream không finish | Test watchdog phát hiện chờ vô hạn |
| ASY-076 | AsyncStream cancel consumer | Producer/delegate cleanup |
| ASY-077 | Stream events account A và B | Không lẫn dữ liệu hai users |
| ASY-078 | Business event source bị drop do buffer | Test phát hiện; cần durable queue |
| ASY-079 | Retry deadline trước mốc 1 ms | Không retry sớm |
| ASY-080 | Retry đúng mốc/sau mốc | Retry eligible theo policy |
| ASY-081 | Sleep fake gated, caller cancel | Error là CancellationError, không retry |
| ASY-082 | Fake virtual clock được advance | Không chờ wall-clock thật |
| ASY-083 | Product timeout nhưng child không hợp tác cancel | Test phát hiện timeout design sai |

### 14.8. URLSession, DB, offline và UI/device

| ID | Test scenario | Oracle / tầng |
|---|---|---|
| ASY-084 | URLSession 200 + Product JSON hợp lệ | Decode đúng; HTTP adapter integration |
| ASY-085 | URLSession 200 + malformed JSON | Typed decoding failure, không default |
| ASY-086 | HTTP 401 concurrent requests | Single-flight refresh; không cross-account |
| ASY-087 | HTTP 403 và deep link A dưới B | Deny; không tự retry bằng account B |
| ASY-088 | HTTP 409 revision conflict | Resolver giữ version hiện hành |
| ASY-089 | HTTP 503 và retries | Stable operation ID, bounded backoff |
| ASY-090 | HTTP canceled after request sent | Không giả server rollback |
| ASY-091 | SQLite transaction form+outbox | Atomic commit, no half-state |
| ASY-092 | App killed after outbox save | Relaunch vẫn pending operation |
| ASY-093 | API ACK mất sau server commit | Một logical record sau retry |
| ASY-094 | Core Data/SwiftData migration | Dữ liệu/outbox giữ nguyên |
| ASY-095 | Camera delegate/AsyncStream cancel | Cleanup, không double callbacks |
| ASY-096 | BGTaskScheduler không chạy đúng phút | Recovery/eventual state vẫn an toàn |
| ASY-097 | SwiftUI navigation dismiss khi network pending | State không bị hồi sinh |
| ASY-098 | iOS account switch giữa hai network callbacks | Không leak A vào B |
| ASY-099 | Strict concurrency warnings/race sanitizer | Không bỏ qua unresolved unsafe capture |
| ASY-100 | Pre-release multi-device offline sync | Server dữ liệu đúng một lần, account isolation |

### 14.9. Cách sử dụng ma trận

Không bắt buộc 100 test methods tương ứng 100 IDs: có case được kiểm ở compile time/CI policy, có case là unit, có case cần simulator/device, có case là integration backend. Với risk cao như **A→B leak, double billing, outbox loss**, cần **nhiều nguồn bằng chứng độc lập**. Đảm bảo mỗi ID có **expected outcome, test fixture, môi trường, trigger, owner và result** nếu được chọn thực hiện.

## 15. Bài thực hành: kiểm thử race, cancellation và dữ liệu của ứng dụng kho

### 15.1. Hướng dẫn và quy tắc chung

Đội iOS đang chuẩn bị phát hành tính năng đặt chỗ tồn kho, xem sản phẩm, lưu phiếu offline và đồng bộ. Tất cả dữ kiện trong sáu nhánh bên dưới là **mô phỏng độc lập**, không cộng số callbacks/requests/records giữa các nhánh. Khi đề nói “task đã tới gate”, đó là một **barrier được test chờ xác nhận**, không phải `Task.sleep` rồi đoán. Các actor/fake không có hiệu ứng khác ngoài điều được nêu.

**Các quy tắc áp dụng:**

- Actor state chỉ được đọc/ghi bởi actor-isolated methods; khi gặp `await`, actor có thể reentrant.
- Cancellation là cooperative; nếu worker gọi `Task.checkCancellation()` sau gate, task đã bị cancel sẽ throw.
- Mỗi request có `generation` tăng đơn điệu; UI chỉ nhận kết quả của request hiện hành, trừ policy nói khác.
- Single-flight ghép calls khi **đang inflight** và key giống nhau. Key trong bài là `(accountID, productID)`.
- Một `AsyncStream` được tạo, producer yield toàn bộ values trước khi consumer bắt đầu như đề nêu.
- Chỉ một trong các nhánh dùng thời lượng CI; điểm/quyền/hàng tồn ở nhánh khác không liên quan.

### 15.2. Nhánh A — Actor reentrancy làm âm kho

Stock actor bắt đầu với `available=2`. Có **3 tasks A1, A2, A3** gọi method cố ý sai:

```swift
func reserveBroken(gate: TestGate) async -> Bool {
    guard available > 0 else { return false }
    await gate.enter()     // Cả ba vào gate trước khi release.
    available -= 1
    return true
}
```

Tester đã xác minh bằng `waitForArrivals(3)` rằng cả ba tasks vượt qua guard khi `available=2` và đều đang treo trước dòng trừ. Tester gọi `releaseAll()` đúng một lần.

Câu hỏi:

1. Có bao nhiêu tasks **được guard cho đi tiếp**?
2. Sau khi cả ba tasks trừ xong, `available` bằng bao nhiêu?
3. Có bao nhiêu tasks trả `true`?
4. Tại sao actor isolation không chặn được lỗi này?
5. Nếu đổi sang method **đặt chỗ/trừ ngay trong actor trước `await`**, có bao nhiêu tasks được chấp nhận? Stock còn lại bao nhiêu?
6. Vì sao cách sửa đơn giản trên chưa đủ khi việc giao hàng phải xác nhận bằng server?

### 15.3. Nhánh B — Cancellation trong lúc treo

Một service có **5 tasks W1..W5**, mỗi task đã tới gate một lần trước khi chạy:

```swift
await gate.enter()
try Task.checkCancellation()
await recorder.record("COMMIT")
return "DONE"
```

Tester biết đã có đúng **5 arrivals**; khi tất cả còn treo, gọi `cancel()` cho **W1, W2, W3**; không cancel W4/W5. Sau đó gọi `releaseAll()`. Recorder là actor với counter ban đầu bằng 0; không có side effects xảy ra trước gate.

Câu hỏi:

1. Có bao nhiêu tasks bị cancel trước khi resume?
2. Có bao nhiêu tasks phải throw `CancellationError`?
3. Có bao nhiêu tasks trả `DONE`?
4. Recorder có bao nhiêu `COMMIT`?
5. Nếu bỏ `Task.checkCancellation()` sau gate, điều gì có thể xảy ra?
6. Nếu W1 đã gửi một POST được server commit trước khi gate, liệu cancel có thể hoàn tác POST không?
7. Test cần làm gì trước `await task.value` để tránh treo với TestGate này?

### 15.4. Nhánh C — Ba request tìm kiếm về ngược thứ tự

`@MainActor` ViewModel có `generation` tăng mỗi khi user tìm kiếm:

| Thời điểm bắt đầu | Request | Generation |
|---|---|---:|
| T0 | Search `P-A` | 1 |
| T1 | Search `P-B` | 2 |
| T2 | Search `P-C` | 3 |

Tester dùng **ba gates độc lập** để giữ tất cả requests; sau khi xác nhận cả ba đã tới gate, fake trả theo đúng thứ tự:

```text
Completion order:
    1. P-C (generation 3)
    2. P-A (generation 1)
    3. P-B (generation 2)
```

Quy tắc ViewModel: chỉ apply response khi `responseGeneration == currentGeneration` và task chưa bị cancel; giả định cả ba không bị cancel.

Câu hỏi:

1. `currentGeneration` cuối là bao nhiêu?
2. Có bao nhiêu responses được áp dụng lên UI?
3. Có bao nhiêu responses phải bỏ qua?
4. Product nào hiển thị sau khi cả ba hoàn tất?
5. Nếu chỉ dùng actor isolation mà không kiểm generation, UI có thể hiển thị product nào **sai**?
6. Nếu user dismiss màn sau khi P-C hoàn thành nhưng trước P-A/P-B, cần xử lý generation/state như thế nào?

### 15.5. Nhánh D — Single-flight cần key đúng tài khoản

Tất cả calls **đã được xác nhận join khi request gốc còn inflight**, và API fake chưa được release:

| Account | Product ID | Số caller đồng thời |
|---|---|---:|
| A | P-9 | 4 |
| A | P-8 | 3 |
| B | P-9 | 2 |

Backend dữ liệu sản phẩm có thông tin riêng theo account, nên cache/inflight key là **`(accountID, productID)`**. Một request vật lý cho mỗi key là đủ; followers chia sẻ kết quả đúng account. Không có lỗi/cancellation ở nhánh này.

Câu hỏi:

1. Tổng số caller là bao nhiêu?
2. Có bao nhiêu distinct inflight keys?
3. Backend API được gọi bao nhiêu lần?
4. Có bao nhiêu caller **join shared task** mà không tạo request mới?
5. Nếu dùng product ID đơn độc làm key, sai hỏng nào có thể xảy ra?
6. Nếu follower B rời màn, có nên tự cancel shared task đang được các caller khác dùng không?
7. Test nào cần hook “follower joined” thay vì chỉ `Task.sleep`?

### 15.6. Nhánh E — Buffer giữ ba sự kiện mới nhất

Một producer yield **7 progress values** liên tục trước khi consumer bắt đầu:

```text
10%, 20%, 30%, 40%, 50%, 60%, 70%
```

Stream dùng `.bufferingNewest(3)`. Sau khi yield đủ 7 giá trị, producer gọi `finish()`; sau đó consumer đọc đến hết. Không có producer khác hay cancellation.

Câu hỏi:

1. Consumer đọc được bao nhiêu values?
2. Consumer nhận được những giá trị nào và theo thứ tự nào?
3. Có bao nhiêu values không được giữ trong buffer?
4. Nếu thay bằng default unbounded buffering, consumer nhận bao nhiêu values?
5. Nếu đây là 7 **business events độc lập** có giá trị tiền bạc, có được áp policy bufferingNewest(3) để “tiết kiệm RAM” không?
6. Vì sao test AsyncStream xanh không chứng minh app vẫn giữ events sau process death?

### 15.7. Nhánh F — CI runtime và tỷ lệ đỏ

**Nhánh độc lập** về reliability testing; một bộ test iOS chạy **150 executions** trong tuần, có **12 executions đỏ**:

- **7** execution failures được xác định do fixture/simulator infrastructure, không phải product bug theo dữ kiện bài.
- **5** execution failures được xác nhận là **race regressions trong code ứng dụng**.
- Các lần còn lại xanh ngay lần đầu.

Pipeline PR dùng ba runners độc lập, ba lanes chạy song song: **4, 7 và 11 phút**; overhead giả định **3 phút**, cộng một lần sau khi lane chậm nhất hoàn tất. Nếu chỉ có một runner, ba lanes phải chạy nối tiếp, overhead vẫn 3 phút.

Câu hỏi:

1. Observed red execution rate là bao nhiêu phần trăm?
2. Infrastructure-related red execution rate là bao nhiêu phần trăm?
3. Confirmed product race red execution rate là bao nhiêu phần trăm?
4. First-run green execution rate là bao nhiêu phần trăm?
5. Wall-clock PR với ba runners và một runner lần lượt bao nhiêu phút?
6. Parallelization tiết kiệm bao nhiêu phút?
7. Có được coi 5 product race failures là “flaky không quan trọng” và quarantine không?
8. Nếu sửa 7 lỗi environment, số đỏ kỳ vọng còn bao nhiêu khi giả định 150 executions và 5 regressions không đổi?

### 15.8. Sản phẩm cần nộp

Học viên chuẩn bị:

1. **Giải thích bằng timeline** chỗ `await` cho phép actor reentrancy và cách tạo TestGate.
2. **Mã kiểm thử Swift dành cho iOS** dùng XCTest hoặc Swift Testing; có thể so sánh tư duy Android, nhưng không áp dụng nguyên code Kotlin/JUnit cho target iOS.
3. Một XCTest async cho returned value/typed error.
4. Một regression test actor reserve và một test cancellation có `Task.checkCancellation()`.
5. Một MainActor stale-result test có `generation` và gated fake.
6. Một kế hoạch test single-flight với account-scoped key, join observer và oracle request count.
7. Một AsyncStream buffering test có lý giải an toàn dữ liệu.
8. Một integration test `URLSession`/local DB hoặc backend idempotency phù hợp sản phẩm.
9. Đáp án A–F, ghi rõ đơn vị (tasks, API calls, events, %, phút) và không cộng dữ kiện các nhánh.
10. Ít nhất **3 unit tests, 3 integration tests và 8 platform/device cases** có thể gắn mã từ ma trận ASY-001..ASY-100.

## 16. Đáp án và tự đối chiếu sáu nhánh

### 16.1. Nhánh A — Actor isolation vẫn có thể để logic race

```text
Initial stock: available = 2
Three tasks A1/A2/A3 all pass guard before the gate
No state decremented until all three are released

Broken implementation:
    Tasks admitted by guard = 3
    Successful reserve results = 3
    Final available = 2 - 3 = -1   [invariant violation]

Correct implementation (reserve before suspension):
    Successful reservations = 2
    Rejected reservations = 1
    Final available = 2 - 2 = 0
```

Khi ba tasks chờ tại `await gate.enter()`, actor rảnh để task khác vào guard, nên tất cả ba cùng nhìn thấy số tồn ban đầu 2. Sau release, mỗi task lại trừ một lần; actor vẫn **không có data race** trên bộ nhớ, nhưng **business invariant bị phá**. Cách sửa đặt việc kiểm và trừ trong cùng đoạn actor-isolated **không chứa suspension**. Nếu server reservation có thể thất bại sau đó, phải có reservation ID, trạng thái pending/commit, compensation hoặc idempotent recovery; không tự tin một biến actor giải quyết transaction xuyên mạng.

### 16.2. Nhánh B — Hủy ba tasks, còn hai commits

```text
Tasks reached gate = 5
Canceled while waiting = W1, W2, W3 = 3
Not canceled = W4, W5 = 2

After release:
    W1/W2/W3: Task.checkCancellation() throws
    W4/W5: continue to recorder.record("COMMIT")

CancellationError outcomes = 3
DONE outcomes = 2
Recorder COMMIT count = 2
```

Nếu bỏ `Task.checkCancellation()`, **cả năm tasks có thể tiếp tục ghi COMMIT** vì `TestGate` không tự throw khi cancel; `cancel()` là trạng thái, không phải rollback. Nếu W1 đã gửi POST và backend đã commit **trước gate**, client cancel **không hoàn tác được side effect server**; dùng operation ID, query/reconcile. Test phải gọi **`releaseAll()` trước khi await kết quả**; nếu chờ task.value trong lúc gate vẫn khóa, nó sẽ treo.

### 16.3. Nhánh C — Request generation 3 thắng

```text
Requests launched:
    P-A = generation 1
    P-B = generation 2
    P-C = generation 3

Completion order = C -> A -> B
Current generation at all completions = 3

P-C: 3 == 3 -> apply
P-A: 1 != 3 -> ignore
P-B: 2 != 3 -> ignore

Applied responses = 1
Ignored responses = 2
Final displayed product = P-C
```

Nếu chỉ dùng `@MainActor` mà không kiểm generation, response **P-B đến cuối** có thể **ghi đè màn P-C** dù không có data race. Khi dismiss, tăng generation/hủy task liên quan và chuyển state về `idle`; A/B (hoặc C nếu còn pending) sẽ bị bỏ khi trả về. Nếu request thuộc account khác, phải thêm account/session guard ngoài generation.

### 16.4. Nhánh D — Ba keys, ba API requests

```text
Account A / P-9 = 4 callers
Account A / P-8 = 3 callers
Account B / P-9 = 2 callers

Total callers = 4 + 3 + 2 = 9
Distinct (accountID, productID) keys = 3
Underlying API requests = 3
Followers sharing in-flight tasks = 9 - 3 = 6
```

Nếu key chỉ là `productID`, dữ liệu account A/B cho P-9 có thể bị **gộp nhầm**, gây lộ dữ liệu hoặc trả sai giá/trạng thái. Follower B hủy **không tự cancel** shared request mà các callers khác vẫn dùng, trừ khi policy subscriber reference counting cho phép cancel khi không còn ai. Test phải có hook/recorder xác nhận **A đã tạo flight và tất cả followers join** trước khi release; không đoán bằng `Task.sleep`.

### 16.5. Nhánh E — Progress mới nhất không là durable event log

```text
Producer emits seven values:
    [10, 20, 30, 40, 50, 60, 70] (%)

bufferingNewest(3), consumer starts only after finish:
    retained values = [50, 60, 70] (%)
    number retained = 3
    number dropped from buffer = 7 - 3 = 4

default unbounded buffer (same assumptions):
    retained values = all 7
```

Với **progress snapshot có thể thay thế** thì chỉ nhận 50/60/70% có thể hợp lý. Với **7 business events độc lập**, việc bỏ 4 event là sai nếu cần audit hoặc cập nhật số dư chính xác; dùng persisted event log/transactional outbox. `AsyncStream` sống trong process, nên test stream xanh **không chứng minh dữ liệu qua app kill** — cần DB integration/device tests.

### 16.6. Nhánh F — Tỷ lệ đỏ và thời gian CI

```text
Total executions = 150
Red executions = 12
Infrastructure red = 7
Confirmed product race red = 5
Green on first attempt = 150 - 12 = 138

Observed red rate:
    12 / 150 * 100 = 8.00%
Infrastructure red rate:
    7 / 150 * 100 = 4.67% (rounded)
Product race red rate:
    5 / 150 * 100 = 3.33% (rounded)
First-run green rate:
    138 / 150 * 100 = 92.00%

PR three parallel runners:
    overhead 3 + max(4, 7, 11) = 14 minutes

PR one sequential runner:
    overhead 3 + 4 + 7 + 11 = 25 minutes

Time saved by parallelism:
    25 - 14 = 11 minutes

After hypothetical removal of seven environment failures:
    red executions = 5
    red rate = 5 / 150 * 100 = 3.33%
```

Tỷ lệ dùng mẫu số **executions**, không phải người dùng hay số test methods. **Năm regressions do race trong sản phẩm không được quarantine** chỉ vì một lần rerun xanh; phải điều tra và bổ sung deterministic interleaving test. Công thức parallelism giả định đúng ba runners bắt đầu cùng lúc, không có queue/dependency và overhead cộng một lần; CI thật cần đo p95 và dependency graph.

### 16.7. Tám câu hỏi tự kiểm nhanh

1. Actor có bảo đảm business logic không bao giờ sai khi có `await`? **Không**, vì có reentrancy.
2. `Task.cancel()` tự throw trong mọi `await`? **Không**, cancellation cooperative.
3. Có thể dùng XCTest `async throws` thay expectation cho mọi API async trả trực tiếp? **Có**, thường đơn giản hơn.
4. Swift Testing `confirmation` tự đợi callback sau khi closure return? **Không**.
5. `AsyncStream.bufferingNewest` có phù hợp durable payment events? **Không**, trừ khi một lớp persistence khác bảo đảm đầy đủ.
6. Một follower cancel có tự cancel unstructured shared task của ProductLoader? **Không**, nếu code không cài policy cancel propagation.
7. `@MainActor` có tự chặn response A ghi đè response B sau `await`? **Không**, cần generation/account guard.
8. Một process bị kill thì actor/in-memory AsyncStream tự resume? **Không**, cần persistence/OS-supported background flow và reconciliation.

## 17. Anti-patterns và hướng sửa khi kiểm thử Swift Concurrency

| Anti-pattern | Vì sao không ổn | Hướng thay thế |
|---|---|---|
| Dùng `Task.sleep(100ms)` để chờ task bắt đầu | Lịch scheduling tùy môi trường; flaky | TestGate/arrival observer |
| Actor check state → `await` → write state cũ | Actor reentrancy phá invariant | Commit trước suspend hoặc revalidate version |
| Nghĩ actor loại bỏ mọi race | Chỉ data-race isolation, không loại logic race | Test interleavings có chủ đích |
| Test `actor.increment()` chỉ một caller | Không kiểm concurrency | Nhiều callers + controlled gate |
| Tạo global mutable array recorder trong tests | Test tự có data race | Recorder actor / protected state |
| `XCTAssertEqual(await actor.value(), 1)` trong async autoclosure | Có thể lỗi compile/isolation | Await trước, assert sau |
| Gắn `async` cho mọi test sync | Tăng complexity vô ích | Sync XCTest cho pure logic |
| Dùng XCTest expectation cho async API đã trả trực tiếp | Dư boilerplate, thêm nguy cơ hang | `try await` kết quả |
| Trong async XCTest gọi blocking `wait(for:)` | Có thể deadlock/pin thread | `await fulfillment(of:timeout:)` |
| `confirmation` được coi tự đợi callback sau scope | Test không xác nhận đúng | Await operation trong scope hoặc dùng XCTest expectation |
| Test chỉ assert callback count không assert payload | Duplicate giá trị vẫn pass | Assert event IDs/data/ordering theo contract |
| Test “lỗi nào cũng được” với `catch { }` | Che decoding/auth/cancellation lỗi khác | Typed error assertions |
| `Task.cancel()` được coi như force-stop | Canceled task vẫn có thể chạy tiếp | CheckCancellation/cooperative cleanup |
| Canceled request bị map thành 503 | App retry việc user đã hủy | Separate CancellationError |
| Chỉ cancel task mà không `await task.result` | Lỗi/side effect có thể diễn ra sau test | Await completion và inspect result |
| TestGate không bao giờ release khi test fail | Suite hang | Cleanup/release/timeout discipline |
| CheckedContinuation callback resume hai lần | Runtime misuse/undefined flow | Single terminal-result state machine |
| CheckedContinuation không bao giờ resume | Treo task/leak resources | Timeout/cancel-aware bridge |
| Coi CheckedContinuation tự giải quyết cancellation | Callback API có thể không cancel | Explicit cancellation handler + guarded resume |
| Gọi `Task.detached` để né MainActor | Sai isolation/context, có thể race | Chọn actor hop hoặc structured task đúng |
| Tạo `Task { }` rồi bỏ handle | Không quản lifetime/cancel/cleanup | Store task handle hoặc structured concurrency |
| Coi `Task { }` là child task của mọi function caller | Cancel propagation giả định sai | `async let`/task group khi cần structured |
| Follower xóa `inflight[key]` của owner | Request trùng, race cleanup | Ticket/owner-checked removal |
| Single-flight key chỉ có product ID | Cross-account cache leak | Account/tenant/auth scope trong key |
| Cancel một follower thì cancel shared task cho mọi caller | Các màn khác mất dữ liệu | Subscriber-aware policy |
| Test single-flight release gate trước khi follower join | B có thể tạo request mới hợp lệ; test flaky | Join observer + controlled release |
| Group result assert đúng completion order | Nondeterministic scheduling | Sort/map theo ID/index hoặc compare sets |
| Task group cancel nhưng child không cooperative | Group scope có thể chờ lâu | Check cancellation, cancellation-aware adapters |
| `AsyncStream` không gọi `finish()` | Consumer có thể treo | Completion/termination policy test |
| Dùng `bufferingNewest(1)` cho mọi event | Mất transaction/business events | Persisted event log/outbox |
| Test stream xanh suy được dữ liệu durable | Actor/stream mất khi app kill | DB/device integration |
| Clock test dựa vào giờ máy thật | DST/clock skew/slow CI | Injected time source |
| Dùng watchdog để kiểm product timeout | Test đỏ chậm, chưa kiểm UX | Virtual clock/adapter timeout test |
| Tự tin task-group race timeout luôn cắt operation | Uncooperative child có thể giữ scope | Cancellation contract tests |
| URLProtocol mock 200 rồi coi backend transaction đúng | Không kiểm server commits/auth | Backend integration/staging E2E |
| Cancel client nghĩa backend rollback | Thực tế request có thể đã commit | Idempotency key/reconciliation |
| `@MainActor` được coi auto chặn stale UI | Callback cũ ghi đè do reentrancy | Generation/account guard |
| Mọi screen `.task` hủy thì xóa luôn outbox | Mất tác vụ nghiệp vụ offline | App/repository lifetime + persistence |
| Strict concurrency warnings bị tắt bằng unchecked | Che dữ liệu chia sẻ không an toàn | Actor/Sendable correctness |
| Chỉ chạy race test ngẫu nhiên 10.000 lần | Khó tái hiện và khó CI ổn định | Deterministic schedule + stress bổ sung |
| Test actors bằng sleep rồi tăng timeout khi đỏ | Không giải quyết timing bug | Identify actual suspension points |
| Gộp test data của A/B cùng một fake singleton | Đặt bài test không kiểm isolation thật | Account-scoped fixtures |
| Không test iOS process death/background | Actor mất và in-memory state bị mất | Device/relaunch/persistence tests |
| Dùng production data/tokens trong concurrency stress | Rò dữ liệu và tác động hệ thật | Synthetic data/test tenants |

### 17.1. Năm câu hỏi review quan trọng

1. **Bất biến nào cần bảo vệ?** Không âm kho, không double charge, không leak A→B, không lost outbox, hay chỉ UI rendering?
2. **Điểm treo nào khiến state thay đổi?** Sau mỗi `await`, state đã đọc có cần kiểm lại?
3. **Ai sở hữu task?** View, repository, app-level coordinator hay structured parent?
4. **Cancel/timeout/đổi account có thể đến khi nào?** Trước API call, khi await, sau server commit, sau UI dismiss?
5. **Test chứng minh gì và không chứng minh gì?** Pure actor invariant, HTTP contract, DB durability hay hành trình thực qua backend?

## 18. Checklist tích hợp vào dự án và CI

### 18.1. Thiết kế testable Swift Concurrency

1. [ ] Ranh giới domain/actor/API/persistence rõ ràng, không dồn hết vào ViewModel.
2. [ ] Async dependencies inject qua protocol `Sendable` có contract.
3. [ ] Fake/test fixture không chia sẻ mutable state không bảo vệ.
4. [ ] `@MainActor` state cập nhật đúng isolation và không block bởi CPU-heavy work.
5. [ ] Sau `await`, code revalidate version/account khi invariant yêu cầu.
6. [ ] `Task { }` có owner/handle/cancel policy nếu lifetime không thể tự quản.
7. [ ] `Task.detached` chỉ dùng khi thật sự cần, có explicit account/trace context.
8. [ ] Structured task groups/async let có cleanup/error/cancellation contract.

### 18.2. Unit test cho async và actor

9. [ ] XCTest `async throws` kiểm result và typed error.
10. [ ] Swift Testing `@Test`/`#expect` nếu target/toolchain hỗ trợ.
11. [ ] Không dùng sleep để chờ scheduler; có gate/arrival observer.
12. [ ] Test actor reentrancy khi state đọc và ghi qua await.
13. [ ] Test concurrent caller count và single-flight.
14. [ ] Test owner-checked inflight cleanup, cả success và error.
15. [ ] Test stale result generation khi load A/B về sai thứ tự.
16. [ ] Test session A→B khi request A còn chạy.
17. [ ] Test cancellation trước/sau điểm suspend và trước commit.
18. [ ] Test cancellation error không thành success/retryable HTTP error.
19. [ ] Test task group children error/cancel, không assume completion order.
20. [ ] Test AsyncStream ordering/buffering/finish/termination.
21. [ ] Test retry deadline với injected clock/time source.
22. [ ] Test legacy continuation exactly once và cleanup cancel.

### 18.3. Integration và persistence

23. [ ] URLSession adapter có test status/JSON/cancellation.
24. [ ] 401 refresh token concurrent có single-flight và account fencing.
25. [ ] SQLite/Core Data/SwiftData transaction/unique constraints được kiểm.
26. [ ] Database migration từ versions đã phát hành được thử.
27. [ ] Outbox giữ operation ID qua app kill/relaunch.
28. [ ] Backend idempotency test mất ACK rồi retry cùng operation.
29. [ ] Server commit trước client cancel được đối soát đúng.
30. [ ] AsyncStream business events có durable source thay cho buffer độc nhất.
31. [ ] Account-scoped queries/cache không trả record tài khoản khác.

### 18.4. UI, lifecycle và device

32. [ ] SwiftUI `.task(id:)`/navigation được test dismiss/reappear.
33. [ ] ViewModel state không bị response cũ hồi sinh.
34. [ ] iOS scene background/foreground/termination có test hồi phục.
35. [ ] Camera/location/delegate callback cancellation có selected device tests.
36. [ ] Background URLSession/BGTaskScheduler không bị test bằng deadline cố định OS không hứa.
37. [ ] Dynamic Type/VoiceOver và error/loading states có UI tests.
38. [ ] Test account switching + deep link authorization trong environment riêng.
39. [ ] Device/simulator/version matrix phản ánh support/risk thật.

### 18.5. CI và release

40. [ ] Test helpers có timeout/cleanup, không để Task/stream sống sang test kế tiếp.
41. [ ] PR chạy deterministic core actor/cancellation tests.
42. [ ] Merge chạy DB/network integration tests.
43. [ ] Nightly chạy selected concurrency stress và UI/device variations.
44. [ ] Pre-release kiểm offline/process death, privacy/account/data-loss cases.
45. [ ] Compiler strict concurrency diagnostics được xử lý, không che bằng unchecked.
46. [ ] Flaky failures được phân loại test bug hay product race.
47. [ ] Không quarantine test critical data-loss/privacy chỉ để “suite xanh”.
48. [ ] Không đưa thông tin khách hàng/token thật vào fixtures/CI logs.
49. [ ] Có traceability test ID → failure mode → oracle → CI stage.
50. [ ] Production crash/hang/duplicate sync metrics và rollback plan được giám sát.

## 19. Tài liệu chính thức và định hướng kiểm tra phiên bản

| Tài liệu | Nội dung cần đối chiếu |
|---|---|
| [Swift — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) | `async/await`, actors, structured tasks, cooperative cancellation |
| [Apple XCTest — Asynchronous Tests and Expectations](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations) | `async` test methods và callback expectations |
| [XCTest fulfillment(of:timeout:enforceOrder:)](https://developer.apple.com/documentation/xctest/xctestcase/fulfillment%28of%3Atimeout%3Aenforceorder%3A%29) | Async-safe expectation waiting |
| [Apple Swift Testing — Testing asynchronous code](https://developer.apple.com/documentation/testing/testing-asynchronous-code) | `@Test async`, `confirmation` |
| [Apple Swift Testing — Expectations and confirmations](https://developer.apple.com/documentation/testing/expectations) | `#expect`, `#require` và xác nhận events |
| [Apple XCTest](https://developer.apple.com/documentation/xctest/) | Unit, integration, async và UI tests |
| [Apple Xcode — Testing](https://developer.apple.com/documentation/xcode/testing) | Test execution, configuration, diagnosis |
| [Apple Swift concurrency](https://developer.apple.com/documentation/swift/concurrency) | Actor isolation/Tasks và API references |
| [Apple URLSession](https://developer.apple.com/documentation/foundation/urlsession) | Async URL loading, background sessions và cancellation |
| [Apple XCUIAutomation](https://developer.apple.com/documentation/xcuiautomation) | UI/scene navigation và device automation |
| [Apple AsyncStream](https://developer.apple.com/documentation/swift/asyncstream) | Async sequences, buffering policy và termination |

Các ví dụ trong bài dùng các API Swift Concurrency/XCTest/Swift Testing phổ biến trên toolchain có hỗ trợ. **Tính sẵn có, actor isolation diagnostics, `Swift Testing` APIs, các overload của `Clock`/`Task.sleep` và chế độ strict concurrency có thể khác theo phiên bản Swift/Xcode/iOS deployment target.** Trước khi áp dụng, kiểm docs/source tương ứng, bật kiểm tra concurrency, chạy unit/integration trên test target thật và bổ sung device tests khi cần. Bài không thay thế vòng Content QA học thuật hoặc phép đo/benchmark trên thiết bị.

## 20. Kết luận

**Kiểm thử `async-await`, `actor` và `Task` trên iOS** không chỉ là viết `func testSomething() async throws`. Điều khó là chứng minh những điều kiện xảy ra **khi tác vụ bị treo và có lời gọi khác xen vào**: actor không âm kho, response cũ không ghi đè UI mới, task cancel không tạo side effect ngoài policy, cùng key inflight không sinh request trùng và stream không vô tình bỏ sự kiện nghiệp vụ.

Muốn có test đáng tin, hãy **inject phụ thuộc, điều khiển điểm treo bằng gate/barrier, sử dụng fake clock, ghi rõ actor/task ownership và assert business invariants**, thay vì dùng `Task.sleep` ngẫu nhiên. Dùng XCTest hoặc Swift Testing cho logic, adapter integration cho URLSession/persistence, rồi kiểm thêm UI/device/backend E2E ở các ranh giới quan trọng như **account switch, outbox recovery, background, camera và payment**.

**Điểm cần nhớ:** **Actor isolation giúp tránh data race, không tự loại logic race; cancellation là cooperative, không phải rollback; và kết quả async đúng chỉ có ý nghĩa nếu được áp vào đúng tài khoản, đúng generation, đúng phiên bản dữ liệu.** Test tốt là test chủ động tạo được interleaving nguy hiểm, chỉ ra invariant bị phá và lặp lại ổn định sau mỗi lần sửa mã.








