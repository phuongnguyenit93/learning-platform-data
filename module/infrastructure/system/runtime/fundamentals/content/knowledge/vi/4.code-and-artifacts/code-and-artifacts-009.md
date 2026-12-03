# Tạo tác có mã tự chứa và tạo tác cần dịch vụ runtime bên ngoài

## 1. Một chương trình được bàn giao dưới dạng gì?

Hai nhóm phát triển cùng xây dựng một chương trình xử lý dữ liệu. Nhóm thứ nhất giao một tệp thực thi, khởi chạy được trên máy đích phù hợp mà không phải cài riêng một máy ảo hoặc trình thông dịch. Nhóm thứ hai giao các tệp mã trung gian, yêu cầu máy đích đã có môi trường thực thi tương thích. Cả hai đều giao **tạo tác phần mềm** (*software artifact*) hợp lệ, nhưng trách nhiệm cung cấp mã, thư viện và các dịch vụ cần thiết nằm ở những nơi khác nhau.

Trong chương **Mã và tạo tác** của học phần **RUNTIME_FUNDAMENTALS**, bài này phân biệt **tạo tác có mã tự chứa** và **tạo tác cần dịch vụ runtime bên ngoài**. Học phần nghiên cứu runtime **độc lập với ngôn ngữ lập trình**: runtime ở đây là môi trường, cơ chế và dịch vụ giúp **một chương trình/phần mềm nói chung** hoạt động, không mặc định là runtime của bất kỳ ngôn ngữ, framework hay sản phẩm nào.

Ba câu hỏi dẫn đường là:

1. **Tạo tác mang theo những gì?** Mã nguồn, mã trung gian, mã máy, các thư viện, bộ máy thực thi hay dữ liệu?
2. **Khi triển khai còn cần lấy gì từ bên ngoài?** Trình thông dịch, máy ảo, bộ nạp, thư viện chia sẻ, dịch vụ hệ điều hành hoặc dịch vụ nền tảng?
3. **Ai chịu trách nhiệm cung cấp và cập nhật phần còn thiếu?** Nhóm phát triển, người vận hành, image triển khai, nền tảng lưu trữ hay hệ điều hành?

**Kết luận nền tảng:** «Tự chứa» luôn là **tự chứa đến một ranh giới đã nêu**, không có nghĩa tạo tác hoạt động hoàn toàn độc lập với phần cứng, hệ điều hành, quyền truy cập, dữ liệu hay mọi dịch vụ ngoài.

## 2. Định nghĩa: tạo tác, mã tự chứa và runtime bên ngoài

### 2.1. Tạo tác phần mềm là gì?

**Tạo tác** là đầu ra có thể lưu trữ, phân phối, kiểm thử hoặc triển khai của quá trình phát triển phần mềm. Tùy hệ thống, đó có thể là:

- Một tệp thực thi chứa mã máy cùng metadata.
- Một hoặc nhiều tệp thư viện chia sẻ.
- Mã trung gian/bytecode và tài nguyên đi kèm.
- Một gói chứa tệp thực thi, thư viện, cấu hình và dữ liệu.
- Một image hệ thống/container chứa nhiều lớp phần mềm.
- Một tập tệp mã nguồn được môi trường đích đọc và thực thi.

«Tạo tác» **không đồng nghĩa với một tệp** và **không bắt buộc chứa mã máy**. Đơn vị triển khai có thể là một tập tệp hoặc một image nhiều lớp. Khi so sánh, cần xác định ranh giới cụ thể: *một tệp*, *một gói ứng dụng* hay *toàn bộ image được bàn giao*.

### 2.2. Thế nào là tạo tác có mã tự chứa?

Trong phạm vi bài này, **tạo tác có mã tự chứa** là tạo tác chứa đủ phần mã thực thi cốt lõi của chương trình và những thành phần thực thi mà phương án đóng gói cam kết đi kèm, để chương trình không phải yêu cầu **một bộ máy thực thi ứng dụng riêng** đã được cài đặt bên ngoài ranh giới tạo tác ấy.

Ví dụ: một binary native chứa mã máy đã biên dịch và nhiều thư viện được liên kết tĩnh; hoặc một gói ứng dụng kèm cả bộ máy thực thi/môi trường runtime cần thiết. Hai ví dụ đạt tính «tự chứa» bằng **cơ chế khác nhau**.

Không nên hiểu rằng tất cả thư viện hay dịch vụ của ứng dụng luôn nằm bên trong. Một binary có mã máy tự chứa vẫn có thể cần **dynamic linker**, thư viện dùng chung hoặc giao diện hệ thống; một gói kèm runtime vẫn có thể gọi dịch vụ mạng, cơ sở dữ liệu hoặc phần cứng.

### 2.3. Thế nào là tạo tác cần dịch vụ runtime bên ngoài?

**Tạo tác phụ thuộc runtime bên ngoài** cần một thành phần nằm **ngoài ranh giới tạo tác** cung cấp khả năng nạp, kiểm tra, biên dịch hoặc thực thi mã, hay hỗ trợ những dịch vụ không được đóng gói kèm.

Ví dụ:

- Gói bytecode cần máy ảo tương thích đã được cài trên máy đích.
- Mã nguồn/script cần một trình thông dịch bên ngoài gói.
- Một module WebAssembly cần host runtime tương thích với các giao diện module sử dụng.
- Mã cho trình duyệt được thực thi bởi engine và API mà trình duyệt cung cấp.
- Binary native cần thư viện chia sẻ tại máy đích hoặc các phiên bản dịch vụ hệ điều hành tương thích.

Những dạng phụ thuộc này **không giống hệt nhau**. «Có runtime bên ngoài» có thể nói về **bộ máy thực thi mã**, **thư viện chạy chung** hoặc **dịch vụ nền tảng**. Khi làm việc thực tế, phải gọi đúng tên phần phụ thuộc.

## 3. Ba trục phân loại không nên nhập làm một

| Trục xem xét | Các khả năng điển hình | Câu hỏi thực tế |
| --- | --- | --- |
| **Biểu diễn mã** | Mã nguồn, mã trung gian/bytecode, mã máy native | CPU chạy trực tiếp mã của ứng dụng hay có bộ thông dịch/máy ảo tham gia? |
| **Vị trí thành phần runtime** | Kèm trong gói, tích hợp vào executable, cài ngoài gói, do nền tảng cung cấp | Ai cung cấp bộ máy/thư viện cần thiết? |
| **Cách liên kết và nạp phụ thuộc** | Liên kết tĩnh, liên kết động, nạp plugin theo nhu cầu, gọi dịch vụ từ xa | Thành phần được kết hợp khi build, khi nạp hay khi chương trình chạy? |

Một tạo tác **native** chưa chắc **tự chứa mọi phụ thuộc**; nó có thể liên kết động với nhiều thư viện. Một tạo tác **bytecode** chưa chắc **cần người dùng cài runtime riêng**; người phát triển có thể đóng gói bytecode cùng máy ảo phù hợp. Một executable **liên kết tĩnh** vẫn có thể gọi dịch vụ hệ điều hành.

Đây là lý do không thể phân loại đúng chỉ bằng đuôi tệp, tên ngôn ngữ hay câu «đã biên dịch rồi».

### Ví dụ các cấu hình triển khai

| Cấu hình minh họa | Bên trong tạo tác đang xét | Bên ngoài tạo tác còn cần | Đánh giá tính tự chứa |
| --- | --- | --- | --- |
| **Native, liên kết tĩnh phần lớn thư viện** | Mã máy chương trình, mã thư viện được liên kết | Hệ điều hành/ABI tương thích, dịch vụ và tài nguyên hệ thống | Tự chứa tương đối về mã và thư viện đã liên kết |
| **Native, liên kết động** | Mã máy, thông tin tham chiếu thư viện | Bộ nạp, thư viện chia sẻ đúng phiên bản/ABI, hệ điều hành | Có mã máy nhưng vẫn phụ thuộc thư viện ngoài |
| **Gói bytecode cần runtime cài sẵn** | Bytecode, metadata, tài nguyên | Máy ảo hoặc môi trường thực thi tương thích | Phụ thuộc bộ máy runtime ngoài |
| **Gói ứng dụng kèm runtime** | Bytecode hoặc mã, bộ máy runtime và thư viện liên quan | OS/hệ thống đích phù hợp, dịch vụ ngoài nếu có | Tự chứa trong ranh giới gói ứng dụng |
| **Script triển khai trong môi trường host** | Mã/script và tài nguyên | Trình thông dịch/engine và API của host | Phụ thuộc host runtime ngoài |
| **Container image chứa ứng dụng và runtime** | Các lớp filesystem gồm ứng dụng, runtime, thư viện | Container runtime, nhân hệ điều hành host, kiến trúc/hạ tầng phù hợp | Có thể tự chứa trong image, không tự chứa cả hệ thống |

Các hàng là **mô hình khả dĩ**, không khẳng định mọi hệ sinh thái có cùng cấu trúc hoặc khả năng đóng gói.

## 4. Sơ đồ: ranh giới đóng gói thay đổi phụ thuộc ra sao?

```mermaid
flowchart LR
  subgraph A["A — Gói ứng dụng có mã tự chứa"]
    A1["Mã máy / mã ứng dụng"]
    A2["Thư viện hoặc runtime đóng gói kèm"]
    A1 --> A2
  end
  subgraph B["B — Gói phụ thuộc runtime bên ngoài"]
    B1["Mã nguồn / bytecode / module"]
  end
  subgraph E["Môi trường được cung cấp bên ngoài gói"]
    R["Máy ảo / trình thông dịch / thư viện runtime"]
    OS["Hệ điều hành, dịch vụ hệ thống"]
    HW["Phần cứng / CPU"]
    R --> OS --> HW
  end
  A2 --> OS
  B1 --> R
```

Ở nhánh A, một phần công việc mà nhánh B giao cho môi trường đích đã được **tích hợp vào tạo tác**. Nhưng cả hai nhánh vẫn phải hoạt động trên một môi trường tương thích. Sơ đồ chỉ tập trung vào thành phần thực thi; ứng dụng thực tế có thể còn cần mạng, dữ liệu, cấu hình, chứng chỉ, thiết bị hoặc dịch vụ từ xa.

**Lưu ý thuật ngữ:** trong nhánh A, «runtime đóng gói kèm» có thể là bộ máy thực thi, thư viện hỗ trợ hoặc cả hai. Với một executable native, không nhất thiết tồn tại một máy ảo riêng; CPU có thể trực tiếp thực thi mã máy ứng dụng.

## 5. Đóng gói runtime khác với liên kết tĩnh

Hai cách thường bị coi là một:

**Liên kết tĩnh (*static linking*)** kết hợp mã từ thư viện vào tệp đầu ra trong một giai đoạn build/link. Điều này có thể giảm nhu cầu nạp các thư viện chia sẻ tương ứng ở máy đích. Tuy nhiên, vẫn có thể còn thư viện khác dùng liên kết động, tài nguyên ngoài, plugin hoặc hệ điều hành.

**Đóng gói runtime (*bundling runtime*)** đưa bộ máy thực thi và/hoặc thư viện hỗ trợ vào **cùng gói phân phối** với ứng dụng. Runtime có thể tồn tại dưới dạng tệp thư viện, executable phụ hoặc các thành phần riêng trong gói, và vẫn được nạp động khi ứng dụng bắt đầu.

| Vấn đề | Liên kết tĩnh | Đóng gói runtime |
| --- | --- | --- |
| Đơn vị tập trung | Tệp binary đầu ra và mã thư viện được gộp | Gói phân phối có thể gồm nhiều tệp |
| Thời điểm kết hợp | Thường tại build/link | Thường tại build/package |
| Mức phụ thuộc bên ngoài giảm | Các thư viện đã được link tĩnh | Bộ máy và thư viện runtime đã kèm trong gói |
| Có cần OS? | Có, với ứng dụng chạy trên OS | Có, với ứng dụng chạy trên OS |
| Có còn nạp động? | Có thể | Có thể |
| Bản thân nó có đảm bảo portable? | Không | Không |

Một sản phẩm có thể đồng thời **liên kết tĩnh một số thư viện**, **đóng gói máy ảo** và **nạp động một plugin**. Ba điều này không mâu thuẫn.

### Phụ thuộc runtime khác phụ thuộc nghiệp vụ

Giả sử ứng dụng cần một máy ảo để chạy bytecode, một thư viện mã hóa để xử lý dữ liệu và một máy chủ cơ sở dữ liệu để lưu trữ.

- **Máy ảo** là thành phần trong chuỗi **thực thi mã**.
- **Thư viện mã hóa** là phụ thuộc mã/thư viện; có thể được đóng gói hoặc cung cấp ngoài.
- **Máy chủ cơ sở dữ liệu** là **dịch vụ ứng dụng từ xa**, không phải bộ máy trực tiếp thực thi bytecode.

Trong đánh giá triển khai, cả ba đều quan trọng; nhưng gọi tất cả là «runtime» làm mất khả năng chẩn đoán chính xác.

## 6. Từ build đến lúc chạy: thành phần nào được yêu cầu ở mỗi bước?

```mermaid
flowchart TD
  SRC["Mã nguồn và định nghĩa phụ thuộc"] --> BUILD["Biên dịch / xây dựng"]
  BUILD --> PACK["Đóng gói tạo tác"]
  PACK --> DIST["Phân phối tới môi trường đích"]
  DIST --> CHECK{"Đủ thành phần và tương thích?"}
  CHECK -->|"Không"| FAIL["Không thể khởi động hoặc nạp thành phần"]
  CHECK -->|"Có"| LOAD["Nạp mã / khởi tạo runtime"]
  LOAD --> RUN["Thực thi chương trình"]
  RUN --> DYN{"Cần thành phần theo nhu cầu?"}
  DYN -->|"Có"| DL["Nạp plugin / tìm dịch vụ hoặc thư viện"]
  DL --> RUN
  DYN -->|"Không"| RUN
```

**Build thành công không đồng nghĩa chạy thành công.** Các kiểm tra khi build chỉ xác nhận điều kiện đã biết tại môi trường build. Tại nơi triển khai có thể xuất hiện:

1. **Sai hệ điều hành hoặc kiến trúc CPU**: binary native được tạo cho một định dạng/kiến trúc khác.
2. **Sai ABI hoặc thư viện động**: tên/thứ tự/phiên bản symbol, giao ước gọi hàm hoặc giao diện thư viện không tương thích.
3. **Thiếu máy ảo hoặc trình thông dịch**: tạo tác bytecode/script phụ thuộc một engine mà máy đích chưa cung cấp.
4. **Khác phiên bản runtime**: bytecode hoặc API yêu cầu tính năng không có ở runtime hiện tại.
5. **Thiếu quyền/tài nguyên**: hệ thống từ chối đọc tệp, tạo tiến trình hoặc ánh xạ vùng nhớ.
6. **Phụ thuộc được nạp muộn**: ứng dụng khởi động thành công, nhưng lỗi chỉ xuất hiện khi chức năng tùy chọn được gọi.

Một gói được xem là «tự chứa» vẫn có thể gặp các lỗi 1, 5 hoặc 6; nếu một thành phần được nạp động từ nơi khác thì còn có thể gặp lỗi 2–4. Vì thế mô tả kỹ thuật tốt cần nói **đã tự chứa những thành phần nào**.

## 7. Mã máy và mã trung gian cần những thành phần nào để thực thi?

### 7.1. Tạo tác chứa mã máy

Với một chương trình native, ít nhất một phần mã ứng dụng đã được chuyển sang **chỉ thị máy** phù hợp với kiến trúc CPU cụ thể. Khi chạy, hệ thống nạp tệp thực thi, chuẩn bị không gian địa chỉ, giải quyết những phụ thuộc còn cần thiết và chuyển điều khiển tới điểm vào chương trình.

Những yếu tố có thể cần:

- CPU có tập lệnh tương thích với mã được sinh ra.
- Định dạng binary, bộ nạp và giao diện OS/ABI tương thích.
- Thư viện liên kết động mà tạo tác không chứa.
- Tài nguyên hệ thống như bộ nhớ, quyền I/O, đường dẫn và cấu hình.

Điều này **không đòi hỏi** một máy ảo ngôn ngữ độc lập nếu chương trình chạy trực tiếp mã native. Nhưng vẫn cần những dịch vụ của nền tảng mà chương trình sử dụng.

### 7.2. Tạo tác chứa mã trung gian hoặc bytecode

Bytecode thường được định nghĩa cho một **máy trừu tượng**. Máy ảo, bộ thông dịch hoặc bộ JIT tương thích cần nạp, kiểm tra và thực thi/biên dịch mã trung gian đó.

```text
Tạo tác bytecode
      |
      v
Máy ảo / engine tương thích
      |         \
      |          +--> Có thể biên dịch JIT thành mã máy
      v
Hành vi chương trình trên nền tảng thực
```

Tạo tác chứa bytecode có thể **nhỏ hơn** khi máy đích đã có engine dùng chung, nhưng đổi lại phải bảo đảm engine thực sự tồn tại và đúng phiên bản. Nếu engine được đóng gói ngay trong ứng dụng, gói có thể tự chứa hơn nhưng **lớn hơn**, và nhà phát hành thường phải tự cập nhật engine ấy khi có bản sửa lỗi.

Bytecode cũng **không tự động portable đến mọi máy**: nó chỉ chạy nơi có môi trường hiểu định dạng và các API cần thiết. Các lệnh thao tác mạng, tệp hoặc giao diện thiết bị còn phụ thuộc quyền và khả năng mà host cung cấp.

### 7.3. Mã nguồn/script và runtime của môi trường chủ

Với script hay mã nguồn được phát hành trực tiếp, môi trường đích cần công cụ phân tích và thực thi mã ở thời điểm chạy. Công cụ ấy có thể thông dịch trực tiếp, sinh bytecode nội bộ hoặc JIT một phần; chi tiết phụ thuộc hệ thống.

Mã chạy trong trình duyệt là ví dụ rõ về **host-provided runtime**: nhà phát triển phân phối mã ứng dụng, còn trình duyệt cung cấp engine thực thi và các giao diện host. Cách đóng gói này chia sẻ engine giữa nhiều ứng dụng nhưng cũng đòi hỏi tương thích với môi trường của người dùng.

### 7.4. Mã có thể chạy trên nhiều nền tảng bằng cách nào?

Có ít nhất hai chiến lược:

- **Tạo ra nhiều bản native**: build riêng cho từng cặp OS/CPU/ABI đích, có thể kèm những thư viện cần thiết.
- **Phát hành biểu diễn trung gian**: dùng một định dạng chung rồi yêu cầu mỗi nền tảng cung cấp máy ảo/engine tương ứng.

Cả hai đều có **hợp đồng tương thích**. Khả năng di chuyển của mã phụ thuộc không chỉ định dạng mà còn API, dữ liệu, quyền và môi trường thực tế.

## 8. «Tự chứa» đến mức nào? Thiết lập ranh giới trước khi đánh giá

Xem xét một ứng dụng được bàn giao dưới dạng `AppBundle/`:

```text
AppBundle/
  app-executable
  runtime/
    engine
    support-libraries/
  resources/
    config.defaults
```

Đây là **cây thư mục minh họa** cho gói tự chứa một bộ máy runtime, không phải cấu trúc bắt buộc của công nghệ nào. Nếu chỉ nhận xét tệp `app-executable` thì bộ máy vẫn nằm **ngoài tệp**; nếu nhận xét **toàn bộ `AppBundle/`** thì bộ máy nằm **trong gói**. Cùng sản phẩm nhưng kết luận «tự chứa» khác nhau vì **đơn vị so sánh khác nhau**.

Một mô hình khác:

```text
ApplicationPackage/
  app.bytecode
  resources/
    config.defaults

TargetEnvironment/
  compatible-runtime-engine
  system-libraries
  operating-system
```

Ở đây, chính sách triển khai dựa vào một **runtime ngoài gói**. Nếu runtime chưa được cài, ứng dụng có thể không khởi chạy được; nếu nhiều ứng dụng cùng dùng runtime đó, người vận hành có thể quản lý bản cập nhật tập trung.

Để mô tả tạo tác rõ ràng, nên ghi **ít nhất**: đơn vị tạo tác, biểu diễn mã, runtime cần có, phiên bản tối thiểu/tương thích, kiến trúc/hệ điều hành được hỗ trợ và danh sách phụ thuộc nạp ngoài gói.

## 9. Container image có phải là tạo tác tự chứa hoàn toàn?

Container image có thể đóng gói ứng dụng, trình thông dịch/máy ảo và thư viện user-space, từ đó giảm khác biệt giữa các môi trường triển khai. Trong ranh giới **filesystem của image**, nhiều phụ thuộc vốn phải cài riêng trên máy đã được đưa vào gói.

Nhưng container thông thường:

- **Dùng nhân hệ điều hành của host**; không chứa một nhân độc lập chạy riêng như mỗi máy ảo toàn phần.
- Cần **container runtime**, cấu hình, quyền và các tính năng phù hợp trên host.
- Vẫn phụ thuộc **kiến trúc CPU**, giao diện kernel, driver, mạng, storage và tài nguyên cấp cho container.
- Có thể gọi cơ sở dữ liệu, hàng đợi hoặc dịch vụ mạng nằm ngoài image.

Do đó, phát biểu đúng là: **«Image có thể tự chứa phần lớn các thư viện và bộ máy runtime ở user space cần cho ứng dụng»**, thay vì «image mang theo toàn bộ môi trường thực thi, không phụ thuộc host».

Ví dụ, một image chứa ứng dụng và bộ thông dịch nhưng đòi một system call mà nhân host không hỗ trợ vẫn có thể thất bại. Tương tự, image được xây dựng cho một kiến trúc CPU chưa chắc chạy được trên host kiến trúc khác nếu không có lớp tương thích phù hợp.

## 10. Đánh đổi giữa tạo tác tự chứa và phụ thuộc runtime bên ngoài

| Tiêu chí | Gói mang nhiều thành phần thực thi | Gói dùng runtime ngoài |
| --- | --- | --- |
| **Chuẩn bị môi trường** | Giảm yêu cầu cài sẵn engine/thư viện tương ứng | Cần cài đặt, cấu hình hoặc chọn đúng môi trường |
| **Kích thước gói** | Thường lớn hơn nếu mang theo cả engine/thư viện | Có thể nhỏ hơn khi môi trường đã cung cấp chung |
| **Kiểm soát phiên bản** | Nhà phát triển dễ cố định phiên bản trong gói | Phiên bản do môi trường/đơn vị vận hành quản lý |
| **Bản vá bảo mật** | Các bản sao runtime đóng gói cần được cập nhật/phát hành lại | Runtime dùng chung có thể được cập nhật tập trung, nhưng phải kiểm tra tương thích |
| **Chia sẻ mã và bộ nhớ** | Có thể trùng lặp thư viện giữa nhiều gói | Có cơ hội dùng chung thư viện, cache hoặc engine tùy nền tảng |
| **Tương thích hệ thống đích** | Vẫn cần kiểm tra OS, CPU, ABI, quyền và API | Cần kiểm tra thêm phiên bản và khả năng runtime ngoài |
| **Triển khai offline** | Dễ chủ động hơn nếu mọi phụ thuộc cần thiết đã được đóng gói | Phải bảo đảm runtime/phụ thuộc đã được chuẩn bị offline |
| **Sửa lỗi hoặc nâng cấp hàng loạt** | Có thể cần cập nhật nhiều tạo tác | Có thể cập nhật một thành phần chung, với rủi ro ảnh hưởng nhiều ứng dụng |
| **Chẩn đoán lỗi** | Dễ khoanh vùng phiên bản đã bundle; vẫn có thể lỗi tương tác host | Cần kiểm tra trạng thái và phiên bản runtime tại nơi chạy |

Các xu hướng trên **không phải quy luật tuyệt đối**. Một image sử dụng nhiều lớp chia sẻ có thể tiết kiệm dung lượng hơn nhiều gói tự chứa riêng lẻ; một runtime cài chung có thể bị ứng dụng khóa phiên bản khiến quản lý khó hơn. Hãy đánh giá bằng phương thức đóng gói và vận hành thực tế.

### Kiểm soát phiên bản đi đôi với trách nhiệm cập nhật

Khi giao một gói kèm runtime, nhóm phát hành chủ động quyết định **đúng phiên bản nào** sẽ chạy. Điều đó hỗ trợ tính tái lập, nhưng không miễn trừ trách nhiệm theo dõi bản vá của các thư viện/runtime bên trong gói.

Khi phụ thuộc runtime do nền tảng quản lý, nhiều ứng dụng có thể nhận bản sửa lỗi thông qua một quy trình chung. Tuy nhiên, việc nâng cấp có thể làm thay đổi API, hành vi hoặc ABI, nên cần có **chính sách tương thích và kiểm thử**.

## 11. Phụ thuộc được phân giải tại thời điểm nào?

Nói «cần runtime bên ngoài» chỉ có ích khi biết **lúc nào thiếu hụt sẽ bộc lộ**.

| Thời điểm | Việc có thể xảy ra | Dạng lỗi điển hình |
| --- | --- | --- |
| **Build/link** | Bộ liên kết tìm định nghĩa symbol, kết hợp mã hoặc ghi thông tin phụ thuộc | Thiếu thư viện tại môi trường build, không giải quyết được symbol |
| **Cài đặt/triển khai** | Trình cài kiểm tra hoặc cung cấp runtime phụ thuộc | Không có phiên bản hỗ trợ, thiếu quyền cài |
| **Nạp/khởi động** | Loader tìm shared library, engine tìm module hoặc kiểm tra định dạng bytecode | Thiếu file, sai kiến trúc, sai ABI, phiên bản không tương thích |
| **Lúc thực thi** | Chức năng mới yêu cầu nạp plugin hoặc gọi API chưa từng dùng | Thư viện/host API thiếu tại thời điểm sử dụng, plugin không tải được |

Một ứng dụng có thể **khởi động được nhưng vẫn chưa kiểm tra hết mọi phụ thuộc**. Phần mềm thường nạp module theo nhu cầu; một số hệ thống trì hoãn phân giải symbol hoặc tải tài nguyên cho đến khi thực sự dùng. Vì thế smoke test chỉ mở ứng dụng không đủ để xác nhận toàn bộ khả năng triển khai.

### Hai tình huống thường gây nhầm lẫn

**Tình huống A — bản native liên kết động không chạy trên máy mới.** Tệp thực thi đã chứa mã máy, nhưng loader báo thiếu thư viện chia sẻ hoặc không tìm được phiên bản ABI phù hợp. Nguyên nhân nằm ở **phụ thuộc bên ngoài**, không phải mã nguồn chưa được biên dịch.

**Tình huống B — gói bytecode chạy được trên môi trường kiểm thử, lỗi ở production.** Production có máy ảo nhưng phiên bản quá cũ hoặc không cung cấp API cần thiết. Câu «đã cài runtime» chưa đủ: cần xác minh **đúng runtime, đúng phiên bản và đúng tính năng**.

## 12. Ví dụ xuyên suốt: một chương trình chuyển đổi dữ liệu

Giả sử chương trình đọc tệp, chuẩn hóa bản ghi và xuất kết quả. Logic nghiệp vụ giống nhau, nhưng có ba cách bàn giao:

**Phương án A: một executable native, liên kết tĩnh phần lớn mã thư viện.**

```text
Delivery A:
  converter-native

Đích cần:
  OS + kiến trúc CPU + ABI tương thích
  quyền truy cập file và tài nguyên
```

Máy không cần cài một máy ảo ngôn ngữ riêng chỉ để thực thi mã của ứng dụng. Tuy nhiên, binary vẫn cần kernel và các giao diện OS, và có thể có những phụ thuộc động chưa được liên kết tĩnh.

**Phương án B: gói mã trung gian, yêu cầu runtime có sẵn.**

```text
Delivery B:
  converter.bytecode
  rules.dat

Đích cần:
  runtime-engine tương thích
  OS/host + quyền truy cập file
```

Gói có thể nhỏ; bộ máy thực thi được quản lý riêng. Máy đích không có runtime hoặc có bản không tương thích thì không thể xử lý mã đúng như mong đợi.

**Phương án C: gói gồm mã trung gian và runtime.**

```text
Delivery C:
  converter.bytecode
  runtime-engine/
  rules.dat

Đích cần:
  OS/host và kiến trúc tương thích với runtime đi kèm
  quyền truy cập file
```

Người dùng không phải cài riêng runtime ứng dụng, nhưng đơn vị phát hành phải cập nhật phần runtime được đóng gói khi có sửa lỗi hoặc thay đổi yêu cầu tương thích.

| Yêu cầu vận hành | A | B | C |
| --- | --- | --- | --- |
| Không muốn cài máy ảo/trình thông dịch riêng | Thường phù hợp | Cần chuẩn bị engine | Phù hợp vì đã bundle engine |
| Muốn runtime được vá tập trung tại máy đích | Không áp dụng theo cùng cách cho mã native; còn phụ thuộc shared libs | Thuận lợi nếu nền tảng quản lý engine | Phải có cơ chế cập nhật engine trong từng gói/image |
| Muốn kiểm soát chính xác phiên bản engine ứng dụng | Không nhất thiết có engine riêng | Phụ thuộc chính sách môi trường | Dễ cố định khi đóng gói |
| Triển khai nhiều kiến trúc CPU | Cần binary phù hợp mỗi kiến trúc hoặc cơ chế tương thích | Cần engine hỗ trợ các đích và bytecode/API tương thích | Cần bundle engine phù hợp từng đích |

Không có phương án **tốt nhất cho mọi trường hợp**. Điều quan trọng là hợp đồng triển khai rõ ràng và bộ kiểm tra hoạt động đúng trên môi trường mục tiêu.

## 13. Ví dụ cấu hình khai báo phụ thuộc

Một tài liệu bàn giao đơn giản nên nêu rõ những gì tạo tác cung cấp và những gì đích cần có. Pseudocode sau chỉ minh họa **metadata khái niệm**, không thuộc chuẩn gói cụ thể:

```yaml
artifact:
  name: converter
  codeFormat: intermediate-code
  includesRuntimeEngine: false

executionRequirements:
  engine:
    interface: compatible-vm
    minimumVersion: "3.0"
  host:
    osFamilies: ["supported-os-a", "supported-os-b"]
  permissions:
    - read-input-file
    - write-output-directory
```

Ví dụ trên cho biết bytecode **không kèm engine**. Nếu đổi thành `includesRuntimeEngine: true`, tài liệu phải nêu rõ **phiên bản engine, kiến trúc hỗ trợ và cách cập nhật**. Chỉ thay một cờ metadata mà không mang theo engine thật thì không làm gói trở nên tự chứa.

Với native executable, metadata có thể mô tả hệ điều hành, kiến trúc, ABI và các shared libraries bắt buộc; khi đã liên kết tĩnh một thư viện thì không nên liệt kê thư viện đó như phụ thuộc được nạp riêng ở máy đích.

## 14. Kiểm chứng tạo tác tại môi trường đích

Để xác minh một sản phẩm thực sự đạt mức tự chứa được tuyên bố, kiểm thử nên đi qua **bốn lớp**:

1. **Kiểm kê tạo tác**: có đúng tệp thực thi/bytecode, thư viện, engine, cấu hình và tài nguyên đã công bố không?
2. **Kiểm tra phụ thuộc nạp mã**: binary cần thư viện dùng chung nào? Module cần engine, API hay phiên bản bytecode nào? Có thể thiếu khi chạy?
3. **Kiểm tra khả năng tương thích đích**: hệ điều hành, kiến trúc CPU, ABI, quyền hệ thống và các tính năng OS/host có đáp ứng không?
4. **Kiểm tra luồng nghiệp vụ**: khởi động, xử lý chức năng chính, chức năng tùy chọn, tải plugin theo nhu cầu và xử lý lỗi tài nguyên.

Một bảng tiêu chí nghiệm thu mẫu:

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Tạo tác chạy trên môi trường sạch theo danh sách hỗ trợ | Không đòi cài ngầm một engine đã được cam kết kèm gói |
| Liệt kê phụ thuộc runtime ngoài gói | Tên, phiên bản, API/ABI và đơn vị chịu trách nhiệm cung cấp rõ ràng |
| Chạy ở đúng kiến trúc/OS đã công bố | Khởi động và xử lý nghiệp vụ đúng |
| Cố ý thiếu runtime ngoài gói | Thông báo lỗi rõ ràng và có hướng dẫn khắc phục |
| Gọi các tính năng nạp muộn | Không phát sinh phụ thuộc chưa được khai báo |
| Kiểm thử cập nhật runtime và thư viện | Biết cách triển khai bản vá và kiểm tra tương thích |

Khi kiểm chứng, nên dùng môi trường sạch hoặc cô lập theo cách có thể lặp lại. Nếu thử trên máy nhà phát triển đã cài nhiều runtime và thư viện, một gói được tưởng là tự chứa có thể đang **vô tình dùng phụ thuộc ngoài gói**.

### Chẩn đoán theo câu hỏi nguyên nhân

**Không khởi động được:** xác định định dạng tạo tác; kiểm tra kiến trúc/OS, loader, runtime engine và shared libraries.

**Khởi động được nhưng một chức năng lỗi:** kiểm tra module/plugin nạp muộn, API host, quyền tài nguyên hoặc dịch vụ được gọi khi thực thi.

**Chỉ lỗi trên một số máy:** so sánh phiên bản runtime, ABI, thư viện, chính sách bảo mật, CPU features và cấu hình đích.

**Sau cập nhật có lỗi hàng loạt:** xác định runtime được cập nhật tập trung hay được bundle riêng; so sánh các thay đổi giao diện và chính sách phân phối.

## 15. Tính di động và khả năng tái lập không đến từ «tự chứa» một mình

Một tạo tác bao gồm nhiều mã **chưa chắc có tính di động cao**. Binary native gói rất đầy đủ có thể vẫn chỉ chạy trên một kiến trúc CPU và hệ điều hành nhất định. Ngược lại, một gói bytecode nhỏ có thể chạy trên nhiều hệ thống nếu mỗi hệ thống cung cấp một engine tương thích.

**Tính di động (portability)** là khả năng chạy trong nhiều môi trường đích phù hợp. **Tính tái lập (reproducibility)** là khả năng tạo ra hoặc vận hành kết quả nhất quán dưới những điều kiện được kiểm soát. **Tính tự chứa (self-containment)** chỉ cho biết những thành phần nào được tích hợp trong ranh giới tạo tác.

| Thuộc tính | Câu hỏi kiểm chứng |
| --- | --- |
| **Self-contained** | Gói đã chứa bộ máy/thư viện mã nào, còn cần gì ngoài? |
| **Portable** | Có thể hoạt động trên những CPU, OS, ABI, engine và host API nào? |
| **Reproducible build** | Đầu vào, công cụ, phiên bản và quy trình build có được cố định để tạo kết quả kiểm chứng được không? |
| **Reproducible deployment** | Gói, môi trường, cấu hình và dữ liệu có được xác định đủ để hành vi lặp lại không? |
| **Maintainable** | Khi runtime/thư viện có lỗi hoặc lỗ hổng, ai cập nhật và triển khai bản sửa? |

Ví dụ, bundle engine phiên bản cố định làm giảm sự biến thiên giữa các máy, nhưng không giải quyết khác biệt về thời gian hệ thống, quyền truy cập, kiến trúc, dữ liệu hoặc dịch vụ mạng. Đồng thời, nếu bundle đó không được cập nhật, lợi ích ổn định phiên bản có thể đi kèm rủi ro bảo trì.

## 16. Cách chọn phương án đóng gói phù hợp

Có thể ra quyết định theo các bước sau:

1. **Xác định đối tượng sử dụng**: máy cá nhân, thiết bị nhúng, server, container, nền tảng được quản trị tập trung hay browser/host do bên khác kiểm soát.
2. **Xác định ranh giới bàn giao**: một file, thư mục ứng dụng, image hay một hệ thống đã cài đặt sẵn nhiều thành phần.
3. **Liệt kê những phụ thuộc cần khi chạy**: engine, thư viện, OS/ABI, API, plugin, quyền, tài nguyên và dịch vụ ngoài.
4. **Chọn trách nhiệm cung cấp**: đóng gói kèm từng ứng dụng hay yêu cầu môi trường đích cung cấp và quản lý tập trung.
5. **Đánh giá đánh đổi**: kích thước, triển khai offline, số phiên bản phải duy trì, an ninh, khả năng cập nhật và hỗ trợ nhiều nền tảng.
6. **Thử trên môi trường sạch và môi trường mục tiêu**: xác nhận hợp đồng triển khai bằng kết quả chạy thật, bao gồm cả tính năng nạp muộn.

Một tình huống **hợp lý để bundle** là ứng dụng triển khai trên nhiều máy người dùng khó kiểm soát phiên bản engine, cần hạn chế thao tác cài đặt và muốn cố định phiên bản. Một tình huống **hợp lý để dùng runtime ngoài** là môi trường server có đội vận hành quản lý engine chung, kiểm thử tương thích tập trung và cần cập nhật nhiều ứng dụng đồng loạt.

Việc lựa chọn không nhất thiết là nhị phân: một ứng dụng có thể **bundle engine cốt lõi**, liên kết động với thư viện hệ thống, tải plugin theo yêu cầu và gọi dịch vụ bên ngoài.

## 17. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Biên dịch thành mã máy nghĩa là tạo tác tự chứa hoàn toàn.» | Mã máy vẫn có thể cần thư viện động, loader, OS/ABI và dịch vụ ngoài. |
| «Tạo tác tự chứa không cần runtime.» | Có thể đã **đóng gói runtime vào gói** hoặc tích hợp mã hỗ trợ; chương trình vẫn hoạt động trong môi trường runtime của hệ thống theo nghĩa rộng. |
| «Runtime bên ngoài luôn là lỗi thiết kế.» | Dùng chung engine/thư viện giúp giảm kích thước và hỗ trợ bảo trì tập trung trong những môi trường phù hợp. |
| «Liên kết tĩnh là đóng gói cả máy ảo.» | Liên kết tĩnh là cơ chế kết hợp thư viện; bundle engine là quyết định đóng gói có thể độc lập. |
| «Bytecode chắc chắn cần cài runtime riêng.» | Có thể phân phối bytecode cùng engine trong một gói tự chứa. |
| «Có container image là không còn phụ thuộc host.» | Container thường cần container runtime và dùng nhân OS của host. |
| «Chạy được ở máy phát triển nghĩa là không có phụ thuộc ngoài gói.» | Máy phát triển có thể đã cài các thư viện, engine hoặc cấu hình hỗ trợ. |
| «Build thành công nghĩa là runtime bên ngoài tương thích.» | Tương thích phải được kiểm tra tại môi trường triển khai và khi thực thi các tính năng. |
| «Gói lớn hơn luôn chạy nhanh hơn.» | Kích thước gói không quyết định trực tiếp hiệu năng CPU, I/O hoặc startup. |
| «Tự chứa và đa nền tảng là một.» | Self-contained nói về phụ thuộc được gói mang theo; đa nền tảng nói về các môi trường đích được hỗ trợ. |

## 18. Tự kiểm tra

**Câu 1.** Một tệp native đã liên kết tĩnh phần lớn thư viện. Khi mang sang máy khác, hệ điều hành báo không hỗ trợ định dạng executable. Tại sao đây không mâu thuẫn với tính tự chứa?

**Câu 2.** Một ứng dụng bytecode và engine thực thi được phát hành trong cùng một thư mục. Nhận xét nào đúng hơn: «ứng dụng không sử dụng runtime» hay «ứng dụng đã bundle runtime trong ranh giới gói»?

**Câu 3.** Một ứng dụng browser chỉ phát hành mã ứng dụng. Đơn vị nào cung cấp engine và những host API có thể sử dụng?

**Câu 4.** Một container image có đầy đủ thư viện user-space nhưng không chạy trên host vì kernel thiếu tính năng cần thiết. Điều này minh họa giới hạn nào?

**Câu 5.** Hai ứng dụng cùng dùng runtime cài tập trung. Khi runtime được nâng cấp, những lợi ích và rủi ro vận hành nào có thể xuất hiện?

**Câu 6.** Một ứng dụng chạy được sau khi mở, nhưng bấm chức năng «Xuất báo cáo» mới báo thiếu plugin. Điều này liên quan thời điểm nào của việc giải quyết phụ thuộc?

**Câu 7.** Một nhóm phát hành một binary cho OS và CPU X. Muốn sử dụng trên OS và CPU Y, họ nên kiểm tra những yếu tố gì ngoài việc binary có đầy đủ thư viện?

### Gợi ý đáp án

1. **Tự chứa là tương đối.** Binary vẫn cần OS, định dạng tệp thực thi, loader, kiến trúc CPU và ABI tương thích.
2. **Đã bundle runtime trong ranh giới gói.** Chương trình vẫn sử dụng engine để thực thi bytecode.
3. **Trình duyệt hoặc môi trường host** cung cấp engine và các API khả dụng, theo phiên bản, quyền và chính sách tương ứng.
4. **Container không mang theo toàn bộ nhân hệ điều hành host**. Tạo tác tự chứa các thư viện user-space vẫn phụ thuộc những khả năng kernel ở bên ngoài.
5. Có thể **vá lỗi/tối ưu tập trung** cho nhiều ứng dụng, nhưng cũng có nguy cơ **thay đổi tương thích**, gây tác động đồng loạt nếu không kiểm thử.
6. **Nạp mã/phân giải phụ thuộc theo nhu cầu trong lúc chương trình đang chạy**.
7. Kiểm tra **kiến trúc/tập lệnh**, định dạng executable, **OS/ABI**, loader, quyền và những API/dịch vụ nền tảng cần dùng; có thể phải build binary khác cho Y.

## 19. Ghi nhớ

Để đánh giá một tạo tác phần mềm, đừng chỉ hỏi «đã biên dịch chưa?». Hãy lần lượt xác định: **mã ở dạng nào**, **runtime và thư viện ở đâu**, **ranh giới tạo tác là gì** và **môi trường đích phải cung cấp những gì**.

**Tạo tác có mã tự chứa** giúp chuyển một phần trách nhiệm cung cấp mã/engine/thư viện vào gói triển khai. **Tạo tác phụ thuộc runtime bên ngoài** chia sẻ hoặc ủy thác một phần trách nhiệm ấy cho môi trường thực thi. Cả hai vẫn phải đáp ứng hợp đồng về phần cứng, hệ điều hành, quyền truy cập và dịch vụ liên quan.

Đối với **RUNTIME_FUNDAMENTALS**, hiểu đúng sự phân chia này là cơ sở để giải thích vì sao có chương trình chỉ cần một binary phù hợp, có chương trình phải cài engine trước, có gói đã kèm engine nhưng vẫn phụ thuộc OS, và vì sao một tạo tác chạy tốt ở máy này có thể thất bại ở máy khác. Những nguyên lý đó áp dụng cho **runtime của chương trình và phần mềm nói chung**, không ràng buộc vào một ngôn ngữ lập trình cụ thể.
