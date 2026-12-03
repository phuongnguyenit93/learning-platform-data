# Thu hồi theo phạm vi, theo vùng và theo vòng đời thành phần

Cấp phát bộ nhớ chỉ là một nửa của quản lý bộ nhớ. Khi một giá trị, vùng nhớ hoặc tài nguyên không còn cần thiết, runtime phải biết **khi nào có thể thu hồi**, **ai có quyền quyết định** và **làm thế nào bảo đảm không còn bên nào sử dụng nó**. Một hàm có thể kết thúc trong khi dữ liệu của nó vẫn cần được giữ lại; một request có thể hoàn tất trong khi cache của dịch vụ vẫn phải tồn tại; một plugin có thể nhận yêu cầu gỡ nhưng chưa thể giải phóng mã vì còn callback hoặc tác vụ đang chạy.

Bài học thuộc chương **Vòng đời bộ nhớ** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Bài này tập trung vào ba ranh giới thu hồi: **theo phạm vi**, **theo vùng** và **theo vòng đời thành phần**. Đây là các cách tổ chức thời gian sống và trách nhiệm thu hồi; chúng có thể được kết hợp trong cùng một hệ thống.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thời điểm một tên biến hết phạm vi với thời điểm vùng nhớ hoặc tài nguyên thực sự được thu hồi.
2. Giải thích thu hồi theo phạm vi gọi, phạm vi sở hữu và các điểm cleanup xác định.
3. Mô tả cách arena/region gom nhiều đối tượng theo một phase và thu hồi chúng cùng lúc.
4. Xác định tài nguyên nào thuộc vòng đời của request, session, plugin, worker hoặc service.
5. Thiết kế thứ tự khởi tạo và dọn dẹp dựa trên quan hệ phụ thuộc giữa các tài nguyên.
6. Xử lý trường hợp đối tượng thoát khỏi phạm vi, tác vụ bất đồng bộ còn chạy hoặc thành phần bị dừng khi đang bận.
7. Phân biệt thu hồi bộ nhớ với đóng tài nguyên hệ thống và hoàn tác tác động bên ngoài.
8. Lựa chọn mô hình thu hồi phù hợp và xây dựng kiểm thử cho các đường thành công, lỗi, hủy và shutdown.

## 1. Thu hồi là gì?

**Thu hồi** (*reclamation*) là quá trình làm cho một vùng nhớ hoặc tài nguyên không còn được coi là đang được một chủ thể sử dụng, để nó có thể được tái sử dụng hoặc giải phóng theo cơ chế của môi trường.

Cần phân biệt một số hành động thường bị gọi chung là “giải phóng”:

- **Kết thúc thời gian sống:** đối tượng không còn hợp lệ để truy cập theo hợp đồng.
- **Thu hồi vùng nhớ:** allocator hoặc runtime có thể tái sử dụng vùng chứa đối tượng.
- **Trả bộ nhớ cho hệ thống:** allocator hoặc runtime trả trang/vùng đã quản lý về hệ điều hành hoặc host; việc này có thể diễn ra muộn hơn.
- **Đóng tài nguyên:** kết thúc sử dụng socket, tệp, khóa, thiết bị, đăng ký callback hoặc handle.
- **Hoàn tác tác động:** đảo ngược một thay đổi đã gửi ra dịch vụ hoặc hệ thống bên ngoài, nếu giao thức hỗ trợ.

Các hành động này không nhất thiết xảy ra cùng lúc. Một đối tượng có thể hết thời gian sống trong khi allocator giữ block để tái sử dụng. Một descriptor có thể được đóng trong khi tệp vẫn tồn tại. Một tiến trình có thể kết thúc trong khi yêu cầu nó gửi tới dịch vụ từ xa vẫn đang được xử lý.

### 1.1. Ba cách xác định ranh giới thu hồi

| Mô hình | Ranh giới chính | Ví dụ |
| --- | --- | --- |
| **Theo phạm vi** (*scope-based*) | Khi một phạm vi gọi hoặc phạm vi sở hữu kết thúc. | Bộ đệm tạm chỉ dùng trong một thao tác. |
| **Theo vùng** (*region-based*) | Khi một phase hoặc nhóm công việc kết thúc. | Tất cả nút trung gian của một lần parse tài liệu. |
| **Theo vòng đời thành phần** (*component-lifecycle-based*) | Khi thành phần chuyển sang trạng thái không còn cần tài nguyên. | Đóng pool kết nối khi một service dừng hoặc gỡ plugin sau khi ngừng nhận callback. |

Ba mô hình có thể lồng nhau. Một service sống nhiều ngày có thể tạo một region cho mỗi request; bên trong request lại có các phạm vi nhỏ cho từng lời gọi. Khi request kết thúc, region được thu hồi; khi một lời gọi kết thúc, dữ liệu tạm của frame được thu hồi; khi service dừng, pool và tài nguyên cấp service được đóng.

## 2. Scope, lifetime và ownership

### 2.1. Phạm vi truy cập không đồng nghĩa thời gian sống

**Scope** mô tả nơi tên hoặc tham chiếu có thể được sử dụng theo quy tắc của mô hình. **Lifetime** mô tả khoảng thời gian dữ liệu hoặc đối tượng còn tồn tại hợp lệ. **Ownership** mô tả bên chịu trách nhiệm quản lý vòng đời hoặc quyết định thu hồi theo hợp đồng.

Ví dụ, một hàm tạo một đối tượng rồi trả quyền sở hữu cho caller. Tên cục bộ dùng để giữ đối tượng chỉ tồn tại trong scope của hàm, nhưng đối tượng có thể tiếp tục sống sau khi hàm trả về vì caller đã nhận quyền sở hữu.

Ngược lại, một tham chiếu có thể còn được lưu trong biến nhưng đối tượng đích đã bị thu hồi. Khi đó tham chiếu vẫn còn về mặt biểu diễn nhưng không còn an toàn để sử dụng.

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| Scope | Tên hoặc tham chiếu được phép dùng ở đâu? |
| Lifetime | Đối tượng còn hợp lệ trong khoảng thời gian nào? |
| Ownership | Ai chịu trách nhiệm kết thúc lifetime? |
| Borrow / lease | Ai được dùng tạm thời và trong những điều kiện nào? |
| Reachability | Runtime có còn đường tham chiếu từ các gốc mà nó theo dõi tới đối tượng không? |
| Reclamation | Khi nào vùng nhớ/tài nguyên có thể được tái sử dụng hoặc đóng? |

### 2.2. Thu hồi theo phạm vi gọi

Trong mô hình call stack thông dụng, frame của lời gọi được thu hồi khi hàm trả về. Các biến và dữ liệu tạm gắn với frame thường kết thúc thời gian sống ở mốc đó.

```mermaid
flowchart TD
    A["Bắt đầu phạm vi gọi"] --> B["Tạo trạng thái tạm"]
    B --> C["Thực hiện công việc"]
    C --> D{"Kết thúc phạm vi?"}
    D -->|Trả về bình thường| E["Cleanup theo hợp đồng"]
    D -->|Có lỗi / ngoại lệ| E
    E --> G["Thu hồi dữ liệu gắn với phạm vi"]
    G --> H["Caller tiếp tục"]
```

Sơ đồ là mô hình logic. Một số tài nguyên cần được đóng rõ ràng trước khi frame bị thu hồi; không nên giả định việc stack pointer thay đổi sẽ tự đóng socket, flush dữ liệu hoặc giải phóng mọi tài nguyên ngoài bộ nhớ.

### 2.3. Cleanup xác định theo phạm vi

Một **scope guard**, cleanup handler hoặc cơ chế tương đương gắn hành động dọn dẹp với điểm rời phạm vi. Mục tiêu là đảm bảo cleanup được thực hiện trên các đường thoát mà hợp đồng hỗ trợ, gồm trả về bình thường và lỗi có thể xử lý.

Ví dụ giả mã:

```text
function process_one_item(item):
    resource = acquire_resource()
    register_cleanup(resource)

    result = perform_work(resource, item)
    return result
    // cleanup chạy khi rời phạm vi theo hợp đồng runtime
```

Cơ chế thực tế có thể là destructor, finally block, defer, cleanup handler hoặc API quản lý tài nguyên. Đây là các cách triển khai khác nhau cho cùng một mục tiêu; không phải runtime nào cũng có cùng bảo đảm khi bị kết thúc cưỡng bức hoặc mất điện.

### 2.4. Thứ tự cleanup thường đảo ngược thứ tự acquire

Nếu tài nguyên B phụ thuộc vào A, thường phải tạo A trước rồi mới tạo B; khi dọn dẹp, cần kết thúc B trước khi đóng A.

Ví dụ:
1. Mở kết nối.
2. Tạo transaction trên kết nối.
3. Thực hiện truy vấn.
4. Kết thúc transaction.
5. Đóng kết nối nếu phạm vi sở hữu kết nối cũng kết thúc.

Đây là quy tắc **last acquired, first released** trong những cấu trúc sở hữu lồng nhau. Nó giúp tránh đóng một tài nguyên nền khi tài nguyên phụ thuộc vẫn đang dùng.

Không phải mọi hệ thống đều có thể cleanup hoàn toàn theo thứ tự đảo ngược đơn giản. Một số thành phần cần dừng tác vụ, đợi quiescence, flush dữ liệu hoặc gửi tín hiệu trước khi đóng tài nguyên nền.

## 3. Thu hồi theo phạm vi sở hữu

Scope có thể lớn hơn một lời gọi hàm. Một phạm vi sở hữu là một ranh giới trong đó một chủ thể chịu trách nhiệm cho tập tài nguyên cụ thể.

Ví dụ:
- Một request sở hữu buffer, parser state và transaction.
- Một phiên người dùng sở hữu token, subscription và cache phiên.
- Một worker sở hữu queue cục bộ và bộ đệm xử lý.
- Một tác vụ sở hữu file tạm trong suốt quá trình thực hiện.

### 3.1. Một owner, nhiều borrower

Một cách thiết kế dễ phân tích là có một owner tạo và thu hồi tài nguyên; các thành phần khác chỉ mượn trong thời gian được bảo đảm.

```mermaid
flowchart TB
    O["Owner của phạm vi"] --> R["Tạo tài nguyên R"]
    O --> B1["Cho thành phần A mượn"]
    O --> B2["Cho thành phần B mượn"]
    B1 --> U1["Dùng trong thời hạn"]
    B2 --> U2["Dùng trong thời hạn"]
    U1 --> D["Trả quyền mượn / hoàn tất"]
    U2 --> D
    D --> C["Owner xác nhận không còn borrower"]
    C --> X["Thu hồi R"]
```

Owner chỉ được thu hồi khi mọi borrower đã hoàn tất hoặc hợp đồng cho phép hủy họ an toàn. Nếu owner đóng tài nguyên trong khi borrower còn sử dụng, có thể xảy ra use-after-release, lỗi I/O hoặc race condition.

### 3.2. Borrow có thời hạn hoặc lease

Một **lease** là quyền sử dụng tài nguyên trong một khoảng thời gian hoặc tới một mốc hết hạn. Lease hữu ích khi owner không thể giữ tham chiếu trực tiếp tới mọi bên dùng tài nguyên, ví dụ tài nguyên phân tán hoặc được cấp bởi một dịch vụ.

Khi lease hết hạn, bên cấp tài nguyên có thể thu hồi quyền sử dụng. Nhưng cần lưu ý:
- Bên sử dụng có thể vẫn đang thực hiện thao tác.
- Đồng hồ và timeout không tự đồng bộ tuyệt đối giữa các máy.
- Cần xử lý trường hợp lease hết hạn nhưng công việc chưa dừng.
- Có thể cần fencing token hoặc generation number để ngăn owner cũ tiếp tục ghi sau khi quyền đã chuyển.

Lease là hợp đồng phân phối quyền sử dụng, không phải bằng chứng rằng mọi hoạt động ở phía client đã tự dừng.

### 3.3. Khi dữ liệu thoát khỏi scope

Một đối tượng được tạo trong phạm vi ngắn nhưng cần dùng lâu hơn phải được chuyển sang vùng hoặc owner có lifetime đủ dài. Có thể:
- Chuyển quyền sở hữu cho caller.
- Sao chép dữ liệu sang vùng sống lâu hơn.
- Đưa đối tượng vào một region cấp cao hơn.
- Tăng tham chiếu hoặc đăng ký đối tượng vào một owner quản lý.
- Chuyển dữ liệu thành thông điệp hoặc dạng lưu trữ bền vững.

Không nên giữ một tham chiếu tới vùng sẽ bị thu hồi khi scope kết thúc mà không có cơ chế kéo dài lifetime.

## 4. Thu hồi theo vùng: arena và region

**Region** là một vùng quản lý nhiều đối tượng theo cùng một phạm vi hoặc phase. Các đối tượng được cấp phát trong region thường được thu hồi cùng lúc khi region đóng hoặc reset. **Arena** thường được dùng để chỉ một vùng cấp phát có chính sách quản lý tương tự; tên gọi và chi tiết API thay đổi giữa các hệ thống.

### 4.1. Khi nào dùng region?

Region phù hợp khi nhiều đối tượng có cùng mốc kết thúc:
- Các nút trung gian của một lần parse.
- Dữ liệu tạm của một request.
- Trạng thái tính toán của một batch.
- Đối tượng trong một lượt biên dịch hoặc phân tích.
- Buffer dùng trong một frame xử lý hình ảnh.
- Dữ liệu scratch của một transaction hoặc pipeline.

Thay vì giải phóng từng đối tượng, ứng dụng đóng cả region khi phase kết thúc. Điều này có thể giảm chi phí quản lý và đơn giản hóa quyền sở hữu.

### 4.2. Mô hình cấp phát và thu hồi theo region

```mermaid
flowchart TD
    A["Tạo region cho phase"] --> B["Cấp phát đối tượng A"]
    B --> C["Cấp phát đối tượng B"]
    C --> D["Cấp phát đối tượng C"]
    D --> E["Các thao tác dùng A, B, C"]
    E --> F["Phase kết thúc"]
    F --> G["Xác nhận không còn người dùng"]
    G --> H["Reset / thu hồi toàn region"]
    H --> I["Vùng được tái sử dụng"]
```

Trong một bump allocator đơn giản, cấp phát có thể chỉ tăng con trỏ tới vị trí kế tiếp; reset đưa con trỏ về đầu vùng. Một region phức tạp hơn có thể quản lý nhiều block hoặc chunk và giải phóng tất cả khi đóng.

### 4.3. Ưu điểm

- **Thu hồi hàng loạt:** không cần giải phóng từng đối tượng.
- **Chi phí thấp:** cấp phát có thể rất đơn giản khi dùng bump pointer.
- **Vòng đời rõ:** dữ liệu cùng phase có cùng mốc kết thúc.
- **Giảm lỗi giải phóng từng đối tượng:** tránh quên release một phần tử riêng lẻ nếu mọi đối tượng thật sự cùng lifetime.
- **Tốt cho dữ liệu tạm:** phù hợp parser, compiler, request processing và batch.

### 4.4. Hạn chế

- **Một đối tượng sống lâu giữ cả vùng:** nếu một tham chiếu thoát ra ngoài, không thể reset region an toàn.
- **Thu hồi thô:** không thuận tiện giải phóng một đối tượng riêng giữa phase.
- **Dung lượng đỉnh:** vùng thường giữ mọi allocation tới khi phase kết thúc.
- **Phải kiểm soát borrower:** mọi luồng/tác vụ dùng region phải kết thúc trước khi reset.
- **Cleanup tài nguyên ngoài bộ nhớ:** reset vùng không tự đóng socket, file hoặc transaction trừ khi region có cơ chế destructor/cleanup rõ.

### 4.5. Quy tắc không để tham chiếu thoát vùng

Nếu một đối tượng trong region được đưa vào cache cấp service, gửi cho tác vụ nền hoặc trả về caller sống lâu hơn, region không thể bị thu hồi ngay. Cần chuyển/copy dữ liệu hoặc chuyển quyền sở hữu vùng tới lifetime dài hơn.

```text
request_region = create_region()

parsed = parse_document(input, request_region)
response = build_response(parsed, request_region)

send_response(response)

// Chỉ reset sau khi không còn tác vụ nào dùng dữ liệu trong region
close_region(request_region)
```

Đây là giả mã minh họa. Nếu send_response bất đồng bộ và chỉ giữ tham chiếu tới response, việc close_region ngay sau lời gọi có thể làm response hỏng. Phải biết API gửi dữ liệu sao chép ngay, giữ tham chiếu hay hoàn tất sau này.

## 5. Các tầng lifetime lồng nhau

Một hệ thống có thể tổ chức nhiều cấp thời gian sống:

```mermaid
flowchart TB
    S["Service lifetime"]
    S --> P["Session / tenant lifetime"]
    P --> R["Request / job region"]
    R --> C["Call scope"]
    C --> T["Temporary allocation"]
    R --> O["Đối tượng sống trong request"]
    P --> PC["Cache / subscription của session"]
    S --> SC["Pool / registry cấp service"]
```

Ví dụ:
- Pool kết nối sống theo service.
- Cache phiên sống theo session.
- Arena parse sống theo request.
- Frame của hàm validation sống theo call scope.
- Biến tạm của một phép tính chỉ sống trong một thao tác.

### 5.1. Quy tắc quan hệ lifetime

Một tham chiếu từ vùng lifetime ngắn sang đối tượng lifetime dài thường an toàn nếu đối tượng dài hơn vẫn sống. Ngược lại, nếu một đối tượng sống lâu giữ tham chiếu tới đối tượng ngắn, đối tượng ngắn có thể bị truy cập sau khi đã thu hồi.

Có thể diễn đạt nguyên tắc:

**Lifetime của đối tượng được tham chiếu phải bao phủ toàn bộ thời gian tham chiếu có thể được sử dụng.**

Điều này là nguyên tắc phân tích, không phải một cơ chế tự động. Một runtime có thể kiểm tra một phần bằng borrow checker, region type, handle generation hoặc quy tắc ownership; runtime khác để trách nhiệm này cho thiết kế và kiểm thử.

### 5.2. Mô hình lifetime theo tầng

| Tầng | Tài nguyên ví dụ | Mốc kết thúc | Ai điều phối? |
| --- | --- | --- | --- |
| Tiến trình | Vùng dữ liệu tĩnh, bảng handle, heap chính | Tiến trình kết thúc | OS/host và runtime |
| Thành phần/service | Pool, cache, listener, registry | Service dừng/unload | Component manager |
| Session | Trạng thái phiên, subscription, token tạm | Session hết hạn/đóng | Session manager |
| Request/job | Region parse, buffer, transaction | Request hoàn tất/hủy | Request/job handler |
| Call scope | Frame, biến tạm, lock guard | Hàm trả về/thoát | Runtime và cơ chế cleanup |
| Operation | Buffer tạm rất ngắn | Thao tác kết thúc | Thành phần thực hiện |

Không phải mọi hệ thống đều cần tất cả tầng. Chỉ thêm tầng khi nó làm rõ ownership, giới hạn tài nguyên hoặc hành vi dừng.

## 6. Thu hồi theo vòng đời thành phần

Một **thành phần** (*component*) có thể là service, plugin, module, worker, session manager, subsystem hoặc một đơn vị runtime được khởi tạo và dừng theo hợp đồng. Nó có thể sở hữu tài nguyên tồn tại lâu hơn một request hoặc lời gọi.

Ví dụ tài nguyên cấp thành phần:
- Thread pool hoặc task scheduler.
- Connection pool.
- Cache, registry hoặc bảng cấu hình.
- Socket listener và endpoint.
- File watcher hoặc subscription.
- Timer, callback và event handler.
- Vùng nhớ dùng chung giữa các request.
- Bộ đệm hoặc tài nguyên thiết bị.

### 6.1. Vòng đời thành phần

Một vòng đời điển hình:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Initializing
    Initializing --> Active: init thành công
    Initializing --> Failed: init thất bại
    Active --> Draining: yêu cầu dừng
    Draining --> Cleaning: công việc đã dừng
    Cleaning --> Stopped: tài nguyên đã cleanup
    Draining --> ForcedStop: hết thời hạn
    Failed --> Cleaning: rollback phần đã tạo
    ForcedStop --> Stopped: hệ thống thu hồi phần còn lại
    Stopped --> [*]
```

Các trạng thái này là mô hình thiết kế. Một nền tảng có thể dùng tên khác hoặc không biểu diễn từng trạng thái riêng. Điều quan trọng là không gọi cleanup khi thành phần vẫn đang nhận việc hoặc còn borrower hợp lệ.

### 6.2. Khởi tạo một phần và rollback

Nếu khởi tạo thành phần gồm nhiều bước và thất bại giữa chừng, các tài nguyên đã tạo cần được dọn theo thứ tự phụ thuộc.

Ví dụ:
1. Tạo thread pool.
2. Mở connection pool.
3. Đăng ký listener.
4. Nạp plugin cấu hình.
5. Bước cuối thất bại.

Thành phần phải rollback những phần đã tạo: ngừng listener nếu đã đăng ký, đóng connection pool, dừng thread pool và giải phóng vùng metadata. Không nên chỉ đặt trạng thái thành Failed rồi bỏ mặc tài nguyên đã được tạo.

Một cách triển khai là ghi nhận từng bước khởi tạo thành công và có cleanup tương ứng. Cleanup phải có khả năng xử lý trường hợp một bước chưa từng được tạo hoặc đã được dọn trước đó, nếu hợp đồng cho phép gọi lại.

### 6.3. Shutdown có kiểm soát

Một thành phần sống lâu thường cần quy trình:
1. Chuyển sang trạng thái Draining.
2. Ngừng nhận công việc mới hoặc bỏ khỏi service discovery.
3. Hủy hoặc chờ các tác vụ đang chạy theo chính sách.
4. Chờ borrower, callback và luồng sử dụng tài nguyên kết thúc.
5. Flush hoặc commit dữ liệu cần bảo toàn.
6. Đóng listener, connection, file, timer và subscription.
7. Thu hồi cache/region và metadata thuộc thành phần.
8. Công bố Stopped.

Thứ tự chính xác tùy phụ thuộc. Ví dụ, cần dừng nhận request trước khi đóng pool; cần đợi worker ngừng dùng pool trước khi đóng pool; cần gỡ callback khỏi event loop trước khi giải phóng đối tượng callback.

### 6.4. Dừng cưỡng bức

Khi hết thời hạn hoặc tiến trình bị chấm dứt cưỡng bức, cleanup ứng dụng có thể không chạy đầy đủ. Hệ điều hành thường thu hồi một số tài nguyên gắn với tiến trình, nhưng không tự hoàn tác giao dịch ngoài hệ thống hoặc đóng mọi tài nguyên do dịch vụ khác quản lý.

Thiết kế thành phần nên xác định:
- Trạng thái bền vững nào cần được ghi trước.
- Công việc dở dang được phát hiện và khôi phục ra sao.
- Tài nguyên nào có lease/timeout để tự hết hạn.
- Tác vụ lặp lại có an toàn không.
- Ai chịu trách nhiệm dọn phần tồn đọng sau khi thành phần không còn chạy.

## 7. Tác vụ bất đồng bộ và thu hồi an toàn

Một khó khăn lớn là thao tác khởi tạo trong một scope nhưng hoàn tất sau khi scope đã kết thúc. Ví dụ, request tạo buffer rồi gửi tác vụ nền; handler trả về và region bị reset trong khi worker vẫn đang đọc buffer.

### 7.1. Không thu hồi trước khi tác vụ hoàn tất

```mermaid
sequenceDiagram
    participant R as Request scope
    participant Q as Task queue
    participant W as Worker
    R->>Q: Gửi task kèm tham chiếu buffer
    R-->>R: Handler kết thúc
    Note over R: Region sắp bị thu hồi
    Q->>W: Worker nhận task
    W->>W: Đọc buffer
    Note over W: Nếu region đã reset, tham chiếu không còn hợp lệ
```

Để an toàn, phải chọn một trong các chiến lược:
- Chờ task hoàn tất trước khi đóng scope/region.
- Sao chép dữ liệu cần thiết vào vùng do task sở hữu.
- Chuyển quyền sở hữu region hoặc một phần dữ liệu.
- Dùng lease/refcount để owner biết khi nào không còn borrower.
- Hủy task và đợi xác nhận hủy trước khi thu hồi.

Chỉ gửi tham chiếu vào queue không tự kéo dài lifetime của dữ liệu.

### 7.2. Cancellation không đồng nghĩa đã dừng

Một yêu cầu hủy có thể chỉ là tín hiệu. Task có thể:
- Chưa nhận tín hiệu.
- Đang ở đoạn không kiểm tra cancellation.
- Đã gửi tác động ra ngoài.
- Đang cleanup.
- Không thể hủy an toàn tại thời điểm hiện tại.

Vì vậy, cần phân biệt **cancel requested** với **cancel completed**. Chỉ khi task đã dừng hoặc đã chuyển quyền sử dụng tài nguyên theo hợp đồng mới được thu hồi dữ liệu nó đang dùng.

### 7.3. Borrow count và quiescence

Một owner có thể theo dõi số borrower hoặc đợi trạng thái quiescent (không còn hoạt động truy cập). Khi số borrower về 0 hoặc mọi reader đã rời vùng, tài nguyên mới có thể được thu hồi.

Trong cấu trúc đồng thời hiệu năng cao, kỹ thuật như epoch-based reclamation, hazard pointer hoặc read-copy-update (RCU) được dùng để trì hoãn thu hồi tới khi không còn reader nào có thể giữ tham chiếu cũ.

Các kỹ thuật này không chỉ là allocator. Chúng giải quyết câu hỏi **khi nào chắc chắn không còn luồng nào sử dụng phiên bản cũ**. Chúng đòi hỏi tuân thủ giao thức chặt chẽ; không nên tự xây cơ chế tương tự bằng một bộ đếm không đồng bộ đơn giản.

## 8. Thu hồi bộ nhớ và đóng tài nguyên hệ thống

Không phải mọi thứ cần dọn đều là vùng nhớ.

| Tài nguyên | Hành động kết thúc thường cần | Điều cần xác nhận |
| --- | --- | --- |
| Vùng nhớ heap/region | Release, reset hoặc để GC thu hồi. | Không còn tham chiếu hợp lệ hoặc borrower. |
| File handle | Close. | Không còn thao tác đang dùng; dữ liệu cần ghi đã được flush theo yêu cầu. |
| Socket | Close/shutdown theo giao thức. | Không còn worker ghi/đọc hoặc đã xử lý half-close đúng. |
| Transaction | Commit hoặc rollback. | Trạng thái kết quả đã được xác định. |
| Lock | Unlock hoặc hủy đối tượng đồng bộ sau khi không còn waiter. | Không còn luồng đang chờ hoặc giữ khóa. |
| Timer/callback | Cancel và unregister. | Event loop không còn gọi callback sau khi context bị thu hồi. |
| Thread/task | Request stop/cancel, join hoặc await. | Task thực sự đã kết thúc hoặc không còn truy cập tài nguyên. |
| GPU/device buffer | Chờ fence/synchronize rồi release. | Thiết bị đã hoàn tất truy cập bất đồng bộ. |
| Subscription | Unsubscribe và xử lý event đang bay. | Không còn callback đang chạy hoặc tham chiếu tới subscriber. |

Một GC có thể thu hồi đối tượng wrapper chứa socket nhưng không đảm bảo socket được đóng đúng thời điểm. Ngược lại, đóng socket không tự giải phóng mọi object trong heap đang tham chiếu tới wrapper. Cần tách vòng đời memory object khỏi vòng đời tài nguyên hệ thống.

## 9. Các chiến lược thu hồi và khi nào dùng

| Chiến lược | Ranh giới thu hồi | Điểm mạnh | Hạn chế |
| --- | --- | --- | --- |
| Scope cleanup | Khi rời phạm vi sở hữu. | Xác định và dễ kiểm tra. | Khó nếu dữ liệu thoát scope hoặc task bất đồng bộ còn dùng. |
| Explicit ownership transfer | Khi owner mới kết thúc lifetime. | Quyền sở hữu rõ. | Cần giao thức chuyển giao chính xác. |
| Arena/region reset | Khi phase kết thúc. | Thu hồi hàng loạt, ít thao tác từng object. | Không phù hợp object cần sống qua phase. |
| Reference counting | Khi tham chiếu cuối cùng biến mất. | Có thể thu hồi tương đối kịp thời. | Chu kỳ, contention và thời điểm cập nhật. |
| Garbage collection | Khi object không còn reachable theo mô hình collector. | Giảm cleanup bộ nhớ tường minh. | Thời điểm không xác định; không tự đóng mọi tài nguyên ngoài heap. |
| Component shutdown | Khi thành phần hoàn tất quy trình dừng. | Gom tài nguyên theo service/plugin/session. | Cần drain, cancel và xử lý tác vụ đang chạy. |
| Epoch/hazard/RCU | Khi không còn reader có thể dùng phiên bản cũ. | Phù hợp cấu trúc đọc nhiều, cập nhật đồng thời. | Khó triển khai, cần theo dõi reader/quiescence. |

Một hệ thống có thể kết hợp: scope cleanup đóng transaction; request arena thu hồi dữ liệu tạm; GC thu hồi object còn lại; component shutdown đóng connection pool; OS thu hồi vùng tiến trình khi tiến trình kết thúc.

## 10. Ví dụ tổng hợp: xử lý một request trong service

Giả sử một service nhận request, parse nội dung, gọi dịch vụ phụ thuộc và tạo response. Ta phân chia lifetime:

- **Service lifetime:** listener, thread pool, connection pool, cache cấu hình.
- **Request lifetime:** region chứa cây parse, dữ liệu trung gian và metadata tạm.
- **Call scope:** buffer tạm và lock guard trong từng bước.
- **Async task lifetime:** dữ liệu đã copy hoặc ownership được chuyển cho worker.
- **External resource lifetime:** transaction và socket được commit/close theo giao thức.

### 10.1. Sơ đồ lifetime

```mermaid
flowchart TB
    S["Service starts"] --> SP["Tạo pool, listener, cache"]
    SP --> R["Nhận request"]
    R --> RG["Tạo request region"]
    RG --> C["Các call scope tạm"]
    C --> P["Parse và xử lý"]
    P --> A["Task bất đồng bộ nếu cần"]
    A --> W["Worker dùng dữ liệu đã chuyển/copy"]
    W --> X["Task hoàn tất"]
    X --> RESP["Tạo và gửi response"]
    RESP --> END["Request kết thúc"]
    END --> FREE["Đóng transaction, thu hồi request region"]
    FREE --> R
    SP --> STOP["Service shutdown"]
    STOP --> DRAIN["Drain request và task"]
    DRAIN --> CLEAN["Đóng pool/listener/cache"]
    CLEAN --> DONE["Service stopped"]
```

Sơ đồ chỉ an toàn nếu request không reset region trước khi task hoàn tất hoặc dữ liệu task dùng đã được chuyển sang lifetime dài hơn. Nếu task tiếp tục sau response, task phải sở hữu dữ liệu độc lập với request region.

### 10.2. Bảng ownership

| Tài nguyên | Owner | Người dùng | Mốc thu hồi |
| --- | --- | --- | --- |
| Listener socket | Service | Accept loop | Sau khi ngừng nhận kết nối và accept loop dừng. |
| Connection pool | Service | Request handlers | Sau khi request đang dùng pool hoàn tất. |
| Request region | Request handler | Parser và các bước xử lý đồng bộ | Sau khi mọi borrower kết thúc. |
| Buffer trong call scope | Hàm hiện tại | Chỉ thao tác trong lời gọi | Khi rời scope. |
| Payload của background task | Task/worker sau khi chuyển quyền | Worker | Khi task hoàn tất hoặc bị hủy xác nhận. |
| Transaction | Request hoặc tầng persistence | Các thao tác trong transaction | Commit/rollback trước khi kết thúc request theo hợp đồng. |
| Response buffer | Request hoặc transport layer | Sender | Sau khi sender đã copy hoặc xác nhận gửi xong. |

### 10.3. Các lỗi thiết kế có thể xảy ra

- Reset request region ngay khi handler trả về trong khi worker còn giữ tham chiếu.
- Đóng connection pool trước khi request đang dùng connection hoàn tất.
- Unregister callback nhưng không đợi callback đang chạy kết thúc.
- Hủy task nhưng không chờ task xác nhận dừng rồi giải phóng payload.
- Đóng socket trước khi sender flush dữ liệu cần gửi.
- Cleanup transaction sau khi đã trả thành công dù commit chưa được xác nhận.
- Giữ tham chiếu tới request object trong cache service làm request data sống lâu hơn dự kiến.

Những lỗi này không chỉ là “quên free”. Chúng là sai lệch giữa lifetime thực tế và lifetime mà kiến trúc giả định.

## 11. Xử lý lỗi và cleanup một phần

Khởi tạo hoặc xử lý có thể thất bại giữa chừng. Một quy trình thu hồi tốt cần biết phần nào đã được tạo, phần nào đã chuyển ownership và phần nào đã được đóng.

### 11.1. Cleanup phải tương ứng với bước acquire

| Bước acquire | Cleanup/rollback tương ứng |
| --- | --- |
| Tạo region | Đóng/reset region sau khi borrower kết thúc. |
| Mở file | Đóng file; xóa file tạm nếu hợp đồng yêu cầu. |
| Mở transaction | Commit hoặc rollback theo trạng thái đã biết. |
| Đăng ký callback | Unregister; chờ callback đang chạy nếu cần. |
| Tạo worker | Request stop/cancel và join/await. |
| Mở socket | Shutdown/close theo giao thức. |
| Tạo GPU buffer | Chờ thiết bị không còn truy cập rồi release. |

Không phải mọi cleanup đều luôn thành công. Nếu đóng tài nguyên thất bại, hệ thống cần log/telemetry phù hợp và quyết định có retry, đánh dấu cần can thiệp hay tiếp tục dừng. Không nên bỏ qua lỗi cleanup quan trọng rồi báo thành phần đã dừng sạch.

### 11.2. Cleanup idempotent

Một thao tác cleanup **idempotent** có thể được gọi lặp mà không làm trạng thái hỏng thêm, theo hợp đồng đã định. Ví dụ, đóng một resource wrapper có thể đặt trạng thái closed và bỏ qua lần close sau. Điều này hữu ích khi nhiều đường lỗi cùng dẫn tới cleanup.

Tuy nhiên, không phải API close nào cũng cho phép gọi nhiều lần an toàn. Không nên tự giả định idempotence; nếu cần, xây wrapper có trạng thái và đồng bộ để bảo đảm chỉ một đường thực sự thực hiện thao tác đóng.

### 11.3. Không cleanup khi còn tác vụ dùng tài nguyên

Trình tự an toàn thường là:
1. Chặn việc tạo borrower mới.
2. Gửi tín hiệu dừng tới borrower hiện tại.
3. Chờ xác nhận borrower đã dừng hoặc đã chuyển dữ liệu.
4. Đóng tài nguyên nền.
5. Thu hồi bộ nhớ chứa metadata và cấu trúc quản lý.

Đảo thứ tự có thể khiến task dùng một resource đã đóng hoặc truy cập một object đã bị thu hồi.

## 12. Quan sát và kiểm thử vòng đời thu hồi

Không thể chỉ kiểm tra chương trình kết thúc mà kết luận mọi tài nguyên đã được dọn đúng. Cần kiểm tra theo ranh giới lifetime và những đường đi khác nhau.

### 12.1. Chỉ số có thể quan sát

- Số object hoặc byte sống sau mỗi request/phase.
- Số region đang mở và kích thước đỉnh.
- Số handle, socket, file và subscription đang hoạt động.
- Số task còn chạy sau khi owner bắt đầu shutdown.
- Thời gian drain và thời gian cleanup.
- Số lần cleanup thất bại hoặc retry.
- Số tham chiếu/borrower còn lại trước khi reclaim.
- Bộ nhớ allocator giữ lại so với payload còn sống.

Chỉ số cần được hiểu theo cách đo của runtime. Ví dụ, allocator giữ block trống để tái sử dụng không tự chứng minh object còn sống hoặc có leak.

### 12.2. Ma trận kiểm thử

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Rời scope bình thường | Cleanup được chạy và tài nguyên không còn được dùng sau đó. |
| Thoát scope do lỗi | Các tài nguyên đã acquire được cleanup theo thứ tự phù hợp. |
| Region reset | Không còn tham chiếu hoặc task dùng object trong region. |
| Đối tượng thoát region | Ownership được chuyển/copy trước khi region đóng. |
| Request bị hủy | Task và borrower dừng hoặc chuyển quyền trước khi thu hồi. |
| Component shutdown khi đang bận | Không nhận việc mới; drain hoàn tất hoặc quá hạn theo chính sách. |
| Plugin unload | Callback, thread, timer và tham chiếu tới mã plugin đã được xử lý. |
| Cleanup gọi lặp | Hành vi phù hợp hợp đồng; không double close/release nguy hiểm. |
| Cleanup thất bại | Lỗi được quan sát và trạng thái không báo thành công giả. |
| Process bị kill | Tác động bên ngoài và dữ liệu dở dang được xử lý bởi cơ chế phục hồi. |

### 12.3. Kiểm thử lifetime bằng generation hoặc poison

Trong môi trường thử nghiệm, có thể dùng generation number hoặc đánh dấu vùng đã thu hồi để phát hiện tham chiếu cũ. Ví dụ, mỗi lần reset region tăng generation; handle giữ generation cũ sẽ bị từ chối khi truy cập.

Một số allocator debug có thể ghi pattern vào block đã giải phóng hoặc đặt guard page. Đây là công cụ phát hiện lỗi, không phải cơ chế thay thế ownership. Trong sản phẩm thật, không được dựa vào việc dữ liệu cũ “vẫn còn nguyên” sau release.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Hết scope là mọi đối tượng được tham chiếu đều bị thu hồi." | Chỉ dữ liệu có lifetime gắn với scope đó mới kết thúc; object có thể được chuyển quyền sở hữu hoặc sống lâu hơn. |
| "Region reset luôn an toàn khi hàm tạo region trả về." | Cần bảo đảm không còn borrower hoặc task giữ tham chiếu tới region. |
| "Arena thu hồi bộ nhớ và tự đóng mọi tài nguyên." | Arena thường quản lý vùng nhớ; file, socket, transaction và callback cần cleanup riêng nếu không có hook rõ. |
| "Cancel task nghĩa là task đã dừng." | Cancel request và cancel completion là hai mốc khác nhau. |
| "GC giải quyết mọi vấn đề cleanup." | GC quản lý reachability của object; tài nguyên hệ thống vẫn cần đóng theo giao thức. |
| "Tiến trình chết thì mọi tác động bên ngoài được hoàn tác." | Dịch vụ khác có thể đã nhận và xử lý yêu cầu trước khi tiến trình chết. |
| "Một thành phần đã chuyển sang Stopping thì có thể giải phóng ngay." | Cần drain, đợi borrower/callback/task và dừng nhận việc mới trước. |
| "Đóng tài nguyên một lần ở bất kỳ luồng nào cũng an toàn." | Phải xác định owner và ngăn các luồng khác tiếp tục dùng trong lúc đóng. |
| "Cleanup chỉ cần chạy trên đường thành công." | Lỗi giữa chừng, cancellation và shutdown cũng cần cleanup/rollback. |
| "Allocator giữ bộ nhớ nghĩa là chương trình bị leak." | Allocator có thể giữ block trống để tái sử dụng; cần phân biệt live memory với reserved/committed memory. |

## 14. Bài tập tự kiểm tra

### Bài 1. Scope và lifetime

Một hàm tạo một đối tượng, truyền tham chiếu cho caller rồi trả về. Caller tiếp tục dùng đối tượng.

- Vì sao scope của biến cục bộ kết thúc nhưng object có thể còn sống?
- Ai cần chịu trách nhiệm thu hồi?
- Điều gì xảy ra nếu hàm giải phóng object trước khi trả về?

**Gợi ý:** Scope của tên cục bộ khác lifetime của object. Ownership phải được chuyển cho caller hoặc một owner khác; nếu hàm thu hồi trước, caller nhận tham chiếu không hợp lệ.

### Bài 2. Request region và background task

Một request parse dữ liệu trong region rồi gửi task nền giữ tham chiếu tới cây parse. Handler trả response và reset region ngay.

- Lỗi lifetime nào có thể xảy ra?
- Nêu hai cách thiết kế an toàn.
- Tại sao chỉ enqueue task không kéo dài lifetime?

**Gợi ý:** Worker có thể đọc vùng đã reset. Có thể chờ task trước khi reset, hoặc copy/chuyển dữ liệu sang vùng do task sở hữu. Queue chỉ giữ tham chiếu, không tự giữ vùng nhớ sống.

### Bài 3. Shutdown connection pool

Một service đang dừng nhưng vẫn có request dùng connection pool.

- Vì sao đóng pool ngay có thể gây lỗi?
- Thứ tự shutdown nên như thế nào?
- Điều kiện nào chứng minh pool có thể đóng?

**Gợi ý:** Ngừng nhận request mới, drain request hiện tại, chờ borrower trả connection, rồi đóng pool. Cần có số borrower hoặc tín hiệu quiescence đáng tin cậy.

### Bài 4. Plugin unload

Một plugin đăng ký callback với event loop và tạo một timer. Người quản lý yêu cầu unload plugin.

- Vì sao chỉ bỏ module khỏi registry chưa đủ?
- Cần xử lý callback và timer theo thứ tự nào?
- Khi nào có thể giải phóng mã plugin?

**Gợi ý:** Event loop có thể còn callback đang chạy hoặc timer sẽ gọi mã plugin sau đó. Cần ngừng phát sinh sự kiện, unregister/cancel, đợi callback đang chạy kết thúc, thu hồi object và cuối cùng mới unload mã.

### Bài 5. Cleanup một phần

Một component mở file, tạo worker rồi đăng ký listener; bước đăng ký thất bại.

- Những tài nguyên nào đã được tạo?
- Cleanup theo thứ tự nào?
- Làm sao tránh cleanup nhầm tài nguyên chưa từng được tạo?

**Gợi ý:** Chỉ cleanup file và worker đã acquire thành công. Dừng/join worker trước nếu worker dùng file, sau đó đóng file. Ghi nhận trạng thái từng bước hoặc dùng wrapper có trạng thái.

### Bài 6. GC và socket

Một đối tượng không còn reachable nhưng giữ socket đang mở.

- Vì sao không nên chỉ chờ GC để đóng socket đúng thời điểm?
- Cơ chế nào nên quản lý socket?
- Có thể dùng finalizer như bảo đảm duy nhất không?

**Gợi ý:** Thời điểm GC không xác định và GC thường quản lý bộ nhớ đối tượng chứ không đảm bảo đóng tài nguyên hệ thống theo thời hạn. Owner cần explicit close/dispose hoặc lifecycle cleanup. Finalizer không nên là bảo đảm duy nhất cho tài nguyên cần đóng đúng thời hạn.

## Ghi nhớ

- Thu hồi là làm cho bộ nhớ hoặc tài nguyên không còn được sử dụng hợp lệ để có thể tái sử dụng/đóng theo hợp đồng; nó khác với trả RAM về hệ điều hành và hoàn tác tác động bên ngoài.
- **Scope, lifetime và ownership** là ba khái niệm riêng; hết phạm vi tên không đồng nghĩa mọi đối tượng liên quan bị thu hồi.
- Thu hồi theo scope phù hợp tài nguyên tạm của lời gọi hoặc một owner; cleanup cần bao phủ các đường trả về, lỗi và hủy được hỗ trợ.
- **Arena/region** thu hồi nhiều đối tượng cùng phase; chỉ được reset khi không còn borrower hoặc task dùng tham chiếu bên trong.
- Thu hồi theo component lifecycle cần các bước drain, dừng tác vụ, chờ quiescence, đóng tài nguyên và giải phóng dữ liệu theo thứ tự phụ thuộc.
- Tác vụ bất đồng bộ phải sở hữu hoặc mượn dữ liệu theo hợp đồng; cancel request chưa chứng minh task đã dừng.
- GC có thể thu hồi object nhưng không thay thế việc đóng socket, file, transaction, timer, callback hoặc tài nguyên thiết bị.
- Khi cleanup, thường cần giải phóng tài nguyên phụ thuộc trước tài nguyên nền; cleanup một phần và cleanup lặp phải có hợp đồng rõ.
- Kiểm thử phải bao gồm đường thành công, lỗi giữa chừng, region reset, cancellation, shutdown khi bận và dừng cưỡng bức.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
