# Nạp mã theo nhu cầu, plugin và khả năng dỡ bỏ mã

Một ứng dụng có thể có hàng chục chức năng, nhưng mỗi lần khởi động chỉ sử dụng một phần trong số đó. Nếu nạp tất cả thành phần ngay từ đầu, chương trình có thể mất thêm thời gian khởi động, dùng nhiều bộ nhớ và phải chuẩn bị những phụ thuộc chưa chắc được dùng. Ngược lại, nếu chỉ nạp một thành phần khi chức năng tương ứng được gọi, ứng dụng có thể khởi động nhẹ hơn và mở rộng được bằng plugin; đổi lại, lần sử dụng đầu tiên có thể chậm hơn và quá trình quản lý vòng đời mô-đun trở nên phức tạp hơn.

**Nạp mã theo nhu cầu (on-demand loading)**, **plugin** và **dỡ bỏ mã (unloading)** là những kỹ thuật tổ chức các thành phần phần mềm trong lúc chương trình hoạt động. Chúng liên quan đến việc đưa mã và dữ liệu của mô-đun vào môi trường thực thi, giải quyết các phụ thuộc và liên kết các thành phần với nhau, sau đó quản lý thời điểm một mô-đun không còn được sử dụng.

Bài thuộc chương **Nạp mã và liên kết** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Mô-đun được nói đến có thể là thư viện native, plugin nhị phân, mã trung gian, script, extension hoặc thành phần do một môi trường chủ quản lý.

## 1. Nạp mã và liên kết là hai công việc liên quan nhưng khác nhau

Để một mô-đun có thể hoạt động cùng chương trình, môi trường phải làm được ít nhất hai việc:

- **Loading (nạp):** đưa mã và dữ liệu của mô-đun vào phạm vi thực thi, thiết lập trạng thái cần thiết để chúng có thể được sử dụng.
- **Linking (liên kết):** kết nối những tham chiếu giữa các thành phần, chẳng hạn tìm định nghĩa của hàm hoặc dữ liệu mà mô-đun cần, rồi thiết lập cách gọi hoặc truy cập phù hợp.

Hai công việc này có thể diễn ra ở những thời điểm khác nhau. Một số liên kết được giải quyết trước khi chương trình chạy; một số được loader giải quyết khi nạp; một số được trì hoãn đến lần đầu dùng symbol; một môi trường có thể thực hiện việc phân giải ở cấp plugin/API thay vì liên kết nhị phân truyền thống.

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Loading** | Mã và dữ liệu đã có mặt trong môi trường thực thi chưa? | Nạp một thư viện hoặc plugin khi người dùng bật chức năng. |
| **Linking** | Tham chiếu giữa các thành phần đã được nối đúng chưa? | Tìm hàm mà một mô-đun nhập từ thư viện khác. |
| **Initialization** | Thành phần đã thiết lập trạng thái ban đầu chưa? | Plugin đọc cấu hình và đăng ký dịch vụ với host. |
| **Activation** | Thành phần đã được phép nhận công việc chưa? | Host đánh dấu plugin sẵn sàng sau khi kiểm tra thành công. |
| **Unloading** | Thành phần có thể được ngừng sử dụng và gỡ khỏi môi trường không? | Dỡ một plugin sau khi người dùng tắt tính năng. |

Không nên đồng nhất việc **tệp đã được đọc**, **mã đã được ánh xạ vào bộ nhớ**, **các symbol đã được phân giải** và **plugin đã sẵn sàng**. Đó có thể là các mốc khác nhau.

## 2. Các cách nạp mã thường gặp

### 2.1. Nạp sớm (eager loading)

Với nạp sớm, thành phần được chuẩn bị ngay trong quá trình khởi động hoặc trước khi chức năng cần nó được sử dụng. Loader hoặc môi trường chủ có thể nạp thư viện, giải quyết phụ thuộc và chạy các bước khởi tạo trước khi báo ứng dụng sẵn sàng.

Ưu điểm:

- Lỗi thiếu thư viện hoặc thiếu symbol có thể được phát hiện sớm.
- Lần đầu gọi chức năng ít phải trả thêm chi phí nạp.
- Những phụ thuộc thiết yếu được xác minh trước khi ứng dụng phục vụ công việc.

Đánh đổi:

- Thời gian khởi động có thể tăng.
- Mã, dữ liệu và thư viện chưa chắc được dùng vẫn có thể chiếm tài nguyên.
- Một thành phần lỗi có thể làm cả ứng dụng không khởi động được, dù chức năng đó không cần thiết cho mọi phiên chạy.

Nạp sớm phù hợp với thành phần cốt lõi, bắt buộc để ứng dụng hoạt động đúng hoặc cần được kiểm tra trước khi phục vụ.

### 2.2. Nạp theo nhu cầu (lazy / on-demand loading)

Với nạp theo nhu cầu, thành phần chỉ được chuẩn bị khi có yêu cầu sử dụng. Ví dụ, ứng dụng chỉnh sửa ảnh chỉ nạp plugin xuất định dạng hiếm dùng khi người dùng chọn định dạng đó.

```mermaid
flowchart TD
    A["Khởi động ứng dụng"] --> B["Nạp thành phần cốt lõi"]
    B --> C["Ứng dụng sẵn sàng"]
    C --> D{"Người dùng gọi chức năng mở rộng?"}
    D -- "Chưa" --> C
    D -- "Có" --> E["Kiểm tra và nạp mô-đun"]
    E --> F{"Nạp và khởi tạo thành công?"}
    F -- "Có" --> G["Liên kết và kích hoạt chức năng"]
    F -- "Không" --> H["Báo lỗi / dùng phương án dự phòng"]
    G --> I["Thực hiện chức năng"]
    I --> C
```

Ưu điểm:

- Có thể giảm thời gian khởi động và bộ nhớ ban đầu.
- Chỉ trả chi phí cho những chức năng thực sự được sử dụng.
- Có thể hỗ trợ ứng dụng mở rộng chức năng trong lúc đang chạy.

Đánh đổi:

- Lần gọi đầu tiên phải chịu chi phí nạp, liên kết và khởi tạo.
- Lỗi có thể chỉ xuất hiện khi chức năng hiếm dùng được kích hoạt.
- Nhiều yêu cầu đồng thời có thể cùng đòi nạp một mô-đun, vì vậy cần cơ chế đồng bộ trạng thái nạp.
- Quản lý phụ thuộc và dỡ bỏ phức tạp hơn nếu mô-đun có nhiều trạng thái hoặc tài nguyên đang hoạt động.

Nạp theo nhu cầu hữu ích khi ứng dụng có nhiều chức năng tùy chọn, plugin, định dạng dữ liệu hoặc phần mở rộng không phải phiên chạy nào cũng cần.

### 2.3. Nạp khi khởi tạo chức năng (feature-triggered loading)

Đây là một cách tổ chức cụ thể của nạp theo nhu cầu: một thành phần được nạp khi ứng dụng chuẩn bị một nhóm chức năng. Ví dụ, khi người dùng mở màn hình quản lý báo cáo, ứng dụng mới nạp bộ tạo báo cáo và các mẫu liên quan.

Điểm kích hoạt có thể là:

- Người dùng mở một màn hình hoặc chọn một công cụ.
- Một loại dữ liệu mới được nhận diện.
- Một giao thức hoặc thiết bị được phát hiện.
- Một tác vụ nền được lên lịch.
- Một plugin được quản trị viên bật.

Việc chọn điểm kích hoạt ảnh hưởng trải nghiệm: nếu nạp quá muộn, người dùng có thể thấy độ trễ ở thao tác đầu; nếu nạp quá sớm, lợi ích tiết kiệm tài nguyên giảm đi.

### 2.4. Nạp theo từng giai đoạn và nạp một phần

Một mô-đun không nhất thiết được nạp toàn bộ trong một lần. Hệ thống có thể chỉ nạp metadata trước, sau đó nạp mã khi cần; chỉ giải quyết một số symbol lúc khởi động, phần còn lại khi được gọi; hoặc tải từng phần dữ liệu theo trang.

Ví dụ, một ứng dụng có thể đọc danh sách plugin và thông tin mô tả để hiển thị giao diện, nhưng chỉ nạp mã thực thi của plugin khi người dùng kích hoạt. Khi thiết kế như vậy, cần phân biệt **phát hiện plugin**, **đọc metadata**, **nạp mã**, **khởi tạo** và **kích hoạt**.

## 3. Liên kết tĩnh và liên kết động

Ngoài thời điểm nạp, còn cần phân biệt cách các thành phần được liên kết.

### 3.1. Liên kết tĩnh (static linking)

Với liên kết tĩnh, mã cần thiết từ thư viện được kết hợp vào artifact ở giai đoạn build theo cách của toolchain. Khi chạy, chương trình không cần tìm riêng bản thư viện động tương ứng cho phần mã đã được liên kết tĩnh.

Khuynh hướng thường gặp:

- Có thể giảm phụ thuộc vào thư viện động bên ngoài lúc chạy.
- Artifact có thể lớn hơn vì chứa mã thư viện.
- Cập nhật thư viện có thể yêu cầu build và phân phối lại ứng dụng.
- Không tự bảo đảm artifact chạy được trên mọi máy; ISA, OS, ABI và các phụ thuộc khác vẫn phải phù hợp.

Liên kết tĩnh không có nghĩa toàn bộ chương trình đã được nạp vào RAM cùng lúc. Loader, hệ điều hành và cơ chế ánh xạ trang vẫn có thể đưa các phần cần thiết vào bộ nhớ theo cách riêng.

### 3.2. Liên kết động (dynamic linking)

Với liên kết động, chương trình dựa vào một hoặc nhiều thư viện được cung cấp riêng. Loader hoặc cơ chế liên kết của môi trường tìm thư viện, kiểm tra tương thích, giải quyết symbol và thiết lập các tham chiếu khi nạp hoặc trong lúc chạy.

Ưu điểm:

- Nhiều ứng dụng có thể dùng chung một thư viện đã được cài đặt.
- Có thể cập nhật thư viện độc lập với từng ứng dụng nếu bảo đảm tương thích.
- Mô-đun có thể được nạp riêng hoặc thay đổi theo cấu hình.

Đánh đổi:

- Cần tìm đúng thư viện và phiên bản phù hợp.
- Thiếu hoặc sai ABI/symbol có thể làm quá trình nạp thất bại.
- Thay đổi thư viện có thể ảnh hưởng nhiều ứng dụng đang dùng nó.
- Đường tìm thư viện và nguồn thư viện có thể tạo ra rủi ro bảo mật.

### 3.3. Nạp và liên kết động tường minh lúc chạy

Một chương trình có thể chủ động yêu cầu môi trường nạp một mô-đun sau khi ứng dụng đã bắt đầu hoạt động. Sau đó, chương trình truy vấn giao diện hoặc symbol cần thiết và sử dụng chức năng được cung cấp.

Mô hình này thường được dùng cho plugin, extension, codec, driver ở user space, bộ kết nối hoặc thành phần tùy chọn. API cụ thể khác nhau giữa hệ điều hành và runtime; điểm chung là ứng dụng kiểm soát thời điểm yêu cầu nạp và xử lý kết quả.

| Kiểu liên kết/nạp | Thời điểm chính | Bên chủ động |
| --- | --- | --- |
| Liên kết tĩnh | Build | Toolchain |
| Liên kết động khi khởi động | Khi loader chuẩn bị chương trình | Loader / hệ điều hành |
| Giải quyết symbol trì hoãn | Lần đầu tham chiếu hoặc thời điểm được cấu hình | Loader / cơ chế liên kết |
| Nạp động tường minh | Khi ứng dụng yêu cầu trong lúc chạy | Ứng dụng / host |
| Nạp plugin qua API host | Khi host phát hiện hoặc kích hoạt plugin | Host / plugin manager |

Các kiểu này có thể được kết hợp trong cùng một chương trình.

## 4. Loader, symbol và quá trình liên kết

### 4.1. Loader làm những việc gì?

Với thư viện native hoặc mô-đun nhị phân, loader thường đảm nhiệm một phần các công việc sau:

1. Nhận diện định dạng tệp và kiến trúc đích.
2. Tạo hoặc sử dụng các vùng bộ nhớ phù hợp, ánh xạ mã và dữ liệu.
3. Tìm các thư viện phụ thuộc theo quy tắc của môi trường.
4. Giải quyết các symbol được nhập từ thành phần khác.
5. Thực hiện relocation để điều chỉnh các địa chỉ/tham chiếu theo vị trí nạp.
6. Thiết lập quyền truy cập bộ nhớ thích hợp.
7. Chạy các thủ tục khởi tạo theo quy ước của nền tảng khi cần.

Đây là mô tả khái quát; chi tiết khác nhau giữa định dạng thực thi, hệ điều hành và loại mô-đun. Một plugin dạng script có thể được nạp và liên kết hoàn toàn qua API của host mà không dùng loader nhị phân của hệ điều hành.

### 4.2. Symbol là gì?

**Symbol** là tên định danh mà thành phần nhị phân hoặc môi trường liên kết dùng để tham chiếu một hàm, dữ liệu hoặc mục tiêu khác. Một mô-đun có thể:

- **Export (xuất):** công bố các symbol mà thành phần khác có thể sử dụng.
- **Import (nhập):** khai báo cần sử dụng symbol do thành phần khác cung cấp.

Ví dụ, thư viện cung cấp một hàm tính tổng; ứng dụng nhập hàm đó. Khi liên kết, môi trường phải tìm được định nghĩa phù hợp và thiết lập cách gọi theo quy ước tương thích.

Tên symbol tìm thấy chưa đủ chứng minh hai thành phần tương thích. Chúng còn phải thống nhất về ABI, kiểu dữ liệu, quy ước gọi, quyền sở hữu bộ nhớ và ý nghĩa của tham số/kết quả.

### 4.3. Relocation và địa chỉ tham chiếu

Một mô-đun có thể được nạp ở một địa chỉ khác với vị trí giả định khi build. **Relocation** là quá trình điều chỉnh những tham chiếu cần thiết để mã và dữ liệu hoạt động tại vị trí nạp thực tế.

Trong một số định dạng, bảng relocation và thông tin symbol cho loader biết vị trí cần cập nhật. Cơ chế cụ thể phụ thuộc kiến trúc và định dạng; không phải mọi lệnh đều cần relocation, và một số mã có thể được tạo để hỗ trợ nạp độc lập vị trí.

### 4.4. Phân giải symbol sớm và trì hoãn

Môi trường có thể giải quyết tham chiếu ngay khi nạp hoặc trì hoãn một phần đến lúc sử dụng:

- **Eager binding:** giải quyết các tham chiếu cần thiết sớm; lỗi có thể xuất hiện ngay lúc khởi động/nạp.
- **Lazy binding:** một số tham chiếu chỉ được giải quyết khi lần đầu gọi; khởi động có thể nhẹ hơn nhưng lỗi xuất hiện muộn hơn.

Lazy binding không đồng nghĩa với lazy loading toàn bộ thư viện. Thư viện có thể đã được nạp nhưng một số symbol chưa được phân giải cho đến lần dùng đầu.

## 5. Nạp plugin: host và mô-đun phối hợp

### 5.1. Plugin là gì?

**Plugin** là một thành phần mở rộng được nạp vào hoặc được một ứng dụng chủ (host) quản lý để bổ sung chức năng. Host cung cấp một hợp đồng giao tiếp; plugin thực hiện một phần chức năng theo hợp đồng đó.

Ví dụ:

- Trình chỉnh sửa ảnh nạp plugin hỗ trợ định dạng tệp.
- Công cụ phân tích nạp plugin cho từng loại nguồn dữ liệu.
- Máy chủ nạp adapter để kết nối một hệ thống bên ngoài.
- Ứng dụng desktop nạp phần mở rộng thêm menu hoặc công cụ.
- Host xử lý nội dung nạp module có khả năng kiểm tra hoặc biến đổi nội dung.

Plugin có thể là thư viện native, module trung gian, script hoặc một tiến trình dịch vụ riêng. Vì vậy **plugin không đồng nghĩa với dynamic library**; đó là khái niệm kiến trúc về phần mở rộng do host quản lý.

### 5.2. Hợp đồng giữa host và plugin

Để phối hợp, host và plugin cần thống nhất:

| Nội dung hợp đồng | Câu hỏi cần trả lời |
| --- | --- |
| **Nhận diện và metadata** | Plugin tên gì, phiên bản nào, cung cấp chức năng gì? |
| **Entry point / giao diện khởi tạo** | Host gọi điểm vào nào để tạo instance hoặc khởi tạo plugin? |
| **API host** | Plugin được phép gọi dịch vụ nào từ host? |
| **Giao diện plugin** | Plugin công bố những thao tác và dữ liệu nào? |
| **ABI / định dạng dữ liệu** | Cách gọi, bố trí dữ liệu, kiểu và quyền sở hữu bộ nhớ có tương thích không? |
| **Vòng đời** | Khi nào khởi tạo, kích hoạt, tạm ngừng, hủy và dỡ bỏ? |
| **Lỗi và hủy tác vụ** | Host xử lý lỗi, timeout, cancellation và crash ra sao? |
| **Quyền và bảo mật** | Plugin có thể đọc tệp, truy cập mạng hoặc gọi API nào? |

Hợp đồng nên được phiên bản hóa. Nếu host thay đổi cấu trúc dữ liệu hoặc cách gọi mà plugin cũ chưa hỗ trợ, cần có cơ chế từ chối, tương thích ngược hoặc chuyển đổi rõ ràng.

### 5.3. Vòng đời plugin điển hình

```mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Validating: Kiểm tra metadata và chính sách
    Validating --> Loading: Hợp lệ
    Validating --> Rejected: Không hợp lệ
    Loading --> Linking: Nạp mã thành công
    Loading --> Failed: Lỗi nạp
    Linking --> Initializing: Phụ thuộc và API đã nối
    Linking --> Failed: Thiếu symbol / không tương thích
    Initializing --> Active: Khởi tạo thành công
    Initializing --> Failed: Lỗi khởi tạo
    Active --> Quiescing: Yêu cầu ngừng nhận việc
    Quiescing --> Unloading: Công việc và tham chiếu đã an toàn
    Quiescing --> Active: Hủy yêu cầu dừng
    Unloading --> Unloaded
    Rejected --> [*]
    Failed --> [*]
    Unloaded --> [*]
```

Tên trạng thái là mô hình khái niệm, không phải API chuẩn. Một host có thể gộp bước, hoặc không hỗ trợ unload thật sự. Điểm quan trọng là **đã phát hiện plugin**, **đã nạp**, **đã khởi tạo** và **đang hoạt động** là những trạng thái khác nhau.

### 5.4. Ví dụ API plugin ở mức khái niệm

```text
host:
    plugin = load_module(plugin_path)
    api = resolve_plugin_interface(plugin)
    validate_compatibility(api.version, host.supported_versions)
    instance = api.initialize(host_services, configuration)
    register_capabilities(instance)
    activate(instance)

    result = instance.execute(request)

    request_shutdown(instance)
    wait_until_no_active_calls(instance)
    unregister_capabilities(instance)
    api.destroy(instance)
    unload_module(plugin)
```

Đây là pseudocode minh họa thứ tự trách nhiệm. Tên hàm không thuộc một nền tảng cụ thể. Trong triển khai thực tế, host cần xử lý lỗi ở từng bước: nếu khởi tạo thất bại sau khi module đã nạp, nó phải giải phóng phần đã tạo; nếu đang có lệnh gọi chưa hoàn tất, nó không được dỡ mã ngay.

## 6. Dỡ bỏ mã (unloading) có nghĩa là gì?

**Unloading** là quá trình ngừng sử dụng một mô-đun và, nếu môi trường cho phép, giải phóng phần mã/dữ liệu mà mô-đun chiếm giữ trong phạm vi thực thi. Dỡ bỏ có thể bao gồm:

- Ngừng công bố chức năng của mô-đun để không nhận yêu cầu mới.
- Hủy hoặc chờ hoàn tất các lệnh gọi đang hoạt động.
- Hủy callback, timer, task và đăng ký sự kiện do mô-đun tạo.
- Giải phóng instance, dữ liệu và tài nguyên thuộc sở hữu plugin.
- Gỡ các liên kết hoặc tham chiếu tới symbol của mô-đun.
- Yêu cầu loader/host giảm tham chiếu và giải phóng mã nếu không còn được dùng.

**Unloading không đơn giản là xóa tệp plugin khỏi ổ đĩa.** Tệp có thể bị xóa trong khi mã đã được nạp vẫn tồn tại trong bộ nhớ; ngược lại, gỡ một module khỏi danh sách plugin không chứng minh rằng không còn luồng nào đang thực thi mã của nó.

## 7. Vì sao dỡ bỏ mã khó hơn nạp mã?

Nạp mã thường là một quá trình đi theo một chiều: xác định module, nạp, liên kết, khởi tạo. Dỡ bỏ đòi hỏi xác minh rằng **không còn đường thực thi hoặc tham chiếu nào có thể quay lại mã sắp bị giải phóng**.

### 7.1. Lệnh gọi đang chạy

Nếu một luồng đang thực thi hàm trong plugin, việc gỡ mã khỏi bộ nhớ trước khi hàm kết thúc có thể làm luồng tiếp tục chạy vào vùng nhớ không còn hợp lệ.

### 7.2. Con trỏ hàm và callback

Host hoặc một mô-đun khác có thể lưu con trỏ đến hàm plugin. Nếu callback chưa được hủy đăng ký, sự kiện đến sau khi unload có thể gọi vào mã đã bị dỡ.

### 7.3. Luồng, tác vụ và timer nền

Plugin có thể tạo worker thread, tác vụ bất đồng bộ, timer hoặc đăng ký xử lý sự kiện. Host cần biết các công việc này đã dừng, hoàn tất hoặc được chuyển quyền sở hữu an toàn trước khi giải phóng module.

### 7.4. Dữ liệu và đối tượng còn sống

Đối tượng được tạo bởi plugin có thể chứa con trỏ đến hàm hủy, bảng phương thức hoặc dữ liệu thuộc module. Nếu host giữ đối tượng sau khi mã định nghĩa nó bị dỡ, thao tác truy cập hoặc hủy đối tượng có thể gây lỗi.

### 7.5. Phụ thuộc giữa các mô-đun

Plugin A có thể gọi thư viện B, trong khi plugin C cũng dùng B. Dỡ B khi A hoặc C vẫn cần nó có thể làm hỏng hoạt động của các thành phần còn lại.

### 7.6. Trạng thái toàn cục và bộ nhớ theo luồng

Một mô-đun có thể có biến toàn cục, dữ liệu gắn với luồng, callback đăng ký với host hoặc trạng thái runtime riêng. Những trạng thái đó cần được dọn đúng thứ tự và trong đúng ngữ cảnh.

## 8. Một quy trình unload an toàn

Một quy trình khái quát:

1. **Chuyển sang trạng thái quiescing:** đánh dấu mô-đun không nhận yêu cầu mới.
2. **Ngừng phát sinh công việc:** hủy timer, gỡ subscription, ngừng tạo task và thread mới.
3. **Chờ hoặc hủy công việc đang chạy:** dùng cơ chế cancellation và deadline rõ ràng.
4. **Chờ số lệnh gọi đang hoạt động về 0:** không còn thread nào có thể tiếp tục vào mã plugin.
5. **Giải phóng đối tượng và tài nguyên của plugin:** đóng file/socket, giải phóng instance, unregister callback và hủy handle.
6. **Gỡ tham chiếu và liên kết:** bảo đảm host, module khác và registry không còn giữ địa chỉ hoặc symbol của plugin.
7. **Gọi thủ tục hủy của plugin nếu hợp đồng yêu cầu:** thực hiện trước khi mã plugin không còn khả dụng.
8. **Yêu cầu host/loader unload module:** chỉ khi các điều kiện an toàn đã được thỏa mãn.
9. **Xác nhận trạng thái:** ghi nhận đã dỡ thành công, thất bại hoặc còn tài nguyên phải giữ.

Thứ tự chi tiết tùy API. Ví dụ, một hợp đồng có thể yêu cầu gọi destroy trước khi unregister một số dịch vụ; hợp đồng khác yêu cầu unregister trước. Điều bắt buộc là host và plugin phải thống nhất rõ **ai sở hữu tài nguyên, callback nào phải hủy và điểm nào được xem là không còn lệnh gọi đang hoạt động**.

### 8.1. Theo dõi số tham chiếu

Một cách phổ biến là dùng **reference count** hoặc cơ chế pinning để biết module còn được giữ bởi bao nhiêu thành phần. Khi số tham chiếu về 0, loader có thể xem xét giải phóng module.

Nhưng số tham chiếu về 0 chỉ an toàn nếu quy ước đếm đầy đủ mọi loại sử dụng. Một con trỏ hàm được lưu ở nơi không đăng ký tham chiếu, một callback chưa hủy hoặc một luồng đang thực thi có thể không được phản ánh trong bộ đếm.

Reference counting giải quyết **một phần bài toán quyền sở hữu**, không tự chứng minh rằng module không còn được thực thi.

### 8.2. Epoch, quiescence và cơ chế chờ

Ở hệ thống nhiều luồng hoặc có callback đồng thời, host có thể cần cơ chế phức tạp hơn để chờ các lần gọi đang hoạt động rời khỏi module. Một số thiết kế dùng bộ đếm active-call, read/write lock, epoch hoặc grace period để xác nhận không còn bên nào sử dụng mã cũ.

Điểm cốt lõi không phải tên thuật toán mà là bảo đảm: **sau khi host quyết định unload, không có luồng nào có thể truy cập mã hoặc dữ liệu đã bị giải phóng**.

## 9. Khi nào một môi trường không thể unload thật sự?

Không phải runtime nào cũng hỗ trợ dỡ bỏ mã tùy ý:

- Một số loader chỉ giữ thư viện đến hết vòng đời tiến trình.
- Một số máy ảo chỉ unload được toàn bộ vùng tải/module context riêng, không unload một lớp hay một đối tượng tùy ý.
- Một số môi trường script giữ tham chiếu đến hàm/đối tượng khiến module vẫn còn sống.
- Mã native có thể đã đăng ký callback hoặc cấp phát tài nguyên ở nơi không thể truy vết đầy đủ.
- Một số thiết bị nhúng không có cơ chế quản lý bộ nhớ đủ linh hoạt để tháo module sau khi nạp.

Trong các trường hợp đó, giải pháp thực tế có thể là **giữ module đến khi tiến trình kết thúc**, tạo host/worker riêng để có thể kết thúc cả tiến trình, hoặc thiết kế lại plugin để có ranh giới sở hữu rõ ràng.

Một cách cô lập plugin trong tiến trình riêng giúp việc dừng plugin bằng cách kết thúc tiến trình dễ xác định hơn; đổi lại, giao tiếp qua IPC, quản lý lỗi, độ trễ và tiêu thụ tài nguyên tăng lên. Đây là một đánh đổi kiến trúc, không phải lựa chọn luôn tốt hơn.

## 10. Phụ thuộc, thứ tự nạp và thứ tự dỡ

Giả sử ứng dụng có các thành phần:

```text
Application
  -> Plugin A
       -> Library B
       -> Library C
  -> Plugin D
       -> Library C
```

Library C được dùng chung bởi hai plugin. Nếu chỉ dỡ Plugin A, C vẫn cần thiết cho Plugin D. Nếu dỡ Library C trước khi hai plugin ngừng sử dụng, có thể xảy ra lỗi gọi hàm hoặc truy cập dữ liệu không hợp lệ.

Một nguyên tắc phổ biến là **thiết lập phụ thuộc theo hướng dùng trước, dỡ theo thứ tự ngược lại**:

```mermaid
flowchart TD
    B["Library B"] --> A["Plugin A"]
    C["Library C"] --> A
    C --> D["Plugin D"]
    A --> H["Application host"]
    D --> H
    H -. "Nạp: phụ thuộc trước, bên dùng sau" .-> C
    H -. "Dỡ: bên dùng trước, phụ thuộc sau" .-> A
```

Sơ đồ chỉ biểu diễn quan hệ phụ thuộc, không phải thứ tự nạp thực tế duy nhất. Loader có thể tự giải quyết đồ thị phụ thuộc; plugin manager có thể dùng registry và reference count để giữ thư viện dùng chung. Khi có phụ thuộc vòng, cần quy tắc khởi tạo rõ ràng hoặc tách giao diện để phá vòng phụ thuộc.

## 11. Tương thích phiên bản và ABI của plugin

Một plugin có thể tìm được và nạp thành công nhưng vẫn không tương thích với host. Những khác biệt có thể nằm ở:

- Phiên bản API hoặc cấu trúc dữ liệu mà host cung cấp.
- ABI, quy ước gọi hàm, kích thước và cách căn chỉnh dữ liệu.
- Cách cấp phát và giải phóng bộ nhớ giữa hai bên.
- Phiên bản thư viện phụ thuộc.
- Quy tắc vòng đời, luồng gọi và quyền truy cập.

Ví dụ, nếu plugin cấp phát một đối tượng bằng allocator riêng nhưng host giải phóng bằng allocator khác, hành vi có thể không an toàn. Hợp đồng cần quy định **bên tạo đối tượng nào chịu trách nhiệm giải phóng** hoặc cung cấp hàm destroy tương ứng.

Một plugin manager nên kiểm tra metadata trước khi nạp hoặc kích hoạt:

| Trường kiểm tra | Mục đích |
| --- | --- |
| Plugin ID và phiên bản | Nhận diện chính xác thành phần. |
| Host API version | Xác định host có cung cấp giao diện plugin cần không. |
| ABI / kiến trúc / định dạng | Xác định mô-đun có thể được loader/host xử lý không. |
| Phụ thuộc bắt buộc | Xác định module khác hoặc dịch vụ nào phải sẵn sàng. |
| Capabilities / permissions | Xác định quyền plugin cần và host có cho phép không. |
| Chữ ký / nguồn phát hành | Xác minh nguồn gốc và tính toàn vẹn theo chính sách. |

Không nên chỉ kiểm tra số phiên bản dạng chuỗi rồi kết luận tương thích. Cần có quy tắc tương thích rõ, chẳng hạn phiên bản API, capability negotiation hoặc schema version.

## 12. Bảo mật khi nạp plugin và thư viện

Nạp mã động có nghĩa là chương trình đưa thêm mã có thể thực thi vào không gian tin cậy của mình. Nếu plugin chạy cùng quyền với host trong một tiến trình, lỗi hoặc hành vi độc hại của plugin có thể ảnh hưởng trực tiếp đến toàn bộ tiến trình.

Các nguyên tắc:

1. **Xác định nguồn module đáng tin cậy.** Không nạp từ thư mục hoặc vị trí mà người không được phép có thể thay thế tệp.
2. **Xác minh tính toàn vẹn và nguồn gốc.** Có thể dùng chữ ký, checksum gắn với manifest tin cậy hoặc chính sách phát hành phù hợp.
3. **Giới hạn quyền.** Chỉ cấp API và capability mà plugin thực sự cần.
4. **Kiểm tra phụ thuộc.** Tránh để đường tìm thư viện bị điều khiển bởi dữ liệu không tin cậy.
5. **Quản lý phiên bản và cập nhật.** Theo dõi plugin đang nạp, nguồn phát hành và phụ thuộc.
6. **Xử lý lỗi nạp có kiểm soát.** Không kích hoạt plugin nếu validation hoặc initialization thất bại.
7. **Cân nhắc cô lập tiến trình.** Với plugin không hoàn toàn tin cậy, sandbox hoặc tiến trình riêng có thể tạo ranh giới bảo vệ tốt hơn.

Một checksum chỉ xác nhận nội dung khớp với giá trị tham chiếu; nếu chính giá trị tham chiếu không đáng tin cậy thì checksum không chứng minh nguồn phát hành hợp lệ. Chữ ký và chuỗi tin cậy cần được quản lý theo chính sách của hệ thống.

## 13. Ví dụ: ứng dụng xử lý nhiều định dạng tệp

Một ứng dụng quản lý dữ liệu hỗ trợ định dạng CSV, JSON và một định dạng nhị phân ít phổ biến. Có thể thiết kế:

- Phần đọc CSV/JSON được nạp sớm vì gần như phiên làm việc nào cũng dùng.
- Plugin cho định dạng nhị phân chỉ nạp khi người dùng mở tệp loại đó.
- Plugin được khởi tạo với API đọc dữ liệu và giới hạn quyền truy cập.
- Khi người dùng đóng tệp, ứng dụng có thể giải phóng instance của plugin.
- Nếu plugin không còn được dùng và không còn callback, thread hoặc đối tượng tham chiếu, host mới xem xét unload.

Một vòng hoạt động:

```text
Ứng dụng khởi động
    -> Nạp phần lõi và bộ đọc phổ biến
    -> Người dùng mở tệp định dạng đặc biệt
    -> Tìm plugin tương ứng
    -> Kiểm tra phiên bản, phụ thuộc và quyền
    -> Nạp, liên kết, khởi tạo plugin
    -> Đọc dữ liệu và trả kết quả
    -> Người dùng đóng tệp
    -> Hủy tác vụ, callback và tài nguyên plugin
    -> Nếu không còn người dùng: dỡ plugin hoặc giữ lại để tái sử dụng
```

Giữ plugin trong bộ nhớ sau khi đóng tệp có thể giúp lần mở sau nhanh hơn; unload ngay có thể tiết kiệm bộ nhớ. Quyết định có thể dựa trên tần suất dùng, dung lượng module, chi phí khởi tạo, số plugin đồng thời và giới hạn RAM.

### 13.1. Nếu plugin bị lỗi trong lúc hoạt động

Nếu plugin chạy cùng tiến trình, một lỗi bộ nhớ nghiêm trọng có thể làm hỏng cả host. Host có thể bắt lỗi ở mức API, nhưng không phải mọi lỗi native đều có thể phục hồi an toàn.

Nếu plugin chạy trong tiến trình riêng, host có thể phát hiện tiến trình plugin chết, đánh dấu chức năng không khả dụng và khởi tạo lại khi cần. Đổi lại, cần định nghĩa giao thức IPC, xử lý timeout, serialization và phục hồi các yêu cầu đang dở.

## 14. Đo lường hiệu quả của nạp theo nhu cầu và unload

Nạp theo nhu cầu không tự động nhanh hơn hoặc tiết kiệm hơn. Cần đo các chỉ số phù hợp:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Startup time / time to ready | Ứng dụng có giảm được thời gian khởi động không? |
| Time to first feature use | Lần đầu kích hoạt chức năng mất bao lâu? |
| Module load/link/init duration | Chi phí nào chiếm nhiều thời gian khi nạp? |
| Memory before/after load | Nạp module làm tăng bộ nhớ bao nhiêu? |
| Module residency time | Mô-đun được giữ trong bộ nhớ bao lâu? |
| Unload success/failure | Có dỡ thành công hay còn tham chiếu/tác vụ? |
| Active-call count / pending tasks | Có thể chứng minh không còn sử dụng module không? |
| Reload frequency | Có nạp/dỡ lặp lại quá thường xuyên gây overhead không? |

Một ứng dụng có thể chọn **giữ module đã nạp trong một khoảng thời gian** thay vì unload ngay sau mỗi lần dùng. Đây là cache mô-đun: giảm chi phí nạp lại nhưng giữ bộ nhớ. Chính sách có thể dựa trên giới hạn tổng bộ nhớ, thời gian không hoạt động hoặc mức độ ưu tiên.

Khi benchmark, nên so sánh cùng khối lượng công việc và tách rõ cold load với lần gọi khi module đã nạp. Nếu chỉ đo lần gọi thứ hai, ta có thể bỏ qua chi phí mà người dùng gặp ở lần đầu.

## 15. Những lỗi thường gặp khi nạp và dỡ mô-đun

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm thấy plugin | Sai thư mục tìm kiếm, thiếu file, manifest không hợp lệ | Kiểm tra đường dẫn, quyền và metadata. |
| Nạp được nhưng không liên kết được | Thiếu symbol hoặc phiên bản ABI không tương thích | Kiểm tra symbol import/export, ABI và phụ thuộc. |
| Khởi tạo plugin thất bại | Cấu hình hoặc dịch vụ host chưa sẵn sàng | Kiểm tra thứ tự khởi tạo và API host. |
| Plugin hoạt động trên máy này nhưng không máy khác | Khác ISA, ABI, thư viện hoặc phiên bản host | Kiểm tra artifact và nền tảng đích. |
| Crash sau khi unload | Còn callback, con trỏ hàm, thread hoặc object tham chiếu | Kiểm tra active calls và quyền sở hữu tài nguyên. |
| Không giải phóng được bộ nhớ module | Loader còn reference, host giữ đối tượng hoặc runtime không hỗ trợ unload | Kiểm tra tham chiếu và giới hạn môi trường. |
| Lần dùng đầu quá chậm | Chi phí nạp, liên kết, khởi tạo hoặc JIT bị dồn vào đường đầu tiên | Đo từng bước; cân nhắc preload có chọn lọc. |
| Nạp/dỡ liên tục gây chậm | Chính sách unload quá tích cực | Cache module hoặc giữ module theo thời gian không hoạt động. |

## 16. Cách thiết kế một plugin có thể dỡ bỏ an toàn

Một thiết kế dễ quản lý nên trả lời rõ các câu hỏi sau:

1. **Ai sở hữu plugin instance?** Host hay plugin tạo và giải phóng?
2. **Ai sở hữu tài nguyên?** Handle, buffer, callback, thread và task được tạo ở đâu; ai chịu trách nhiệm đóng?
3. **Làm sao ngừng nhận việc mới?** Có trạng thái quiescing hoặc API deactivate không?
4. **Làm sao biết không còn lệnh gọi đang chạy?** Có bộ đếm, khóa, epoch hay cơ chế chờ được xác định?
5. **Callback và đăng ký sự kiện được gỡ thế nào?** Có thể xác nhận không còn sự kiện nào gọi ngược vào plugin không?
6. **Phụ thuộc được giữ ra sao?** Module nào còn cần thư viện dùng chung?
7. **Unload có thực sự được hỗ trợ không?** Loader/host/runtime có bảo đảm khả năng này không?
8. **Nếu unload thất bại thì làm gì?** Giữ module ở trạng thái không hoạt động, báo lỗi, hay kết thúc tiến trình host trong trường hợp không thể phục hồi?

Nếu không trả lời được các câu hỏi về lệnh gọi đang hoạt động và tham chiếu còn tồn tại, thiết kế nên mặc định **không unload module trong khi tiến trình còn sống** hoặc chuyển plugin sang tiến trình riêng.

## 17. Những ngộ nhận cần tránh

**“Lazy loading luôn làm ứng dụng nhanh hơn.”** Nó có thể giảm startup, nhưng chuyển chi phí sang lần sử dụng đầu và có thể tăng độ trễ tại thời điểm đó.

**“Đã nạp thư viện nghĩa là mọi symbol đã được liên kết.”** Không nhất thiết. Một số tham chiếu có thể được giải quyết trì hoãn.

**“Plugin chỉ là một file thư viện.”** Plugin là thành phần mở rộng theo hợp đồng host; nó có thể là thư viện, module trung gian, script hoặc tiến trình riêng.

**“Xóa file plugin là unload.”** Không. Mã đã nạp có thể vẫn tồn tại trong bộ nhớ và còn được sử dụng.

**“Reference count về 0 luôn bảo đảm an toàn.”** Chỉ đúng nếu mọi dạng sử dụng đều được tính và không còn luồng thực thi/callback ngoài cơ chế đếm.

**“Host có thể dỡ module ngay sau khi ngừng hiển thị plugin.”** Không. Cần xử lý active call, thread, task, callback, object và phụ thuộc.

**“Mọi runtime đều có thể unload một module bất kỳ.”** Không. Một số môi trường chỉ hỗ trợ unload theo vùng tải hoặc không hỗ trợ dỡ mã trong vòng đời tiến trình.

**“Nạp động an toàn vì module được nạp sau khi ứng dụng chạy.”** Không. Mã được nạp vẫn có thể chạy với quyền của host; nguồn gốc, tính toàn vẹn và quyền cần được kiểm soát.

## 18. Câu hỏi tự kiểm tra

**Tình huống 1.** Một ứng dụng có mười plugin nhưng mỗi phiên chỉ dùng một plugin. Nạp tất cả ngay khi khởi động có lợi và bất lợi gì?

Có thể phát hiện lỗi phụ thuộc sớm và giảm trễ lần dùng đầu, nhưng làm tăng startup và bộ nhớ cho những plugin không được dùng. Nạp theo nhu cầu có thể phù hợp hơn nếu chi phí lần đầu chấp nhận được.

**Tình huống 2.** Một thư viện đã được nạp, nhưng lỗi thiếu symbol chỉ xuất hiện khi gọi một hàm hiếm dùng. Có thể giải thích thế nào?

Môi trường có thể đang dùng **lazy symbol binding** hoặc ứng dụng chỉ tra cứu symbol tường minh khi chức năng được gọi. Nạp thư viện và phân giải mọi symbol không nhất thiết xảy ra cùng lúc.

**Tình huống 3.** Plugin đã bị xóa khỏi danh sách giao diện nhưng tiến trình vẫn crash sau đó. Điều gì có thể còn tồn tại?

Có thể còn callback, con trỏ hàm, thread, task, object hoặc tham chiếu phụ thuộc trỏ vào mã plugin. Việc ẩn plugin khỏi giao diện không chứng minh mô-đun đã an toàn để unload.

**Tình huống 4.** Hai plugin cùng dùng thư viện C. Tắt plugin thứ nhất có nên dỡ thư viện C ngay không?

Không nếu plugin thứ hai vẫn sử dụng thư viện. Cần quản lý đồ thị phụ thuộc và chỉ dỡ thư viện khi không còn thành phần nào cần nó.

**Tình huống 5.** Một runtime không hỗ trợ unload module trong cùng tiến trình. Có cách tổ chức nào khác?

Có thể giữ module đến khi tiến trình kết thúc, tạo host hoặc worker riêng cho plugin để có thể kết thúc tiến trình đó, hoặc thiết kế lại ranh giới mô-đun. Mỗi lựa chọn có chi phí về bộ nhớ, IPC và vận hành.

## Tổng kết

Nạp mã theo nhu cầu giúp chương trình chỉ chuẩn bị những thành phần cần dùng, plugin giúp mở rộng chức năng qua hợp đồng với host, còn unload cho phép thu hồi mô-đun khi không còn sử dụng. Những kỹ thuật này liên quan đến **thời điểm nạp, cách liên kết phụ thuộc, khởi tạo trạng thái, quản lý lệnh gọi đang hoạt động và quyền sở hữu tài nguyên**.

Nạp thường dễ tổ chức hơn dỡ: trước khi giải phóng mã, host phải chắc chắn không còn thread, task, callback, object, symbol hoặc mô-đun phụ thuộc nào có thể truy cập nó. Một số môi trường không hỗ trợ unload tùy ý, vì vậy thiết kế cần xác định rõ khả năng thực tế của loader/runtime và có phương án giữ module hoặc cô lập plugin trong tiến trình riêng.

Hiểu vòng đời nạp–liên kết–khởi tạo–kích hoạt–ngừng hoạt động–dỡ bỏ giúp xây dựng ứng dụng mở rộng được, kiểm soát tài nguyên và tránh lỗi nghiêm trọng khi thay đổi thành phần trong lúc chương trình đang chạy.
