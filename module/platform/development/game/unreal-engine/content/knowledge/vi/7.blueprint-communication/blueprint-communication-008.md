# Tránh tìm kiếm toàn bộ Actor liên tục để giải quyết phụ thuộc

> **Trọng tâm:** giải quyết đúng phụ thuộc Blueprint bằng danh tính, phạm vi Hub và phiên phục vụ, thay vì tìm Actor theo lớp trong mỗi lần gọi. **Nguyên tắc cốt lõi:** owner bàn giao tham chiếu hoặc registry có kiểm soát vòng đời; mọi vé phải được kiểm tra trước khi đổi trạng thái, và số lần discovery không được diễn giải thành số đo hiệu năng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tìm một tập Actor theo lớp với giải quyết một phụ thuộc có danh tính và vòng đời cụ thể.
2. Chọn giữa truyền tham chiếu trực tiếp, đăng ký với một registry có phạm vi, và tìm kiếm có giới hạn một lần ở bước khởi tạo.
3. Thiết kế ba luồng Blueprint có cùng hành vi nghiệp vụ để so sánh số lần discovery và số ứng viên do mã của mình kiểm tra.
4. Xử lý đăng ký trùng, hủy đăng ký muộn và cùng một Actor đăng ký lại bằng vé vòng đời mới.
5. Tách trạng thái tham chiếu hợp lệ khỏi trạng thái sẵn sàng phục vụ.
6. Viết ca kiểm thử có kết quả kỳ vọng, rồi thu thập bằng chứng chạy thực tế mà không suy diễn số đếm thành thời gian CPU.

## 1. Bối cảnh và chuẩn bị

Một bảng thông tin trong bảo tàng ảo cần đổi nội dung của đúng một bục trưng bày. Khi người chơi bấm nút, Blueprint tìm tất cả Actor thuộc lớp bục rồi lấy phần tử đầu tiên. Khi có thêm một bục cùng lớp, thao tác có thể tác động nhầm đối tượng. Khi chuyển khu trưng bày bằng streaming, tham chiếu cũ lại không còn đại diện cho đối tượng đang phục vụ.

Đây không chỉ là chuyện làm nhanh một node tìm kiếm. Đây là bài toán giao tiếp Blueprint: **ai biết đối tượng nào cần được gọi, ai cung cấp tham chiếu, và ai thông báo khi phụ thuộc thay đổi?** Một thiết kế tốt chuyển việc tìm kiếm không cần thiết khỏi đường gọi lặp lại, đồng thời vẫn xử lý được thiếu đối tượng, trùng định danh và hết vòng đời.

> Phạm vi thực hành: tạo một bản đồ thử độc lập, chỉ dùng các Actor vô hại điều khiển giá trị nhãn trưng bày. Các con số trong bài là kết quả kỳ vọng suy ra từ luồng Blueprint và dữ liệu đầu vào, không phải số đo tốc độ Unreal Engine. Chưa chạy Editor, PIE, build hay profiler để xác nhận chúng.

Bài hướng tới Blueprint trong Unreal Engine 5.6. Tên nhóm node hoặc giao diện có thể khác giữa các bản. Tài liệu Actor lifecycle, Blueprint Communication và binding ở cuối bài có liên kết cố định về 5.6; các trang API không cố định phiên bản được dùng để đối chiếu ý nghĩa node, không phải bảo đảm rằng ảnh giao diện hiện tại giống hệt 5.6. Trang Maps được dẫn từ 4.27 chỉ hỗ trợ khái niệm khóa/giá trị; hãy kiểm tra thao tác Editor trong bản đang dùng.

Bạn cần biết tạo Blueprint Actor, biến tham chiếu đối tượng, enum, struct, function có execution pin, Branch, Array, Map và Event Dispatcher. Không cần plugin, C++, tải asset bên ngoài hay kết nối mạng.

Tạo bản đồ mới trong thư mục riêng. Không sửa bản đồ hoặc đối tượng đang dùng cho trò chơi chính. Mỗi ca dưới đây bắt đầu từ một lần chạy mới, trừ khi ca đó nói rõ một chuỗi chuyển trạng thái trong cùng lượt.

## 2. Vì sao tìm theo lớp không đủ?

### 2.1. Ba câu hỏi thường bị gộp thành một

Giả sử có ba Actor cùng lớp BP_RG_Endpoint:

| Actor trong Outliner | ConfiguredKey |
|---|---|
| Endpoint_East_A | EAST.BAY_A |
| Endpoint_East_B | EAST.BAY_B |
| Endpoint_West_A | WEST.BAY_A |

Get All Actors Of Class trả về một tập đối tượng thuộc lớp được yêu cầu trong ngữ cảnh World. Node này không tự biết bảng thông tin đang phụ trách EAST.BAY_A. Tên lớp trả lời “loại gì”, không trả lời “cá thể nào”.

Cần tách ba câu hỏi:

- **Danh tính:** đối tượng nào thực hiện vai trò EAST.BAY_A?
- **Sẵn sàng:** đối tượng đã mở phiên phục vụ và hoàn tất cấu hình chưa?
- **Vòng đời:** vé mà client giữ còn thuộc đúng lần đăng ký hiện tại không?

Tham chiếu đối tượng giải quyết việc gọi đến một cá thể. Khóa giải quyết ý nghĩa của cá thể trong phạm vi ứng dụng. Vé vòng đời giải quyết việc cùng cá thể đóng rồi mở lại. Không thể thay cả ba bằng việc lấy Array Get ở chỉ số 0.

### 2.2. Không gán thuật toán nội bộ cho mọi node discovery

Tài liệu GetAllActorsOfClass cảnh báo thao tác có thể chậm khi có nhiều instance của lớp. Tuy nhiên, không nên từ đó khẳng định node này luôn duyệt tuyến tính mọi Actor trong toàn World. Cơ chế nội bộ có thể khác theo API và phiên bản.

Bài này chỉ đếm hai thứ mà đồ thị của ta quyết định được:

- DiscoveryCalls: số lần client gọi node discovery.
- CandidateChecks: số phần tử trong mảng kết quả mà vòng lặp do ta viết đã kiểm tra.

Nếu ba phần tử được trả về và client kiểm tra cả ba, CandidateChecks tăng 3. Đây **không phải** số Actor mà engine đã đi qua bên trong, số phép cấp phát, độ phức tạp thuật toán hay mili giây.

### 2.3. Interface và dispatcher không tự tìm đối tượng

Blueprint Interface mô tả các thao tác chung mà bên nhận hỗ trợ. Nó không cấp tham chiếu đến đúng instance. Đổi Get All Actors Of Class thành Get All Actors With Interface nhưng vẫn tìm trên mọi lần bấm không tự giải quyết danh tính.

Event Dispatcher hữu ích khi bên phát thông báo cho các bên đã đăng ký. Muốn bind, bên nghe vẫn cần biết bên phát. Trong bài, client nhận Hub bằng tham chiếu rồi mới bind sự kiện thay đổi registry.

Cast kiểm tra hoặc chuyển kiểu của một tham chiếu đã có. Nó cũng không phải cơ chế lựa chọn đối tượng theo vai trò.

## 3. Chọn nơi giải quyết phụ thuộc

| Hoàn cảnh | Cách ưu tiên | Điều cần thiết kế thêm |
|---|---|---|
| Hai instance cố định cùng một bản đồ | Owner truyền tham chiếu hoặc gán Instance Editable | Kiểm tra cấu hình và vòng đời |
| Owner vừa Spawn Actor | Giữ Return Value và truyền cho bên dùng | Quy định thời điểm đối tượng sẵn sàng |
| Đối tượng xuất hiện, rời đi hoặc thay thế theo vai trò | Đăng ký/hủy đăng ký với Hub có phạm vi | Khóa, vé vòng đời, sự kiện thay đổi |
| Chỉ có thể suy ra đối tượng từ môi trường lúc mở tính năng | Discovery có lọc một lần, kiểm tra duy nhất | Lỗi thiếu/trùng và quyết định thử lại rõ ràng |
| Công cụ thật sự cần báo cáo toàn bộ tập Actor | Discovery theo yêu cầu của công cụ | Phạm vi và tần suất có chủ đích |

Không cần cấm tuyệt đối discovery hoặc Tick. Một công cụ kiểm kê cần tập đầy đủ là nhu cầu hợp lệ. Một tác vụ chuyển động mỗi frame cũng có lý do riêng. Sai lầm cần tránh là để thao tác giải quyết phụ thuộc không đổi nằm lặp lại trong đường gọi nghiệp vụ, chỉ vì chưa có owner cung cấp tham chiếu.

Trong sản phẩm thật, Hub có thể nằm ở Actor quản lý khu vực hoặc một dịch vụ có vòng đời thích hợp. Bài dùng một Actor Hub được truyền tường minh, không biến nó thành singleton toàn cục và không tự tìm Hub bằng một vòng Get All khác. Đổi tên nơi chứa vòng tìm kiếm không loại bỏ được vòng tìm kiếm đó.

### 3.1. Luồng Registry: giải quyết, gửi và vô hiệu hóa

Sơ đồ mô tả mode Registry của fixture, không phải đồ thị nội bộ engine. Các guard Is Valid và ReadOpenState được triển khai theo execution ở mục 7.4; một nhánh thất bại phải Return, không chảy xuống TrySetValue.

```mermaid
flowchart TD
    A["Owner bàn giao Hub và WantedKey"] --> B["ConfigureRegistry: bind handler, cache rỗng"]
    B --> C["Người gọi chủ động SendValue"]
    C --> D{"Client mở, Hub hợp lệ và đang mở?"}
    D -->|Không| E["Từ chối ở client, không gọi Endpoint"]
    D -->|Có| F{"Đã có CachedTicket?"}
    F -->|Không| G["Hub.Resolve: Find Key rồi xác minh entry"]
    G --> H{"Resolve trả Found?"}
    H -->|Không| E
    H -->|Có| I["Lưu vé gồm Endpoint, Hub, Key, Lease"]
    F -->|Có| J["Tăng CacheHits, giữ vé hiện có"]
    I --> K{"Ticket.Endpoint Is Valid?"}
    J --> K
    K -->|Không| E
    K -->|Có| L["Gọi TrySetValue đúng một lần"]
    L --> M["Endpoint kiểm tra readiness và vé, rồi trả receipt"]
    M --> N["Ghi outcome, Value và counter; không tự replay"]
    E --> N
    B -.-> O["OnRegistryChanged đúng Key hoặc toàn Hub"]
    O --> P["Chỉ xóa cache; chờ yêu cầu mới từ người gọi"]
```

Nhánh sự kiện O–P là đường invalidation riêng, không nối trở lại SendValue. Vì Hub có thể phát sự kiện trước khi OpenEndpoint hoàn tất, handler không Resolve ngay; lần gọi nghiệp vụ kế tiếp mới thử lấy vé. Một cache hit chỉ bỏ Resolve, không bỏ kiểm tra vòng đời ở Endpoint.

## 4. Sản phẩm mẫu: ResolveGallery

### 4.1. Thành phần và cấu hình

Trong /Game/ResolveGallery, tạo:

- E_RG_Mode: ScanEveryRequest, Injected, Registry.
- E_RG_Outcome: Applied, Unchanged, Closed, WrongTicket, InvalidValue, Busy.
- E_RG_ResolveCode: Found, NotFound, Ambiguous, StaleEntry, ClosedHub, InvalidInput.
- ST_RG_Ticket: Endpoint là BP_RG_Endpoint Object Reference; Hub là BP_RG_Hub Object Reference; Key là Name; Lease là Integer.
- ST_RG_Entry: Endpoint cùng kiểu tham chiếu trên; Lease là Integer.
- ST_RG_Receipt: Outcome, EndpointKey, Lease, RequestedValue, ValueAfter, RevisionAfter, RequestCountAfter.
- BP_RG_Hub, BP_RG_Endpoint, BP_RG_Client, BP_RG_Driver.
- Bản đồ L_ResolveGallery.

Một vé rỗng có Endpoint None, Hub None, Key None và Lease 0. Lease dương chỉ có ý nghĩa trong đúng Hub đã cấp nó. Không dùng vé này để lưu save game, truyền qua mạng hoặc so sánh giữa hai World.

Đặt Hub_Main, Client_Main, Driver_Main cùng ba Endpoint trong bảng ở mục 2 vào bản đồ. Mỗi Endpoint nhận ConfiguredHub = Hub_Main bằng trường Instance Editable. Driver giữ tham chiếu tường minh đến Hub, Client và cả ba Endpoint. Không tra cứu các đối tượng này bằng tên Outliner khi chạy.

Một Cube hoặc Text Render để nhìn thấy giá trị là tùy chọn. Giá trị và receipt mới là căn cứ đối chiếu; màu sắc không phải bằng chứng duy nhất.

### 4.2. Khởi tạo có thứ tự, không đoán thứ tự BeginPlay

Chỉ BP_RG_Driver gọi RunSelectedCase từ BeginPlay. Hub, Endpoint và Client không tự mở phiên từ BeginPlay.

Driver thực hiện tuần tự:

```text
Hub.OpenHub
Endpoint_East_A.OpenEndpoint -> yêu cầu Registered, Lease 1
Endpoint_East_B.OpenEndpoint -> yêu cầu Registered, Lease 2
Endpoint_West_A.OpenEndpoint -> yêu cầu Registered, Lease 3
Kiểm tra cả ba thành công
Chạy đúng ca đã chọn
```

Nếu bước tiền điều kiện không đúng, dừng ca với nhãn SetupFailed và ghi kết quả thực tế. Không tiếp tục rồi diễn giải sai là lỗi hiệu năng.

Việc gọi có thứ tự này dành cho fixture. Với đối tượng tải bất đồng bộ, owner cần một bước bàn giao sẵn sàng tương đương. Không suy ra rằng mọi Actor trong trò chơi có một thứ tự BeginPlay cố định giống Driver.

### 4.3. Trạng thái cần tạo

| Blueprint | Biến chính |
|---|---|
| Endpoint | ConfiguredKey, ConfiguredHub, ActiveKey, ActiveHub, CurrentLease, bServing, bChanging, Value, Revision |
| Endpoint | RequestCount, AppliedCount, UnchangedCount, RejectedCount |
| Hub | Entries: Map<Name, ST_RG_Entry>; bHubOpen; bHubRetired; LastIssuedLease; RegistryRevision |
| Hub | RegisterCalls, RemoveCalls, ResolveCalls, MapFindCalls |
| Client | Mode, WantedKey, HubRef, InjectedTicket, CachedTicket, bOpen, bBootstrapAttempted |
| Client | DiscoveryCalls, CandidateChecks, ResolveAttempts, CacheHits, EndpointCommandCalls, ClientRejects |

Mọi counter và Value, Revision khởi tạo bằng 0. Boolean khởi tạo false; tham chiếu None. Endpoint chỉ sao chép ConfiguredKey/ConfiguredHub sang ActiveKey/ActiveHub khi mở thành công. Không cho việc chỉnh cấu hình giữa chừng âm thầm đổi danh tính của một phiên đang mở.

Các đầu ra RegisterResult, RemoveResult, ClientResult, BootstrapResult và OpenHubResult dùng kiểu Name cho các nhãn kết quả được nêu trong đồ thị. Các nhãn trong E_RG_ResolveCode và E_RG_Outcome dùng đúng enum tương ứng. Các nhánh phải có Return rõ ràng, không nối tiếp xuống nhánh thành công sau khi từ chối.

Hub có OnRegistryChanged với ChangedKey kiểu Name và RegistryRevision kiểu Integer. ChangedKey = None được quy ước là thay đổi toàn Hub. Đây là quy ước của fixture, không phải hành vi tự có của Unreal Engine.

Dùng function có execution pin cho các truy vấn cần chụp một snapshot. Lưu kết quả một lần vào biến cục bộ trước khi dùng nhiều nhánh. Đừng đặt những truy vấn có đếm hoặc ghi trạng thái vào pure function rồi suy đoán số lần đánh giá.

## 5. Đồ thị Endpoint: đối tượng tự bảo vệ hợp đồng

### 5.1. Hai truy vấn và một quy tắc kiểm tra

Describe trả về Ready, Key, Hub, Lease. Khởi tạo đầu ra false/None/None/0. Chỉ nếu bServing = true, ActiveHub Is Valid qua execution và ActiveHub.ReadOpenState trả true, đặt Ready = true và trả các trường Active tương ứng. Function không đổi counter.

DescribeRegistrationInputs trả về Opening = bChanging AND NOT bServing, ActiveKey và ActiveHub. Hub dùng truy vấn này để chỉ nhận đăng ký đang được chính Endpoint mở, thay vì nhận cấu hình tùy ý từ người gọi.

Hub có ReadOpenState trả về bHubOpen, không tìm Map và không đổi counter. Khi cần gọi function trên một Object Reference, đi qua nhánh execution của Is Valid trước. Toán tử Boolean gộp không thay thế việc chặn execution trước một dereference.

Is Valid kiểm tra tham chiếu có dùng được theo nghĩa node. Nó không chứng minh đúng Key, đúng Lease, đúng Hub hay sẵn sàng phục vụ. Các kiểm tra đó là hợp đồng của bài.

### 5.2. OpenEndpoint

Tạo function có đầu ra RegisterResult và Ticket, với luồng:

1. Gán Ticket rỗng. Nếu bServing đang true, trả AlreadyRegistered và vé hiện tại; không gọi Hub lần nữa.
2. Nếu bChanging, ConfiguredKey là None hoặc ConfiguredHub không Is Valid, trả lỗi và giữ trạng thái đóng.
3. Đặt bChanging = true; ActiveKey = ConfiguredKey; ActiveHub = ConfiguredHub.
4. Gọi ActiveHub.RegisterEndpoint(ActiveKey, Self).
5. Nếu kết quả là Registered hoặc AlreadyRegistered, có Lease > 0, lưu CurrentLease và đặt bServing = true. Trả vé gồm Self, ActiveHub, ActiveKey, CurrentLease.
6. Nếu thất bại, xóa ActiveKey, ActiveHub và CurrentLease; bServing vẫn false.
7. Đặt bChanging = false trước khi Return trên cả hai nhánh sau lời gọi Hub.

Hub có thể phát OnRegistryChanged trong RegisterEndpoint trước khi bước 5 chạy. Vì vậy callback của client **chỉ xóa cache**, không resolve ngay hoặc tự gửi lệnh. Lệnh tiếp theo chạy sau khi OpenEndpoint đã hoàn tất mới lấy vé. Đây là ranh giới điều phối cần ghi thành hợp đồng, không phải giả định thứ tự subscriber.

### 5.3. TrySetValue

Đầu vào: ExpectedHub, ExpectedKey, ExpectedLease, NewValue. Đầu ra: ST_RG_Receipt.

Tăng RequestCount ngay khi function thực sự được gọi. Khởi tạo receipt từ trạng thái hiện tại; sau mỗi nhánh hoàn thành, chụp lại đầy đủ trường After.

Thứ tự nhánh:

```text
RequestCount += 1
Nếu bServing false:
    Reject(Closed)
Nếu ActiveHub không Is Valid:
    Reject(Closed)
Gọi ActiveHub.ReadOpenState
Nếu Hub không mở:
    Reject(Closed)
Nếu bChanging:
    Reject(Busy)
Nếu ExpectedHub != ActiveHub hoặc ExpectedKey != ActiveKey hoặc ExpectedLease != CurrentLease:
    Reject(WrongTicket)
Nếu NewValue < 0 hoặc NewValue > 5:
    Reject(InvalidValue)
Nếu NewValue == Value:
    UnchangedCount += 1
    Return receipt(Unchanged)
bChanging = true
Value = NewValue
Revision += 1
AppliedCount += 1
Chụp receipt(Applied)
bChanging = false
Return receipt
```

Reject là nhánh hoặc function riêng tăng RejectedCount rồi điền receipt, không gọi lại TrySetValue. Không đặt latent node hoặc phát dispatcher bên trong đoạn thay đổi Value của fixture. Busy là guard để việc mở rộng sau này không vô tình tái nhập đoạn đang đổi trạng thái; không phải tuyên bố Blueprint Actor chạy đa luồng.

Bất biến sau mỗi lệnh:

```text
RequestCount = AppliedCount + UnchangedCount + RejectedCount
Revision = số lần Value thực sự thay đổi trong phiên fixture đang xét
```

Một lần client bị từ chối trước khi gọi Endpoint không làm tăng RequestCount. Phải giữ riêng hai loại từ chối để không che lỗi giải quyết phụ thuộc.

### 5.4. CloseEndpoint và EndPlay

CloseEndpoint phải có thể gọi lặp an toàn:

1. Chụp OldHub, OldKey và OldLease.
2. Đặt bServing = false trước; xóa ActiveHub, ActiveKey, CurrentLease.
3. Nếu OldHub Is Valid và OldLease > 0, gọi OldHub.RemoveExact(OldKey, Self, OldLease).
4. Không tự đăng ký lại, không tìm Hub khác và không gửi lại lệnh.
5. Gọi lại khi đã đóng không tạo RemoveExact thứ hai.

Event EndPlay gọi cùng CloseEndpoint. EndPlay bao phủ nhiều lý do rời cuộc chơi, không chỉ Destroy Actor. Không dùng thời điểm garbage collection làm tín hiệu duy nhất để hủy đăng ký. Khi cùng object được dùng lại sau khi đóng, nó phải nhận vé mới, kể cả Is Valid vẫn true.

Việc đóng phiên không tự đặt Value và Revision về 0. Mỗi ca bắt đầu lượt mới nên chúng ban đầu bằng 0; nếu ứng dụng muốn xóa giá trị khi mở lại, cần quy định riêng, không ngầm dựa vào EndPlay.

## 6. Đồ thị Hub: giải quyết theo khóa, không quét lại thế giới

### 6.1. Mở, đóng và phát thông báo

OpenHub kiểm tra bHubRetired trước: nếu true, trả Retired và không mở lại. Nếu đang mở, trả AlreadyOpen và không reset Map hoặc bộ cấp Lease. Ở lần mở đầu của fixture, Entries rỗng, LastIssuedLease = 0, bHubRetired = false và bHubOpen được đặt true; trả Opened.

Không tái sử dụng cùng Hub sau khi đã đóng: fixture quy định CloseHub kết thúc vĩnh viễn scope đó. Nếu cần một scope mới, owner tạo và truyền Hub mới. Trong cùng Hub đang mở, LastIssuedLease không reset khi Endpoint đóng/mở lại. Vé còn chứa Hub để không nhầm phiên thuộc hai Hub khác nhau. Fixture dừng cấp vé khi đạt 1.000.000 và trả LeaseLimit thay vì tràn hoặc quay vòng. Đây là giới hạn nhân tạo của bài tập, không phải giới hạn engine.

CloseHub:

- Nếu đã đóng, không làm thêm.
- Đặt bHubOpen = false và bHubRetired = true trước.
- Clear Entries, tăng RegistryRevision một lần.
- Phát OnRegistryChanged(None, RegistryRevision).
- Không Destroy các Endpoint, không tự mở lại chúng.
- Event EndPlay gọi cùng CloseHub.

Endpoint.TrySetValue vẫn kiểm tra ReadOpenState nên một vé trực tiếp không tiếp tục đổi dữ liệu sau khi Hub đã đóng, dù đối tượng Endpoint còn tồn tại. Scope Hub đã đóng không được mở lại trong fixture. Để chuyển scope, owner đóng từng Endpoint, cấp cấu hình Hub mới rồi mở lại; các vé cũ vẫn mang Hub cũ và không được chấp nhận.

### 6.2. RegisterEndpoint(Key, Endpoint)

Đầu ra RegisterResult và Lease; Lease mặc định 0.

```text
RegisterCalls += 1
Nếu Hub đang đóng -> ClosedHub
Nếu Key là None hoặc Endpoint không Is Valid -> InvalidInput
Gọi Endpoint.DescribeRegistrationInputs một lần
Yêu cầu Opening true, ActiveHub == Self và ActiveKey == Key
Nếu không thỏa -> InvalidInput
MapFindCalls += 1; dùng Find để lấy entry nếu Key đã có
Nếu Entries đã có Key:
    Nếu Endpoint trong entry == Endpoint đầu vào:
        AlreadyRegistered, trả Lease đã lưu
    Ngược lại:
        DuplicateKey, không ghi đè
Nếu LastIssuedLease >= 1000000 -> LeaseLimit
LastIssuedLease += 1
Entries.Add(Key, {Endpoint, LastIssuedLease})
RegistryRevision += 1
Phát OnRegistryChanged(Key, RegistryRevision)
Return Registered và LastIssuedLease
```

Ở nhánh có sẵn, việc so sánh là danh tính tham chiếu, không gọi function trên entry cũ. Nếu entry cũ stale, không mặc nhiên đè bằng người đăng ký mới. Owner phải xác minh và đóng phiên cũ. “Người đến sau thắng” có thể giấu cấu hình trùng và làm client chuyển mục tiêu không báo trước.

Map chỉ lưu một entry cho một Key. Nó không tự thực thi luật DuplicateKey. Chính nhánh kiểm tra trước Add mới giữ được hợp đồng không ghi đè.

### 6.3. RemoveExact(Key, Endpoint, Lease)

```text
RemoveCalls += 1
Nếu Hub đóng -> ClosedHub
MapFindCalls += 1
Find Key trong Entries
Nếu không tìm thấy -> NotCurrent
Nếu Endpoint trong entry != Endpoint đầu vào -> NotCurrent
Nếu Lease <= 0 hoặc Lease trong entry != Lease đầu vào -> NotCurrent
Remove Key
RegistryRevision += 1
Phát OnRegistryChanged(Key, RegistryRevision)
Return Removed
```

Đây là phép “xóa nếu vẫn là đúng đăng ký cũ”. Không dereference Endpoint đầu vào hoặc entry để thực hiện phép so sánh. Một callback hủy đăng ký muộn của vật cũ không được xóa entry đang thuộc vật thay thế.

Lease không phải token bảo mật và giao thức này không cung cấp quyền truy cập cho mạng. Trong fixture, các Actor được phối hợp đều là mã cùng ứng dụng; mục tiêu là tránh lỗi vòng đời.

### 6.4. Resolve(Key)

Đầu ra ResolveCode và Ticket rỗng mặc định:

1. Tăng ResolveCalls.
2. Nếu Hub đóng, trả ClosedHub; nếu Key None, trả InvalidInput.
3. Tăng MapFindCalls đúng một lần rồi dùng Find.
4. Không có entry: NotFound.
5. Có entry nhưng Endpoint không Is Valid: StaleEntry.
6. Có entry và Endpoint Is Valid: gọi Describe một lần, chụp đầu ra.
7. Nếu Ready false, Key khác yêu cầu, Hub khác Self, Lease không dương hoặc Lease khác entry: StaleEntry.
8. Nếu tất cả đúng: Found và Ticket gồm Endpoint đã lưu, Hub = Self, Key yêu cầu và Lease đã xác minh.

Resolve không tự dọn entry và không gọi discovery khi lỗi. NotFound nói rằng hiện không có đăng ký; StaleEntry nói rằng dữ liệu đăng ký đang mâu thuẫn. Hai lỗi này cần cách điều tra khác nhau.

Nếu Blueprint Find trả struct theo giá trị, ghi lại vào Map khi thực sự muốn cập nhật. Trong Resolve, chỉ đọc nên không cần ghi. Tránh nhầm sửa biến cục bộ với cập nhật entry gốc.

## 7. Ba client, một hợp đồng nghiệp vụ

Thực hành dùng một BP_RG_Client chạy từng Mode độc lập. Ngoài cơ chế lấy Ticket, SendValue và TrySetValue phải giữ cùng luật để phép so sánh có nghĩa.

### 7.1. Đường gửi chung

SendValue(NewValue) có đầu ra ClientResult và Receipt. Khởi tạo mọi đầu ra trước Branch.

- Nếu bOpen false: ClientRejects tăng 1, trả ClientClosed, không gọi Endpoint.
- Lấy Ticket theo Mode như dưới đây.
- Nếu không có đúng một Ticket được chấp nhận: ClientRejects tăng 1; trả lỗi giải quyết phụ thuộc; không gọi Endpoint.
- Nếu Ticket.Endpoint không Is Valid: xóa CachedTicket nếu có, tăng ClientRejects, trả InvalidReference.
- Nếu hợp lệ: tăng EndpointCommandCalls và gọi TrySetValue(Ticket.Hub, Ticket.Key, Ticket.Lease, NewValue) đúng một lần.
- Với receipt Closed hoặc WrongTicket, xóa cache để lần gửi sau phải giải quyết lại. Không gửi lại chính NewValue ngay trong lần gọi hiện tại.

Giới hạn “một SendValue gọi nhiều nhất một TrySetValue” quan trọng khi thay lệnh gán nhãn bằng thao tác không lặp an toàn, chẳng hạn thêm một item. Một lỗi giải quyết phụ thuộc không cho phép lén gửi lệnh hai lần.

### 7.2. Mode ScanEveryRequest: bản đối chiếu cố ý lặp discovery

ConfigureScan(WantedKey) đóng client cũ, đặt Mode và Key, rồi mở client mới. Mỗi SendValue làm:

```text
DiscoveryCalls += 1
Get All Actors Of Class(BP_RG_Endpoint)
Candidates = mảng Ticket rỗng
For Each phần tử trong mảng kết quả:
    CandidateChecks += 1
    Nếu phần tử Is Valid:
        Describe một lần
        Nếu Ready và Key == WantedKey:
            Add Ticket {Endpoint, Hub từ Describe, Key, Lease} vào Candidates
Kết thúc toàn bộ vòng lặp
Nếu Candidates.Length == 0 -> NotFound
Nếu Candidates.Length > 1 -> Ambiguous
Nếu Candidates.Length == 1 -> dùng Ticket duy nhất
```

Luồng này cố ý duyệt hết mảng trả về để phát hiện trùng vai trò. Không Break ở đối tượng đầu tiên, không phụ thuộc thứ tự mảng. Bộ lọc theo World hiện tại và WantedKey là phạm vi của mode này; nếu kiến trúc cho phép cùng Key ở hai Hub trong cùng World, cần thêm DesiredHub được owner truyền vào bộ lọc, hoặc xem kết quả là Ambiguous và từ chối.

Không thể mặc nhiên coi mọi instance cùng lớp là sẵn sàng. Trong ca bootstrap, ba Actor đã tồn tại nhưng chưa mở phiên nên không có ứng viên Ready nào.

### 7.3. Mode Injected: owner bàn giao vé

ConfigureDirect(Ticket):

1. CloseClient trước để dọn binding cũ.
2. Kiểm tra Endpoint Is Valid rồi Describe một lần.
3. Yêu cầu Ready, Key, Hub và Lease trùng Ticket; kiểm tra Hub Is Valid qua execution rồi ReadOpenState true.
4. Lưu InjectedTicket, WantedKey, Mode = Injected, bOpen = true.
5. Nếu không thỏa, giữ client đóng và trả ConfigurationRejected.

SendValue dùng thẳng InjectedTicket. Không gọi discovery hoặc Hub.Resolve. Một Describe ở bước cấu hình là chi phí có thật, phải ghi riêng; nó không nằm trong số đếm của đoạn năm lệnh được dùng để đối chiếu.

Truyền tham chiếu không miễn kiểm tra vòng đời. Trước mỗi gọi, Is Valid bảo vệ dereference; Endpoint tự kiểm tra Hub và vé của mình. Nếu owner muốn theo dõi thay thế tự động, nó phải bàn giao vé mới hoặc dùng cơ chế registry, không thêm fallback quét thế giới vào Injected.

### 7.4. Mode Registry: cache có cơ chế vô hiệu hóa

ConfigureRegistry(Hub, WantedKey):

1. CloseClient, kiểm tra Hub Is Valid và ReadOpenState true; Key không None.
2. Lưu HubRef, WantedKey, Mode = Registry, CachedTicket rỗng.
3. Bind đúng handler HandleRegistryChanged của client vào Hub.OnRegistryChanged.
4. Đặt bOpen = true. Chưa Resolve ở bước này.

Mỗi SendValue trong mode này:

- Kiểm tra HubRef Is Valid qua execution; nếu sai, xóa cache và từ chối.
- Gọi ReadOpenState; nếu Hub đóng, xóa cache và từ chối.
- Nếu CachedTicket rỗng: ResolveAttempts tăng 1; gọi Hub.Resolve một lần; chỉ Found mới được lưu vào cache.
- Nếu CachedTicket đã có: CacheHits tăng 1. Cache hit nghĩa là tránh Resolve, không có nghĩa mọi kiểm tra đã bị bỏ.
- Đi tiếp qua đường gửi chung. Endpoint vẫn có quyền trả WrongTicket hoặc Closed.

HandleRegistryChanged(ChangedKey, Revision):

```text
Nếu ChangedKey là None hoặc ChangedKey == WantedKey:
    CachedTicket = vé rỗng
Không Resolve
Không SendValue
Không tự gọi lại dữ liệu của lệnh cũ
```

CloseClient đặt bOpen false trước, unbind **đúng handler này** khỏi Hub cũ nếu Hub còn hợp lệ, rồi xóa HubRef, InjectedTicket và CachedTicket. Không dùng Unbind All Events để dọn riêng mình vì có thể gỡ cả subscriber khác. Event EndPlay gọi CloseClient.

### 7.5. Discovery một lần có phạm vi

Nếu không có owner biết sẵn Endpoint, thêm TryBootstrapOnce, độc lập với ba mode đối chiếu:

1. Nếu bBootstrapAttempted true: trả AlreadyAttempted, không discovery.
2. Đặt bBootstrapAttempted = true trước khi tìm.
3. Thực hiện cùng vòng discovery có lọc và kiểm tra duy nhất ở mục 7.2.
4. Chỉ khi đúng một ứng viên mới gọi ConfigureDirect.
5. Thiếu hoặc trùng: giữ client đóng và trả lỗi. Không đặt Timer hoặc Tick tự gọi lại.

bBootstrapAttempted thuộc phiên mở tính năng, không bị reset bởi từng SendValue hay CloseClient thông thường. BeginNewBootstrapSession chỉ được owner gọi khi client đã đóng và có quyết định mở một phiên mới. Function này mới đặt bBootstrapAttempted = false.

Nếu owner vừa nhận được tham chiếu chính xác từ quá trình spawn hoặc load, hãy ConfigureDirect thay vì tìm lại. “Một lần” không có nghĩa chấp nhận khởi tạo sai; nó có nghĩa quyết định thử lại là một sự kiện có chủ đích và có thể quan sát.

## 8. Bộ ca kiểm thử độc lập

### 8.1. R1–R3: cùng năm lệnh và cùng kết quả nghiệp vụ

Mỗi ca chạy lại baseline với ba Endpoint. Client chọn EAST.BAY_A. Đối với R2, Driver lấy vé từ OpenEndpoint của Endpoint_East_A để ConfigureDirect; đối với R3, ConfigureRegistry bằng Hub_Main và cùng Key.

Gửi tuần tự các giá trị 2, 2, 5, -1, 4. Đừng gửi cả mảng vào nhiều nhánh cùng lúc; dùng chuỗi execution hoặc vòng lặp đồng bộ trên Driver.

| Lần gọi | NewValue | Outcome kỳ vọng | ValueAfter | RevisionAfter |
|---|---:|---|---:|---:|
| 1 | 2 | Applied | 2 | 1 |
| 2 | 2 | Unchanged | 2 | 1 |
| 3 | 5 | Applied | 5 | 2 |
| 4 | -1 | InvalidValue | 5 | 2 |
| 5 | 4 | Applied | 4 | 3 |

Kết thúc mỗi ca, Endpoint_East_A phải có RequestCount 5, AppliedCount 3, UnchangedCount 1, RejectedCount 1. Hai Endpoint còn lại đều RequestCount 0.

| Counter chỉ trong đoạn năm lệnh | R1: ScanEveryRequest | R2: Injected | R3: Registry |
|---|---:|---:|---:|
| DiscoveryCalls | 5 | 0 | 0 |
| CandidateChecks | 15 | 0 | 0 |
| ResolveAttempts ở client | 0 | 0 | 1 |
| CacheHits ở client | 0 | 0 | 4 |
| EndpointCommandCalls | 5 | 5 | 5 |
| ClientRejects | 0 | 0 | 0 |
| Hub.ResolveCalls tăng thêm | 0 | 0 | 1 |
| Hub.MapFindCalls tăng thêm | 0 | 0 | 1 |

Chụp counter Hub ngay sau setup và trừ snapshot đó ở cuối đoạn đo. Register/Remove cũng có thể dùng thao tác Map, nhưng chúng không thuộc đoạn năm lệnh. Không trộn chi phí khởi tạo của mode này với chi phí gửi của mode khác.

CandidateChecks = 15 ở R1 vì mỗi lần mảng kết quả gồm đúng ba Endpoint và vòng lặp kiểm tra cả ba: 5 × 3. Đây là phép đếm từ fixture, không phải tốc độ đo được hoặc cam kết rằng engine xử lý đúng 15 bước nội bộ.

### 8.2. R4: thay đối tượng và chống hủy đăng ký muộn

Chạy baseline và ConfigureRegistry:

1. Client.SendValue(2): Endpoint_East_A nhận lệnh, Value 2, Revision 1, Lease 1.
2. Giữ OldTicket làm dữ liệu thử. Gọi Endpoint_East_A.CloseEndpoint. Registry xóa Key và client xóa cache.
3. Client.SendValue(3) trong khoảng trống: NotFound; ClientRejects tăng 1; không Endpoint nào nhận lệnh mới.
4. Tạo một BP_RG_Endpoint thay thế có cùng ConfiguredKey và Hub; mở phiên. Vì các Lease 1, 2, 3 đã cấp, vật thay thế nhận Lease 4.
5. Client.SendValue(4): resolve lại và gọi vật thay thế; nó có Value 4, Revision 1, RequestCount 1.
6. Driver cố gọi RemoveExact bằng OldTicket: kết quả NotCurrent; entry Lease 4 phải còn.
7. Driver.Resolve để xác minh entry hiện tại trả Found, đúng vật thay thế và Lease 4.

Client có ResolveAttempts 3, EndpointCommandCalls 2, ClientRejects 1. Hub.RemoveCalls tăng 2: một lần từ CloseEndpoint và một lần cố xóa muộn. Lần Resolve cuối của Driver là phép kiểm chứng bổ sung, không tính vào ResolveAttempts của client.

Vật cũ không cần bị Destroy để ca này có ý nghĩa. Đóng phiên đã đủ làm vé cũ hết hiệu lực.

### 8.3. R5: trùng khóa không ghi đè

Bắt đầu baseline rồi tạo Duplicate_East_A có cùng Key và Hub. OpenEndpoint của nó phải trả DuplicateKey. Nó vẫn bServing false, Lease 0; entry gốc vẫn trỏ Endpoint_East_A với Lease 1.

LastIssuedLease vẫn 3, RegistryRevision vẫn 3 sau lần đăng ký bị từ chối. Gửi một lệnh registry và kiểm tra chỉ Endpoint_East_A nhận.

Không dùng ca này để khẳng định scan phải Ambiguous: bản sao đăng ký thất bại nên chưa Ready. Muốn thử nhánh Ambiguous độc lập, dùng mảng Ticket thử trong một function chọn ứng viên tách riêng hoặc thiết lập hai scope hợp lệ mà bộ lọc thiếu scope. Đừng phá hợp đồng đăng ký chỉ để tạo kết quả giả.

### 8.4. R6: phân biệt thiếu, vé cũ và entry stale

Đây là ba lượt riêng, không cộng dồn counter:

- **R6A:** Registry client dùng EAST.BAY_Z chưa đăng ký. Kết quả NotFound, EndpointCommandCalls 0, ClientRejects 1 và DiscoveryCalls 0.
- **R6B:** Giữ vé Lease 1 của Endpoint_East_A. Đóng rồi mở lại chính Actor đó sau baseline; nó nhận Lease 4. Gọi TrySetValue bằng vé cũ: WrongTicket; Value và Revision không đổi; RejectedCount tăng 1. Nếu gọi khi Actor còn đang đóng thì kết quả phải Closed, không phải WrongTicket.
- **R6C:** Trên bản đồ thử riêng, dùng một helper chỉ dành kiểm thử để đặt entry có Lease khác Lease mà Describe trả về. Resolve phải trả StaleEntry, vé đầu ra rỗng, không tự discovery và không tự xóa entry. Gỡ helper khỏi Blueprint dùng trong sản phẩm.

R6C kiểm tra một bất biến bị phá có chủ đích. Nó không mô tả một đường nghiệp vụ được phép gọi thường xuyên.

### 8.5. R7: bootstrap thất bại không biến thành tìm liên tục

Chỉ mở Hub, chưa mở ba Endpoint; cả ba Actor đã tồn tại.

1. TryBootstrapOnce: một discovery, ba CandidateChecks, NotFound vì chưa ai Ready.
2. Mở lần lượt ba Endpoint.
3. TryBootstrapOnce lần nữa trong cùng phiên: AlreadyAttempted; counter vẫn 1 và 3.
4. Owner xác nhận mở phiên mới khi client đóng, gọi BeginNewBootstrapSession rồi TryBootstrapOnce: Found; tổng counter thành 2 và 6.
5. SendValue(2) dùng vé injected; EndpointCommandCalls tăng 1, không discovery thêm.

Đây là ví dụ về tần suất gắn với quyết định vòng đời, không gắn với số frame chờ đối tượng xuất hiện.

### 8.6. R8: dọn một subscriber không phá client khác

Thêm Secondary_Client được ConfigureRegistry cùng Key:

1. Main.SendValue(1), rồi Secondary.SendValue(2).
2. Main.CloseClient: chỉ unbind handler của Main.
3. Endpoint_East_A.CloseEndpoint: Secondary phải được invalidation; Main không còn nhận callback.
4. Secondary.SendValue(3): NotFound, không gửi đến Endpoint.
5. Gọi thử Main.SendValue(4) khi đã đóng: ClientClosed, không gửi đến Endpoint.

Trước khi đóng Endpoint, nó có Value 2, Revision 2 và RequestCount 2. Secondary có ResolveAttempts 2, EndpointCommandCalls 1, ClientRejects 1. Main có EndpointCommandCalls 1; bước 5 chỉ làm ClientRejects của Main tăng.

Không yêu cầu một thứ tự gọi subscriber cụ thể. Chỉ kiểm tra bên đã unbind không còn hành vi nhận thông báo và bên còn bind vẫn làm đúng hợp đồng.

## 9. Streaming, thay đổi phạm vi và tình huống thực tế

### 9.1. Tham chiếu được cache không thay thế quản lý vòng đời

Actor có thể rời gameplay do level transition, streaming hoặc nhiều lý do khác. Actor lifecycle của Epic nêu EndPlay không đồng nghĩa lúc nào object cũng đã bị garbage collection; trong một số hoàn cảnh đối tượng có thể quay lại thay vì được tạo mới. Vì vậy, chỉ hỏi Is Valid là chưa đủ.

Trong fixture, CloseEndpoint chặn phục vụ rồi hủy đăng ký bằng đúng vé. Endpoint quay lại phải mở phiên mới. Client nhận sự kiện chỉ xóa cache và đợi yêu cầu mới. Không tự phát lại lệnh đã từ chối trong khoảng trống.

| Sự kiện | Trách nhiệm của owner/Endpoint | Hành vi client |
|---|---|---|
| Chưa có đối tượng | Chưa đăng ký; báo trạng thái chưa sẵn sàng | Từ chối có lý do, không quét mỗi Tick |
| Đối tượng sẵn sàng | Mở phiên và đăng ký | Resolve ở yêu cầu kế tiếp |
| Stream out hoặc đóng tính năng | Chặn phục vụ rồi RemoveExact | Invalidate cache |
| Cùng object mở lại | Nhận Lease mới | Vé cũ không được chấp nhận |
| Vật thay thế cùng Key | Đăng ký sau khi phiên cũ đã đóng | Dùng vé mới, không replay lệnh cũ |
| Hub hết phạm vi | Đóng vĩnh viễn phiên Hub và thông báo | Xóa vé, dừng phục vụ qua Hub đó |

Nếu bổ sung ca streaming, tạo bản đồ riêng và ghi rõ đang dùng kiến trúc nào. Level Streaming truyền thống và World Partition không có cùng thao tác bố trí hoặc tải. Không sao chép mù một hướng dẫn menu giữa hai hệ thống.

Kế hoạch kiểm tra mở rộng:

1. Chọn và ghi phiên bản engine, loại World và cách owner nhận sự kiện sẵn sàng.
2. Truyền Hub có phạm vi phù hợp cho khu vực được tải; không tìm Hub từ Tick.
3. Khi Endpoint tham gia gameplay, owner mở phiên sau khi cấu hình hoàn tất.
4. Khi rời, chạy cùng CloseEndpoint/EndPlay.
5. Gửi yêu cầu trong khoảng trống để kiểm tra từ chối.
6. Cho khu vực quay lại; xác minh đúng khóa, Hub, Lease mới rồi mới gửi yêu cầu mới.

Trạng thái của mở rộng này là **NOT RUN**. Không coi dãy bước trên là bằng chứng rằng một cấu hình streaming cụ thể đã được kiểm thử.

### 9.2. Đừng kéo phạm vi registry vượt vòng đời mà nó hiểu

Một Hub theo khu trưng bày không tự trở thành registry của mọi World, PIE instance hoặc phiên mạng. Không cache một Actor thuộc World cũ trong đối tượng sống lâu rồi bỏ qua chuyển World.

Với multiplayer, local reference và thứ tự đăng ký trong một máy không đủ thiết kế authority, replication hoặc readiness của máy khác. Bài này không xác nhận hành vi mạng. Cần hợp đồng riêng cho việc ai tạo đối tượng, ai được đổi trạng thái và client nào thấy nó lúc nào.

## 10. Đếm thao tác đúng và đo hiệu năng đúng

### 10.1. Phép đếm thuộc lớp mã ứng dụng

Với Q lần discovery và số phần tử trả về lần i là K_i, vòng lặp kiểm tra toàn bộ mảng có:

```text
CandidateChecks = tổng K_i với i từ 1 đến Q
Nếu mọi K_i đều bằng K:
CandidateChecks = Q × K
```

Ví dụ giả định có 120 yêu cầu và mỗi discovery trả về đúng ba Endpoint thì vòng lặp của client kiểm tra 360 ứng viên. Không được viết “360 Actor scan nội bộ”, “120 frame” hoặc “tiết kiệm 360 ms” từ dữ kiện đó.

Registry dời một phần công việc sang đăng ký/hủy đăng ký và xử lý thông báo. Injected dời công việc sang owner và bước bàn giao. Cả hai không làm chi phí bằng 0; chúng làm cơ chế giải quyết phụ thuộc rõ ràng hơn và tránh discovery không cần thiết trên đường gọi ổn định.

Đừng quảng cáo “Map luôn O(1), vì vậy chắc chắn nhanh hơn X lần” như kết quả của bài. Node Blueprint, kiểm tra, cấp phát, số lượng Actor, build và nền tảng đều có thể ảnh hưởng số đo thực. Chỉ đếm được một Find trong đoạn R3 không chứng minh toàn đường gọi chỉ có một thao tác máy.

### 10.2. Nếu cần đo thời gian thật

Ghi một phiếu chạy tối thiểu:

- Phiên bản engine, cấu hình build và nền tảng đích.
- Số Actor, số client, số yêu cầu và chuỗi giá trị giống nhau giữa các mode.
- Mốc bắt đầu/kết thúc đoạn workload; setup và teardown được báo riêng.
- Cách lấy trace hoặc profiler, cách lặp lại và số lượt chạy.
- Có hay không Print String/debug drawing; giữ điều kiện quan sát tương đương.
- Đối chiếu outcome, Value và Revision trước khi so thời gian.

Không chấp nhận một mode nhanh chỉ vì nó gửi nhầm đối tượng, bỏ kiểm tra trùng hoặc bỏ nửa lệnh. Trước tiên phải cùng kết quả nghiệp vụ, sau đó mới bàn chênh lệch thời gian.

## 11. Artifact bàn giao và tiêu chí chấp nhận

### 11.1. Manifest kỳ vọng của fixture

Lưu kết quả thực tế ở một bản ghi khác; không thay null bằng giá trị kỳ vọng rồi gọi đó là kết quả chạy.

```json
{
  "fixture": "ResolveGallery",
  "map": "L_ResolveGallery",
  "engineBaseline": "UE 5.6",
  "scope": "single-player, one World, one explicitly injected Hub",
  "workload": [2, 2, 5, -1, 4],
  "expected": {
    "targetKey": "EAST.BAY_A",
    "initialLease": 1,
    "outcomes": ["Applied", "Unchanged", "Applied", "InvalidValue", "Applied"],
    "finalValue": 4,
    "finalRevision": 3,
    "targetRequestCount": 5,
    "appliedCount": 3,
    "unchangedCount": 1,
    "rejectedCount": 1,
    "otherEndpointsRequestCount": 0,
    "scan": {"discoveryCalls": 5, "candidateChecks": 15},
    "injected": {"discoveryCalls": 0, "candidateChecks": 0},
    "registry": {
      "discoveryCalls": 0,
      "candidateChecks": 0,
      "clientResolveAttempts": 1,
      "clientCacheHits": 4,
      "hubResolveCallsDelta": 1,
      "hubMapFindCallsDelta": 1
    },
    "replacement": {
      "oldLease": 1,
      "replacementLease": 4,
      "lateRemoveResult": "NotCurrent",
      "replacementStillRegistered": true
    }
  },
  "observed": null,
  "executionStatus": "NOT RUN",
  "streamingExtension": "NOT RUN",
  "performanceTrace": "NOT RUN"
}
```

Bản sản phẩm thực hành gồm cấu hình Actor, enum/struct, các đồ thị function, Driver chạy từng ca và bảng expected/observed. Manifest là mẫu kiểm chứng, không thay thế Blueprint và không phải file thực thi tự dựng project.

### 11.2. Tiêu chí chấp nhận

1. Driver có tham chiếu tường minh; setup xác nhận Lease 1, 2, 3 trước khi gửi lệnh.
2. R1, R2, R3 cho đúng cùng năm outcome, Value cuối 4 và Revision cuối 3.
3. Chỉ Endpoint_East_A nhận năm lệnh ở mỗi ca baseline.
4. R1 có đúng 5 discovery và 15 lần kiểm tra mảng do client thực hiện.
5. R2 không discovery trong workload; cấu hình và kiểm tra ban đầu được ghi riêng.
6. R3 resolve đúng một lần trong workload ổn định, không giấu discovery ở Hub.
7. Key thiếu bị từ chối mà không có EndpointCommandCalls.
8. Đăng ký trùng không ghi đè và không tăng LastIssuedLease.
9. Sau thay thế, vé cũ không xóa được entry mới.
10. Bootstrap thiếu đối tượng không tự lặp; quyết định mở phiên mới được ghi rõ.
11. Dọn một client không unbind client còn lại; không có replay trong callback.
12. Phiếu kết quả tách kỳ vọng, quan sát và số đo; không ghi “đã chạy” khi chưa có bằng chứng.

### 11.3. Vì sao chọn thiết kế này?

- **Truyền Hub rõ ràng:** không đưa thêm một phụ thuộc ẩn vào registry.
- **Key không dựa vào Outliner:** tên hiển thị và vai trò nghiệp vụ có thể thay đổi độc lập.
- **Lease bổ sung cho tham chiếu:** cùng một object có thể phục vụ nhiều phiên; object identity không nhận biết hết hạn phiên.
- **Endpoint giữ quyền kiểm tra cuối:** cache sai không được phép đổi trạng thái trước rồi mới phát hiện.
- **Thông báo chỉ invalidation:** tránh resolve trong lúc đăng ký chưa hoàn tất và tránh phát lại lệnh ngoài ý định người gọi.
- **Lỗi thiếu/trùng/stale tách biệt:** không dùng một fallback quét tất cả để che cấu hình hoặc quy trình vòng đời bị hỏng.

### 11.4. Phiếu expected/observed và cổng dừng

Chọn đúng một ca cho mỗi phiếu; bảng dưới là phiếu **R3** với baseline mới, không cộng R1/R2 hoặc ca thay thế vào cùng counter. Cột quan sát cố ý chưa có số: chỉ điền từ receipt/log và snapshot sau một lượt chạy thật, không sao chép cột kỳ vọng.

| Chỉ tiêu R3 | Expected theo hợp đồng | Observed hiện tại | Bằng chứng cần lưu khi chạy |
|---|---|---|---|
| Setup | Hub mở, ba Endpoint Ready, Lease 1/2/3 | NOT RUN | Kết quả OpenHub/OpenEndpoint và Describe trước workload |
| Chuỗi outcome | Applied, Unchanged, Applied, InvalidValue, Applied | NOT RUN | Năm receipt theo đúng thứ tự gửi 2, 2, 5, -1, 4 |
| Trạng thái đích cuối | Value 4; Revision 3; RequestCount 5 | NOT RUN | Snapshot Endpoint_East_A sau lệnh cuối |
| Đối tượng ngoài đích | Hai RequestCount đều 0 | NOT RUN | Snapshot Endpoint_East_B và Endpoint_West_A |
| Discovery trong workload | DiscoveryCalls 0; CandidateChecks 0 | NOT RUN | Snapshot client trước/sau năm SendValue |
| Resolve/cache trong workload | ResolveAttempts 1; CacheHits 4; delta Hub ResolveCalls/MapFindCalls đều 1 | NOT RUN | Hai snapshot client/Hub cùng ranh giới đo |

**Cổng dừng và quyết định nghiệm thu:**

1. **Setup gate:** nếu thiếu Hub, đăng ký lỗi hoặc Lease đầu vào không đúng fixture, ghi SetupFailed và dừng ca. Không chạy tiếp rồi so số đo với baseline hợp lệ.
2. **Hợp đồng gate:** chỉ đánh dấu ca đạt chức năng sau khi mọi receipt và snapshot khớp. Sai target, Value, Revision hay bất biến counter đều là FAIL; giảm discovery không bù được lỗi nghiệp vụ.
3. **Vòng đời gate:** R3 ổn định không thay cho R4–R8. Ca độc lập nào chưa chạy phải giữ NOT RUN; chưa được kết luận toàn fixture qua nghiệm thu, streaming hay multiplayer đã được xác minh.
4. **Bằng chứng gate:** mỗi phiếu thực tế ghi phiên bản engine, cấu hình build, nền tảng, caseId, mode và log tương ứng. Không có bằng chứng thì kết luận NOT EVALUATED, không phải PASS.
5. **Hiệu năng gate:** số đếm thao tác chỉ xác nhận đường gọi trong fixture. Không có trace với điều kiện so sánh tương đương thì giữ NOT MEASURED cho hiệu năng, kể cả kiểm thử chức năng đã PASS.

Hiện trạng của tài liệu là đặc tả và dữ liệu kỳ vọng, chưa phải báo cáo chạy. Việc rà soát cấu trúc bài học không làm thay đổi executionStatus, streamingExtension hoặc performanceTrace trong manifest.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa và kiểm chứng |
|---|---|---|
| Bục khác bị đổi khi thêm instance | Lấy phần tử đầu tiên theo lớp khiến mục tiêu phụ thuộc tập kết quả thay vì vai trò | Lọc đúng Key và scope, yêu cầu duy nhất rồi truyền vé; thêm một instance cùng lớp và xác nhận ngoài đích có RequestCount 0 |
| Không còn Get All ở client nhưng số gọi vẫn cao | Hub discovery ở mỗi Resolve chỉ chuyển vòng tìm sang nơi khác | Tìm đường gọi trong Hub, thay discovery bằng Map từ đăng ký; đối chiếu R3 có 0 DiscoveryCalls trong workload |
| Interface đã dùng nhưng vẫn tìm mỗi Tick | Nhầm hợp đồng với lựa chọn instance nên discovery vẫn lặp dù vai trò không đổi | Owner cấp reference rồi gọi interface nếu phù hợp; kiểm tra đồ thị không còn đường Tick đi tới discovery để giải quyết phụ thuộc này |
| Cast thành công nên gọi ngay | Cast chỉ xác nhận kiểu, không xác nhận vai trò; Actor đúng lớp vẫn có thể sai đích | Kiểm tra Key, Hub và Lease; dùng hai Endpoint cùng lớp khác Key để xác nhận không gửi nhầm |
| Tham chiếu hợp lệ nhưng lệnh không nên chạy | Object còn tồn tại sau khi đóng phiên hoặc đổi vai trò; chỉ Is Valid có thể cho qua vé cũ | Giữ guard readiness và vé ở Endpoint; ca R6B phải từ chối vé cũ mà Value không đổi |
| Vật mới mất đăng ký sau callback cũ | Xóa chỉ bằng Key cho phép một lần hủy muộn xóa phiên thay thế | RemoveExact so cả object identity và Lease; R4 phải trả NotCurrent và Resolve vẫn Found Lease 4 |
| Trùng Key âm thầm chuyển mục tiêu | Map Add ghi đè không qua chính sách khiến client chuyển đích không được báo lỗi cấu hình | Kiểm tra entry trước Add, từ chối DuplicateKey; R5 giữ LastIssuedLease và entry gốc không đổi |
| Cùng object mở lại vẫn chấp nhận vé cũ | Chỉ so reference nên không phân biệt hai phiên của cùng cá thể | Cấp Lease mới, so đủ vé; đóng/mở cùng object rồi kiểm tra WrongTicket với Lease cũ |
| Một yêu cầu nghiệp vụ bị áp dụng hai lần | Callback hoặc fallback tự gửi lại, có thể lặp tác dụng khi đổi sang lệnh không idempotent | Mỗi SendValue nhiều nhất một TrySetValue, callback chỉ invalidation; ghi EndpointCommandCalls để phát hiện replay |
| Bootstrap biến thành vòng tìm kiếm | Reset cờ mỗi frame hoặc mỗi lần gửi khiến giới hạn một lần mất tác dụng | Cờ theo phiên mở tính năng, chỉ owner mở phiên mới; R7 lần gọi thứ hai phải AlreadyAttempted, counter giữ nguyên |
| Client A đóng làm B mất thông báo | Unbind All để dọn riêng A gỡ subscriber khác, khiến B giữ cache cũ | Unbind chính handler đã bind trên Hub cũ; R8 xác nhận B vẫn bị invalidation sau khi A đóng |
| Entry stale tự biến thành NotFound | Resolver âm thầm xóa hoặc sửa entry làm mất dấu bất nhất vòng đời | Trả StaleEntry, không sửa Map; R6C phải còn entry để owner điều tra và không phát discovery |
| Counter không khớp nhưng output trông đúng | Trộn setup/teardown với workload làm sai đối chiếu số thao tác | Snapshot trước/sau đúng năm lệnh; báo Register/Remove ngoài ranh giới này ở mục riêng |
| Báo nhanh hơn dù chỉ thấy giảm counter | Suy ra CPU từ số node/ứng viên bỏ qua chi phí khác và điều kiện chạy | Gọi đúng là operation count; chỉ báo chênh lệch thời gian khi có trace tương đương theo mục 10.2 |
| Sau streaming không ai sẵn sàng | Thiếu bước mở/đăng ký lại để lại registry không phản ánh phiên đang phục vụ | Owner có handshake theo lifecycle và cấp vé mới; chạy ca streaming riêng, chưa chạy thì giữ NOT RUN |
| Accessed None trong biểu thức gộp | Dereference trước khi guard execution chạy; phép Boolean không bảo vệ thứ tự thực thi lời gọi | Dùng Is Valid có execution rồi mới gọi function; thử nhánh reference None và xác nhận Return trước dereference |

Đừng sửa lỗi thiếu cấu hình bằng Delay một khoảng tùy ý rồi tiếp tục tìm. Delay không xác nhận đúng đối tượng hay readiness; nó chỉ thay thời điểm gặp lỗi. Hãy có sự kiện sẵn sàng hoặc kết quả từ owner.

## 13. Bài thực hành

Giải từng bài trước khi mở phần tự đối chiếu. Không cộng counter giữa các bài.

### Bài 1: số ứng viên không cố định

Bảy lần discovery trả về lần lượt 3, 3, 4, 4, 2, 2, 2 Endpoint. Client kiểm tra hết mỗi mảng.

- DiscoveryCalls và CandidateChecks là bao nhiêu?
- Có thể kết luận thời gian CPU giảm bao nhiêu khi thay bằng Injected không?
- Cần thêm loại bằng chứng gì để so thời gian?

### Bài 2: hủy đăng ký đến muộn

Entry hiện tại của NORTH.DESK là NewEndpoint, Lease 12. Có hai yêu cầu:

1. RemoveExact(NORTH.DESK, OldEndpoint, 8).
2. RemoveExact(NORTH.DESK, NewEndpoint, 11).

Xác định kết quả từng yêu cầu và entry cuối. Giải thích vì sao chỉ so Key hoặc chỉ so object đều chưa đủ.

### Bài 3: chọn ứng viên đúng nghĩa

Một truy vấn trả về A có Key EAST, B có Key WEST, C có Key EAST; cả ba Ready. Người viết dùng Array Get 0 rồi Cast, người khác dùng ForEachLoopWithBreak và dừng ở Key EAST đầu tiên.

Hai cách sai ở đâu? Luồng đúng phải trả kết quả gì nếu WantedKey = EAST?

### Bài 4: cùng object, phiên mới

Endpoint đang đóng rồi mở lại: object identity không đổi, Key không đổi, Lease chuyển từ 3 sang 9. Hub vẫn đúng phạm vi. Value trước lệnh là 0. Client gọi TrySetValue với Lease 3 và NewValue 2.

Nêu outcome, Value và thay đổi counter. Có cần tìm toàn World để phát hiện lỗi không? Vì sao không tự gửi lại ngay bằng vé mới?

### Bài 5: bootstrap trước readiness

Discovery một lần không thấy ứng viên Ready. Sau đó owner nhận được tham chiếu chính xác khi đối tượng mở thành công.

Chọn cách xử lý không có vòng tìm liên tục. Nếu không có owner cấp tham chiếu mà người dùng chủ động mở lại tính năng, lần tìm tiếp theo được cho phép ở đâu?

### Bài 6: chọn chiến lược theo ngữ cảnh

Chọn chiến lược và giải thích một câu cho mỗi tình huống:

- A: công tắc và đèn cố định trong một bản đồ nhỏ.
- B: một vị trí trưng bày có thể thay Actor nhiều lần khi tải khu vực.
- C: công cụ Editor theo yêu cầu cần liệt kê mọi đối tượng cùng lớp.
- D: manager vừa Spawn Actor và cần giao nó cho UI.
- E: một nhóm client đã biết publisher và cần được báo khi dữ liệu đổi.

<details>
<summary>Đáp án gợi ý cho sáu bài tập</summary>

**Bài 1.** DiscoveryCalls = 7; CandidateChecks = 3 + 3 + 4 + 4 + 2 + 2 + 2 = 20. Đây là số kiểm tra trong vòng lặp của client, không phải mô tả thuật toán nội bộ discovery. Chưa thể kết luận giảm bao nhiêu CPU. Cần các lần chạy cùng workload, kết quả nghiệp vụ tương đương, build/máy xác định và trace hoặc profiler có mốc đo rõ ràng.

**Bài 2.** Cả hai trả NotCurrent và không xóa entry. Yêu cầu đầu sai object lẫn Lease; yêu cầu sau đúng object nhưng sai Lease. Entry vẫn là NewEndpoint, Lease 12. Key chỉ xác định ô đăng ký; object không phân biệt hai phiên của cùng cá thể. Lease không thay thế cơ chế phân quyền.

**Bài 3.** Array Get 0 phụ thuộc vào một thứ tự không được hợp đồng lựa chọn vai trò bảo đảm. Break ở kết quả đầu che việc có C cũng phù hợp. Luồng đúng lọc toàn bộ tập, thấy hai ứng viên rồi trả Ambiguous, không gửi lệnh.

**Bài 4.** WrongTicket, Value vẫn 0, RequestCount tăng 1 và RejectedCount tăng 1; AppliedCount, UnchangedCount và Revision không tăng. Endpoint phát hiện bằng dữ liệu phiên hiện tại, không cần discovery. Tự retry có thể khiến một thao tác không lặp an toàn được gửi ngoài ý định hoặc hai lần khi sau này thay đổi hợp đồng. Người gọi phải nhận lỗi và quyết định yêu cầu mới.

**Bài 5.** Owner gọi ConfigureDirect bằng vé mới đã được xác minh. Không cần discovery lại. Nếu không có vé được bàn giao, owner chỉ gọi BeginNewBootstrapSession khi client đóng và có quyết định mở phiên mới; TryBootstrapOnce được phép tìm một lần trong phiên đó. Không reset cờ trong Tick.

**Bài 6.** A: gán/truyền trực tiếp giữa các instance. B: registry theo scope, đăng ký/hủy đăng ký và vé vòng đời. C: discovery là đúng nhu cầu vì công cụ thật sự cần tập đầy đủ. D: giữ Return Value từ spawn và bàn giao sau readiness. E: bind dispatcher thông qua publisher đã được cấp tham chiếu, rồi unbind đúng handler khi kết thúc.

</details>

## 14. Câu hỏi tự kiểm tra

Tự trả lời mà không nhìn đáp án:

1. Vì sao “đúng class và Is Valid” chưa đủ để gọi đúng mục tiêu?
2. NotFound, Ambiguous và StaleEntry dẫn đến ba hướng điều tra nào?
3. Vì sao callback đăng ký chỉ xóa cache thay vì Resolve ngay?
4. Một Describe trong ConfigureDirect có phải chi phí không? Tại sao bảng workload vẫn ghi 0 discovery?
5. Vì sao CloseEndpoint đặt bServing false trước RemoveExact?
6. Điều gì phân biệt vé trước/sau nếu object identity vẫn giữ nguyên?
7. Vì sao chờ garbage collection không thay thế EndPlay?
8. Tại sao một registry đúng trong một World chưa phải thiết kế multiplayer?

<details>
<summary>Gợi ý tự kiểm tra</summary>

1. Class là loại, Is Valid là điều kiện tham chiếu; vẫn cần vai trò, scope, readiness và phiên hiện tại.
2. NotFound: chưa ai đăng ký; Ambiguous: bộ lọc hoặc phạm vi chưa duy nhất; StaleEntry: hợp đồng dữ liệu và vòng đời không đồng bộ.
3. Hub phát thông báo trước khi OpenEndpoint hoàn tất cờ serving. Invalidation không quan sát nửa trạng thái và không tạo replay.
4. Có chi phí ở setup. Nó không phải global discovery và không nằm trong đoạn năm SendValue. Phải báo ranh giới thay vì xóa chi phí đó khỏi toàn hệ thống.
5. Chặn mọi yêu cầu mới trước khi phát thông báo về việc rời scope; bên dùng không thể gọi tiếp vào phiên đang đóng.
6. Lease tăng; khi xét nhiều Hub còn cần danh tính Hub trong vé. Không chỉ so reference Endpoint.
7. EndPlay phản ánh việc rời gameplay; object có thể chưa bị thu gom hoặc có thể tham gia lại trong hoàn cảnh phù hợp.
8. Các máy có quyền sở hữu, thời điểm hiện diện và tham chiếu khác nhau; authority và replication cần hợp đồng riêng.

</details>

## 15. Checklist nghiệm thu / rà soát

Chỉ đánh dấu sau khi đã đọc đồ thị hoặc có bằng chứng tương ứng; mục cần chạy thực tế vẫn để trống khi trạng thái là NOT RUN.

- [ ] Xác định đúng đường gọi đang lặp discovery và nhu cầu thực của nó.
- [ ] Viết rõ owner nào biết đối tượng cần dùng.
- [ ] Chọn phạm vi World/feature, không mặc định toàn ứng dụng.
- [ ] Phân biệt object identity, Key, Hub và Lease.
- [ ] Truyền tham chiếu từ cấu hình hoặc Return Value nếu đã biết sẵn.
- [ ] Giữ nhánh lỗi thiếu và trùng, không lấy phần tử đầu để bỏ qua.
- [ ] Endpoint kiểm tra quyền phục vụ của vé trước khi thay Value.
- [ ] Discovery bootstrap có cờ và một quyết định thử lại rõ ràng.
- [ ] Không có global discovery ẩn trong Hub hoặc helper.
- [ ] Unregister phải so đúng entry hiện tại.
- [ ] EndPlay/Close dùng cùng logic cleanup có thể gọi lặp.
- [ ] Unbind đúng handler, không gỡ subscriber của người khác.
- [ ] Counter setup, workload và teardown được tách riêng.
- [ ] Kỳ vọng chưa chạy không bị ghi thành kết quả quan sát.
- [ ] Chỉ kết luận hiệu năng sau khi có số đo tương đương.

## 16. Tài liệu tham khảo

1. [Blueprint Communication Usage, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): đối chiếu direct communication, dispatcher và interface; các cơ chế này không thay thế lựa chọn đúng instance.
2. [Blueprint Best Practices, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): tham khảo tổ chức Blueprint và việc đưa logic phù hợp về hướng sự kiện, không hiểu thành cấm tuyệt đối Tick.
3. [UGameplayStatics::GetAllActorsOfClass](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UGameplayStatics/GetAllActorsOfClass): đối chiếu ý nghĩa truy vấn theo lớp và cảnh báo khi có nhiều instance; trang API hiện hành, không dùng để gán một thuật toán nội bộ cố định cho mọi bản engine.
4. [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): đối chiếu điều kiện hợp lệ của Object Reference; readiness, Key và Lease trong bài là kiểm tra bổ sung của ứng dụng.
5. [Actor Lifecycle, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): cơ sở cho EndPlay và việc không đồng nhất rời gameplay với garbage collection.
6. [Binding and Unbinding Events, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): đối chiếu bind/unbind cụ thể và phạm vi tác động của Unbind All.
7. [Level Streaming Overview, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine?application_version=5.6): bối cảnh đối tượng tham gia/rời phạm vi level; phần mở rộng streaming của fixture vẫn chưa chạy.
8. [Blueprint Interface, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-interface-in-unreal-engine?application_version=5.6): phân biệt chữ ký chức năng chung với tham chiếu đến bên nhận.
9. [Functions, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): đối chiếu function pure/impure và execution flow; các truy vấn snapshot trong fixture có execution pin.
10. [Blueprint Maps, Unreal Engine 4.27](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-maps?application_version=4.27): tham khảo khái niệm khóa/giá trị. Giao diện thao tác cần đối chiếu lại trong bản 5.6 đang dùng; chính sách DuplicateKey/Lease là thiết kế riêng của bài.

ResolveGallery, các enum/struct, vé Lease, thuật toán Hub, counter và toàn bộ dữ liệu thử là thiết kế học tập trong bài. Chúng không phải ví dụ đã được Epic chạy xác nhận, không phải API có sẵn và không tạo ra một cam kết hiệu năng của Unreal Engine.
