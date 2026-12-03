# Cách nhận diện mô hình thực thi mà không suy luận chỉ từ ngôn ngữ

Hai chương trình có thể được viết bằng cùng một ngôn ngữ nhưng chạy theo những con đường rất khác nhau: một chương trình được biên dịch trước thành mã máy, chương trình khác chạy bằng bộ thông dịch, chương trình thứ ba chạy qua máy ảo bytecode có biên dịch JIT. Ngược lại, những chương trình được viết bằng các ngôn ngữ khác nhau có thể cùng sử dụng một máy ảo, một bộ sinh mã native hoặc một môi trường chủ.

Vì vậy, **ngôn ngữ dùng để biểu diễn chương trình không đủ để xác định mô hình thực thi thực tế**. Muốn nhận diện đúng, cần kiểm tra chương trình được **đóng gói thành gì, khởi chạy bởi thành phần nào, mã được biến đổi và thực hiện ra sao, chạy trong ranh giới tài nguyên nào**.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Ở đây, **runtime** là runtime của chương trình và phần mềm nói chung, không gắn với một language cụ thể. Bài tập trung vào cách quan sát và suy luận có kiểm chứng, để tránh áp một nhãn cố định như “biên dịch”, “thông dịch” hay “JIT” chỉ từ tên ngôn ngữ, đuôi tệp hoặc tên framework.

## 1. “Mô hình thực thi” là những câu hỏi nào?

Trong ngữ cảnh này, **mô hình thực thi chương trình** là cách một hệ thống tổ chức việc biến biểu diễn chương trình thành các hoạt động được CPU thực hiện, cùng những thành phần cần thiết để chương trình hoạt động.

Có ít nhất năm góc nhìn cần xét đồng thời:

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ về bằng chứng |
| --- | --- | --- |
| **Đầu vào thực thi** | Khi khởi chạy, hệ thống nhận mã máy, mã nguồn, bytecode hay định dạng trung gian nào? | Header tệp, nội dung gói, định dạng module, manifest. |
| **Bộ máy thực hiện** | Thành phần nào nạp và điều khiển mã đó? | Bộ nạp OS, interpreter, VM, engine trong ứng dụng chủ. |
| **Chiến lược chuyển mã** | Mã được diễn giải, biên dịch trước (AOT), biên dịch lúc chạy (JIT), hay kết hợp? | Cấu hình engine, log nạp/biên dịch, profiler và mã native được tạo. |
| **Ranh giới vận hành** | Chương trình chạy như tiến trình riêng, trong tiến trình chủ, container hay môi trường ảo hóa nào? | Cây tiến trình, module nạp, cấu hình triển khai, namespace/VM. |
| **Dịch vụ runtime** | Nó dùng những dịch vụ nào khi chạy: bộ nhớ, luồng, lịch tác vụ, ngoại lệ, I/O, host API? | Phụ thuộc, cấu hình runtime, trace và API thực sự được gọi. |

Một chương trình không nhất thiết có **một nhãn duy nhất** cho cả năm góc nhìn. Câu trả lời chính xác thường là một mô tả gồm nhiều phần, chẳng hạn:

> “Ứng dụng được phân phối dưới dạng bytecode, chạy trong VM nhúng vào tiến trình máy chủ. VM diễn giải khi khởi động và có thể JIT một số hàm chạy thường xuyên. Truy cập tệp đi qua API của host rồi tới hệ điều hành.”

Mô tả như vậy có giá trị chẩn đoán cao hơn nhiều so với câu “ngôn ngữ này là ngôn ngữ thông dịch”.

### 1.1. Phân biệt các lớp trong đường đi

~~~mermaid
flowchart TD
    S["Mã nguồn hoặc mô tả chương trình"]
    B["Công cụ build / biên dịch / đóng gói"]
    A["Artifact được phân phối<br/>native, bytecode, mã nguồn, gói hỗn hợp"]
    L["Bộ nạp OS hoặc host"]
    R["Runtime / engine nếu cần<br/>interpreter, VM, JIT, thư viện"]
    N["Mã máy đang được CPU thực thi"]
    H["OS và phần cứng cung cấp tài nguyên"]
    S --> B --> A --> L
    L -->|"Chạy mã native"| N
    L -->|"Nhờ engine xử lý"| R
    R -->|"Thông dịch hoặc sinh/chạy mã native"| N
    N --> H
~~~

Sơ đồ là **mô hình trách nhiệm**, không có nghĩa mọi chỉ thị đi lần lượt qua tất cả các ô. Trong lúc thông dịch, CPU chạy **mã máy của interpreter**; khi JIT sinh mã, CPU có thể chạy cả **mã máy mới được sinh ra**. Khi mã ứng dụng đã là native, CPU có thể chạy trực tiếp các chỉ thị đó trong không gian người dùng; hệ điều hành tham gia ở những chỗ như nạp chương trình, lập lịch, quản lý bộ nhớ và I/O.

## 2. Ba câu hỏi cốt lõi để tránh suy luận sai

Trước khi gắn nhãn mô hình thực thi, hãy xác định rõ:

1. **Đang khảo sát cái gì?** Một tệp, một module, một tiến trình đang chạy, một request, một dịch vụ phân tán hay toàn bộ sản phẩm? Một sản phẩm có nhiều phần chạy theo nhiều mô hình.
2. **Đang nói về giai đoạn nào?** Lúc build, lúc nạp, giai đoạn khởi động, sau warm-up, hay khi chương trình đang xử lý tác vụ cụ thể? Mã có thể được chuyển đổi ở nhiều thời điểm.
3. **Đang hỏi về lớp nào?** Hình thức mã được phân phối, cách runtime thực hiện nó, hay mô hình đồng thời (luồng/event loop)? Ba thứ này liên quan nhưng không đồng nghĩa.

Ví dụ, câu “dịch vụ dùng JIT” có thể đúng vì VM có JIT, nhưng **hàm đang được điều tra** có thể vẫn đang được thông dịch. Câu “ứng dụng là native” có thể đúng với tệp khởi động, trong khi logic plugin được chạy bằng một engine bytecode bên trong nó.

**Nguyên tắc:** chỉ kết luận ở phạm vi mà bằng chứng cho phép. Nếu bằng chứng mới chứng minh “đầu vào là bytecode”, chưa được khẳng định “bytecode chắc chắn được thông dịch”.

## 3. Vì sao không thể suy ra mô hình từ tên ngôn ngữ?

Một ngôn ngữ xác định cú pháp và ngữ nghĩa của chương trình. **Cách thực thi ngữ nghĩa đó là lựa chọn của bộ công cụ, runtime, nền tảng và cấu hình**. Trong nhiều trường hợp, ngôn ngữ không quy định duy nhất con đường thực thi trên CPU.

Hãy xét một nhóm tình huống hoàn toàn có thể xảy ra:

| Cùng một chương trình hoặc cùng nhóm ngôn ngữ | Cách triển khai có thể khác | Điều tạo ra khác biệt |
| --- | --- | --- |
| Chương trình được biên dịch thành **native executable**. | CPU chạy mã máy đã tạo trước khi khởi chạy. | Compiler, target architecture, linker, ABI. |
| Chương trình được chuyển thành **bytecode**. | VM diễn giải, JIT hoặc AOT bytecode. | Định dạng bytecode và cấu hình runtime. |
| Mã được cung cấp dưới dạng **script**. | Engine phân tích source, có thể tạo bytecode/IR nội bộ rồi thực thi. | Thiết kế interpreter và chiến lược tối ưu. |
| Chương trình được **nhúng vào một ứng dụng chủ**. | Host nạp mã vào engine trong tiến trình của mình. | Host API, sandbox, cách tích hợp và cấp quyền. |
| Chương trình được biên dịch thành **module cho VM khác**. | Module có thể chạy trong browser, service, ứng dụng desktop hoặc thiết bị phù hợp. | Target và khả năng của host runtime. |

Điều ngược lại cũng đúng: **nhiều ngôn ngữ** có thể được chuyển về cùng một định dạng trung gian, cùng một runtime hoặc cuối cùng cùng tạo mã máy cho một kiến trúc CPU.

Ba yếu tố cần nhớ:

- **Ngôn ngữ ≠ công cụ build:** một ngôn ngữ có thể có nhiều compiler, interpreter, engine và backend khác nhau.
- **Công cụ build ≠ bản thực thi được triển khai:** cấu hình build, target, optimizer và cách đóng gói thay đổi artifact cuối cùng.
- **Artifact ≠ chiến lược chạy duy nhất:** cùng module bytecode có thể được runtime này diễn giải và runtime khác JIT/AOT, thậm chí thay đổi chiến lược giữa các giai đoạn của một lần chạy.

Các ví dụ này thể hiện những khả năng thiết kế chung. Không thể thay việc kiểm tra một chương trình cụ thể bằng một danh sách “ngôn ngữ X luôn chạy theo mô hình Y”.

## 4. Những bằng chứng nào đáng tin cậy?

Có thể xếp chứng cứ từ **dấu hiệu ban đầu** đến **quan sát trực tiếp**:

| Loại bằng chứng | Có thể xác định | Chưa thể khẳng định |
| --- | --- | --- |
| **Tên ngôn ngữ / extension** | Gợi ý công cụ hoặc định dạng có thể liên quan. | Cách thực thi thật, engine và JIT có hoạt động hay không. |
| **Tài liệu hoặc sơ đồ kiến trúc** | Thiết kế dự định, runtime và pipeline dự kiến. | Bản triển khai đang dùng có đúng cấu hình đó không. |
| **Artifact, manifest, header, magic bytes** | Định dạng thực tế: native PE/ELF/Mach-O, archive, script, module bytecode… | Mọi thành phần bên trong gói và những đường thực thi động. |
| **Lệnh khởi chạy / cấu hình triển khai** | Executable/host nào được gọi, tham số, environment và entry point. | Tất cả nhánh đã thực thi, hoặc compiler động có thật sự sinh mã. |
| **Cây tiến trình, module đã nạp** | Tiến trình nào tồn tại, thư viện/runtime nào có mặt khi chạy. | Thư viện đó có đang xử lý đoạn mã cụ thể hay chỉ được nạp sẵn. |
| **Log engine, trace, profiler, stack/call graph** | Hàm nào chạy, thời điểm diễn giải/biên dịch, đoạn mã nào tiêu tốn thời gian. | Toàn bộ những lần chạy khác nếu chỉ lấy một mẫu ngắn. |
| **Thử nghiệm có kiểm soát** | Ảnh hưởng của thay đổi cấu hình engine, tắt JIT nếu hệ thống cho phép, đổi artifact hoặc runtime. | Tính phổ quát của kết quả ngoài điều kiện thử. |

**Extension chỉ là nhãn tệp, không phải chứng cứ quyết định.** Tệp có tên giống script có thể là shell wrapper kích hoạt executable native; một gói chỉ chứa các thư viện được biên dịch; một executable native có thể mang theo interpreter và bytecode nén bên trong.

**Có JIT trong runtime không chứng minh mọi hàm đều dùng JIT.** Cần xác minh chế độ cấu hình, log biên dịch hoặc profiler ở đúng phiên chạy và đoạn mã đang khảo sát.

## 5. Quy trình nhận diện thực tế theo bảy bước

~~~mermaid
flowchart TD
    A["1. Xác định phạm vi và thời điểm khảo sát"]
    B["2. Xem artifact và thành phần bên trong"]
    C["3. Xem lệnh khởi chạy và entry point"]
    D["4. Xác định bộ nạp, host và runtime"]
    E["5. Theo dõi tiến trình / module / hành vi"]
    F["6. Xác minh chiến lược: interpreter, JIT, AOT, native"]
    G["7. Ghi kết luận theo từng lớp + mức tin cậy"]
    A --> B --> C --> D --> E --> F --> G
    G -.->|"Thiếu chứng cứ: quay lại bước thích hợp"| B
~~~

### Bước 1: Chốt đối tượng và câu hỏi

Viết một câu rõ ràng như: **“Tôi muốn biết đoạn xử lý báo cáo của service A trên máy triển khai B đang chạy bằng mã native, interpreter hay JIT vào lúc có tải.”**

Ghi lại môi trường quan sát: phiên bản artifact, hệ điều hành, kiến trúc CPU, phiên bản runtime, cờ cấu hình và cách gọi chương trình. Không làm rõ những yếu tố này dễ dẫn tới kết luận về phiên bản cũ hoặc máy phát triển rồi áp sang môi trường thật.

### Bước 2: Quan sát sản phẩm được phân phối

Xác định tệp khởi chạy là **executable, script, archive, module bytecode, image container** hay một **gói lai**. Nếu là gói, cần xem bên trong có những dạng tệp nào. Đừng dừng ở đuôi tệp.

Thông tin hữu ích gồm: header định dạng, kiến trúc đích, khai báo runtime tối thiểu, phụ thuộc, metadata module và nội dung manifest. Nếu tệp chứa nhiều kiểu artifact, hãy ghi nhận từng phần cần thiết cho đường thực thi đang khảo sát.

### Bước 3: Truy theo entry point thật

Ghi lại **ai yêu cầu khởi chạy** và **executable đầu tiên mà OS hoặc môi trường chủ mở**. Có thể là shell, trình quản lý dịch vụ, ứng dụng desktop, container entrypoint, worker hoặc một ứng dụng đã chạy đang nạp plugin.

Một script có dòng shebang chỉ định trình thông dịch chỉ cho thấy **cách nó có thể được mở trong một hệ thống hỗ trợ shebang**; khi người dùng chạy script qua một lệnh interpreter khác, đường thực thi có thể khác. Một wrapper cũng có thể khởi chạy chương trình con rồi thoát.

### Bước 4: Xác định host và runtime

Tìm câu trả lời cho các câu hỏi: có **interpreter hoặc VM** không? Runtime là một executable độc lập, thư viện nạp động, thư viện liên kết tĩnh hay engine nhúng trong host? Chương trình chạy ở tiến trình riêng hay là module trong tiến trình đã tồn tại?

Kiểm tra lệnh khởi chạy, module/ thư viện nạp, thông tin từ công cụ quản lý tiến trình và cấu hình engine. Chỉ từ việc thấy một thư viện runtime trong danh sách phụ thuộc **chưa thể** xác định chức năng cụ thể nào của nó đang được dùng.

### Bước 5: Quan sát một lần chạy đại diện

Nếu cần biết **hành vi thật**, phải quan sát đúng workload và giai đoạn. Xem cây tiến trình, luồng, module được nạp, log runtime, trace, CPU profile và trạng thái khi có tải. Phân biệt thời điểm **khởi động**, **warm-up**, **chạy ổn định** và **kết thúc**.

Một tiến trình có thể vừa thực thi mã native của host, vừa chạy interpreter, vừa chứa mã do JIT sinh ra. Quan sát chỉ tại một thời điểm không đại diện cho mọi thời điểm.

### Bước 6: Xác minh cách mã được xử lý

Tìm bằng chứng về định dạng input và **đường xử lý thực tế**:

- Nếu OS nạp executable native và đường xử lý đang quan sát nằm trong mã đã biên dịch trước, có cơ sở nói **đoạn đó chạy native/AOT**.
- Nếu engine lặp lại việc đọc/giải mã opcode hoặc đánh giá cấu trúc chương trình, có cơ sở nói **đoạn đó đang được diễn giải**.
- Nếu có bản ghi biên dịch trong khi chạy và profiler cho thấy mã máy được sinh cho hàm đó, có cơ sở nói **đoạn đó dùng JIT**.
- Nếu chỉ biết đầu vào là bytecode nhưng chưa có trace, chỉ kết luận **“được nạp như bytecode bởi runtime X; chiến lược thực thi chưa xác minh”**.

Có thể thử thay đổi cấu hình interpreter/JIT ở **môi trường thử nghiệm** nếu runtime hỗ trợ và thao tác an toàn. Sự khác biệt về hành vi, thời gian warm-up hoặc profile cung cấp thêm chứng cứ, nhưng **thay đổi hiệu năng đơn lẻ** không đủ kết luận nếu chưa kiểm soát cache, I/O và tài nguyên.

### Bước 7: Viết kết luận có phạm vi

Một kết luận tốt ghi đủ: **artifact → host/loader → runtime/engine → chế độ thực thi → ranh giới OS → bằng chứng → giới hạn kiểm chứng**. Nếu phần nào chưa rõ, đánh dấu “chưa xác minh” thay vì mặc định suy ra từ ngôn ngữ.

Ví dụ:

> “Bản build khảo sát phân phối một module bytecode. Dịch vụ host nạp module bằng engine E. Log của engine ghi nhận JIT các hàm A và B sau warm-up; profile cho thấy hàm C vẫn được chạy bởi interpreter. Truy cập mạng đi qua host API. Kết luận này áp dụng cho bản triển khai và tải đo được.”

## 6. Dùng artifact để nhận diện đầu vào thực thi

### 6.1. Tệp native

Trên nhiều hệ điều hành, executable native thường có định dạng phổ biến như **ELF**, **PE** hoặc **Mach-O**. Header có thể cho biết kiến trúc CPU, loại tệp, điểm vào, cách nạp và những thành phần liên kết.

Điều này chứng minh rằng **tệp đó chứa mã máy hoặc dữ liệu phục vụ nạp native**, nhưng không chứng minh mọi logic nghiệp vụ đều được biên dịch native. Executable có thể là **launcher** khởi chạy một engine khác, hoặc là host native nhúng mã script/bytecode trong phần resource.

Thậm chí một thư viện được biên dịch native có thể chỉ cung cấp **công cụ runtime** cho phần logic khác đang được VM thực thi.

### 6.2. Script và nguồn được cấp cho engine

Một tệp văn bản có thể chứa **mã nguồn**, **lệnh cấu hình** hoặc **cú pháp một ngôn ngữ kịch bản**. Để chạy, thường có một chương trình hoặc môi trường chủ phân tích nội dung đó. Nhưng engine có thể thực hiện nhiều bước nội bộ: parse thành AST, chuyển sang bytecode, tối ưu, diễn giải, JIT hoặc dùng cache mã đã biên dịch.

Vì vậy, phát hiện “đầu vào là script” chỉ nói về **cách phân phối đầu vào**, không tự khẳng định “mọi dòng được đọc rồi thực hiện trực tiếp từng lần”.

### 6.3. Bytecode hoặc module mã trung gian

Một tệp bytecode là **tập lệnh của máy trừu tượng**, không phải tập lệnh CPU phổ thông. Bộ nạp/VM phù hợp có thể verify, link, diễn giải, JIT hoặc AOT module đó.

Cần tìm **định dạng và phiên bản**, engine tương thích, tập tính năng và phụ thuộc host. Hai module cùng được gọi là bytecode không mặc nhiên tương thích. Ngược lại, một công cụ có thể biên dịch module bytecode thành native **trước khi triển khai**, khi đó dữ liệu phân phối cuối cùng có thể là native.

### 6.4. Package, image, installer và tệp “chạy độc lập”

Gói triển khai có thể chứa **cả engine lẫn code ứng dụng**, hoặc tải thêm chúng lúc chạy. Một executable duy nhất có thể giải nén module, tạo tệp tạm, nạp plugin hay chạy interpreter được nhúng.

**Container image không phải một định dạng mã thực thi**: nó chủ yếu đóng gói filesystem, metadata khởi chạy và phụ thuộc. Trong container vẫn có thể chạy native executable, VM bytecode hoặc interpreter. **Máy ảo hệ thống** cũng là một lớp triển khai khác với VM bytecode.

| Khi thấy | Giả thuyết hợp lý ban đầu | Việc cần xác minh |
| --- | --- | --- |
| Executable có header PE/ELF/Mach-O | Có thành phần native được nạp. | Nó chạy logic chính hay chỉ là launcher/host? |
| Script có shebang | Có trình thông dịch được chỉ định khi mở tệp theo cơ chế tương ứng. | Lệnh khởi chạy thật và engine làm gì bên trong? |
| Tệp mang magic/manifest của bytecode VM | Có mã dành cho một engine trừu tượng. | Engine, phiên bản, interpreter/JIT/AOT đang dùng? |
| Archive có tên package | Có một gói các thành phần. | Những tệp thật bên trong và entry point nào được kích hoạt? |
| Container image | Có môi trường triển khai đóng gói sẵn. | Entry point, executable, runtime và tiến trình trong container? |
| Trình duyệt tải module từ mạng | Có chương trình chạy trong browser hoặc host web. | Định dạng module, engine thực tế, đường thực thi của phần đang xét? |

## 7. Phân biệt “mã đã được biên dịch” và “mã đang được thực thi bằng gì”

Những cụm từ thường bị dùng lẫn:

- **Biên dịch (compile):** chuyển một dạng chương trình sang dạng khác, ví dụ nguồn → IR, IR → bytecode, bytecode → mã máy. Nó **không bắt buộc** chỉ xảy ra trước khi chạy.
- **AOT (Ahead-of-Time):** sinh mã trước giai đoạn thực thi phần mã cần chạy, thường trong build hoặc khi cài đặt.
- **JIT (Just-in-Time):** sinh mã máy trong lúc chương trình đang chạy để thực thi một đoạn mã.
- **Thông dịch (interpretation):** một engine đọc và thực hiện ngữ nghĩa của biểu diễn đầu vào, như opcode, AST hoặc IR, thay vì yêu cầu đầu vào đã là mã máy của CPU.
- **Thực thi native:** CPU trực tiếp thực hiện chỉ thị máy trong một tiến trình/chế độ thực thi phù hợp. Ngay cả interpreter cũng **là mã native đang chạy** ở cấp engine.

### 7.1. Cùng một bytecode, các đường chạy khác nhau

~~~mermaid
flowchart TD
    B["Một module bytecode"]
    I["Interpreter xử lý opcode"]
    J["JIT sinh mã máy khi chạy"]
    C["AOT tạo mã máy trước khi chạy"]
    E["CPU"]
    B -->|"Runtime cấu hình diễn giải"| I
    B -->|"Runtime cấu hình JIT"| J
    B -->|"Pipeline biên dịch AOT"| C
    I -->|"CPU chạy engine native"| E
    J -->|"CPU chạy mã được sinh"| E
    C -->|"CPU chạy mã được tạo sẵn"| E
~~~

Một runtime còn có thể **chuyển tầng**: ban đầu diễn giải, sau đó JIT một đoạn mã thường được gọi; hoặc sử dụng AOT cho phần lõi và JIT cho plugin. Khi hỏi “đây là mô hình gì?”, phải chỉ rõ **đoạn mã và thời điểm**.

### 7.2. Bằng chứng biên dịch JIT có giới hạn

Sự tồn tại của **JIT compiler** trong thư viện runtime là bằng chứng về **khả năng**, không phải việc JIT đang xảy ra cho tác vụ cụ thể. Mức tin cậy mạnh hơn khi quan sát được:

1. Engine ghi log biên dịch một phương thức hoặc block cụ thể lúc chạy.
2. Profiler/call stack cho thấy CPU chạy đoạn mã native do runtime sinh ra.
3. Đường thực thi tương ứng được gắn với module/hàm đang điều tra.

Ngay cả khi có bằng chứng này, không nên khẳng định **toàn bộ ứng dụng đều JIT** nếu còn đường interpreter hoặc AOT khác.

## 8. Dùng tiến trình và host để nhận diện bộ máy thực thi

Trong hệ điều hành đa nhiệm, **tiến trình** là một trong những đơn vị quan sát quan trọng. Nhưng quan hệ giữa một ứng dụng và tiến trình **không luôn một-một**:

- **Một ứng dụng, một tiến trình:** native executable hoặc engine chạy ứng dụng trong chính tiến trình đó.
- **Một ứng dụng, nhiều tiến trình:** launcher, worker, service phụ, renderer, helper hoặc compiler JIT ngoài tiến trình.
- **Nhiều module ứng dụng, một tiến trình:** host nhúng engine và nạp nhiều plugin, script hoặc bytecode module.
- **Một tác vụ trải qua nhiều dịch vụ:** yêu cầu từ trình duyệt qua API, hàng đợi, worker và cơ sở dữ liệu, mỗi thành phần có cách chạy riêng.

Cây tiến trình và command line giúp tìm ra **ai gọi ai**. Thư viện nạp trong tiến trình giúp tìm runtime/VM có thể được sử dụng. Nhưng engine có thể **liên kết tĩnh**, khiến nó không xuất hiện dưới tên thư viện riêng. Mặt khác, một thư viện xuất hiện trong danh sách nạp không chứng minh một chức năng đang dùng nó.

### 8.1. Trong tiến trình host nhúng VM

Giả sử một ứng dụng đồ họa native cho phép cài plugin dạng bytecode:

~~~mermaid
flowchart LR
    U["Người dùng kích hoạt plugin"]
    H["Tiến trình host native"]
    V["VM nhúng trong host"]
    P["Module plugin / bytecode"]
    API["Host API"]
    OS["OS"]
    U --> H
    P --> V
    H --> V
    V -->|"Thao tác nghiệp vụ"| API
    API --> OS
~~~

Cây tiến trình có thể **chỉ có tiến trình host**; sẽ không có một tiến trình có tên plugin. Nếu chỉ dựa vào tên process native, có thể kết luận sai “plugin chạy hoàn toàn native”. Để nhận diện đúng, phải xem cách host **nạp module** và các công cụ quan sát bên trong VM.

### 8.2. Vai trò của OS và phần cứng

Dù ứng dụng chạy trên interpreter hay VM, engine cuối cùng vẫn sử dụng **mã máy native** được CPU thực thi. OS quản lý tiến trình, luồng, không gian địa chỉ, quyền và các dịch vụ I/O. VM không cần thực hiện system call sau mỗi opcode; nhiều bước có thể được xử lý hoàn toàn trong bộ nhớ của tiến trình.

Do đó, dấu vết OS cho biết **ranh giới tài nguyên và hoạt động ở cấp hệ thống**. Muốn hiểu bytecode hay JIT cụ thể, đôi khi cần thêm **profiler và log nội bộ của runtime**.

## 9. Các cách quan sát không thay đổi chương trình

Phương pháp chính là **đọc metadata và quan sát**. Những lệnh dưới đây chỉ là ví dụ trên một số hệ điều hành, không phải yêu cầu mọi hệ thống đều có chúng. Dùng quyền truy cập hợp lệ và ưu tiên công cụ quan sát sẵn có của nền tảng.

### 9.1. Linux: tệp, tiến trình và thư viện

~~~bash
# Kiểm tra loại định dạng của artifact được phép đọc
file ./application

# Xem PID, PPID và command line của các tiến trình
ps -eo pid,ppid,comm,args

# Với tệp ELF: xem header và thông tin nạp
readelf -h ./application
readelf -l ./application

# Khi biết PID: xem các ánh xạ vùng nhớ nếu có quyền
cat /proc/1234/maps
~~~

**Cách đọc kết quả:**

- **file** đưa ra nhận diện ban đầu qua nội dung/định dạng tệp; kết quả không bảo đảm logic bên trong chạy native hoàn toàn.
- **readelf** giúp quan sát cấu trúc ELF, target và các segment; một tệp ELF có thể là interpreter/launcher của một chương trình khác.
- **ps** cho biết tiến trình và tham số của một ảnh chụp trạng thái; một command line có thể bị wrapper hoặc service manager che đi.
- **/proc/PID/maps** có thể cho thấy vùng ánh xạ của binary và thư viện, nhưng runtime liên kết tĩnh hoặc mã JIT không phải lúc nào cũng hiện bằng tên dễ hiểu.

Tránh thực thi thử tệp chưa tin cậy chỉ để biết loại mã. Các công cụ phân tích tĩnh thường thích hợp hơn ở bước đầu. Không nên coi việc đọc metadata như chứng nhận rằng tệp an toàn.

### 9.2. Windows: tiến trình và dòng lệnh

~~~powershell
# Kiểm tra chương trình đã chạy bằng PID được xác định trước
Get-CimInstance Win32_Process -Filter "ProcessId = 1234" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine

# Ví dụ xem module DLL đã nạp khi đủ quyền truy cập
Get-Process -Id 1234 | Select-Object -ExpandProperty Modules
~~~

Đây là góc nhìn ở cấp tiến trình của Windows. Thuộc tính đường dẫn hoặc module có thể không hiển thị do quyền truy cập hoặc cách tiến trình được bảo vệ. Việc thấy một DLL/runtime chỉ chứng minh nó **hiện diện** trong tiến trình, chưa đủ kết luận cách hàm nghiệp vụ chạy.

### 9.3. macOS và công cụ đa nền tảng

Trên macOS, có thể xem thông tin tệp bằng **file**, tiến trình qua **ps**, và cấu trúc Mach-O bằng những tiện ích phù hợp như **otool**. Trên nhiều nền tảng, bộ công cụ của runtime cung cấp chế độ **diagnostic logging, tracing và profiling**; đây thường là nguồn chính xác hơn để quan sát JIT, interpreter hoặc việc nạp module.

Trước khi đo, cần ghi phiên bản chương trình/runtime, mức tải và giai đoạn chạy. Cùng một sản phẩm trên cùng thiết bị nhưng khác cờ runtime có thể tạo ra profile khác.

## 10. Ma trận nhận diện: quan sát gì thì kết luận tới đâu?

| Quan sát | Kết luận đủ căn cứ | Kết luận cần tránh |
| --- | --- | --- |
| Artifact có header native và OS nạp nó. | Có thành phần mã máy native được nạp. | Tất cả logic của sản phẩm đều được AOT. |
| Script được gọi qua executable của engine. | Engine là một phần của đường khởi chạy. | Engine nhất thiết diễn giải từng dòng nguồn, không dùng bytecode/JIT. |
| Host nạp module bytecode của VM. | Chương trình dùng mô hình tập lệnh ảo ở điểm nạp. | Chắc chắn không có native code hoặc chắc chắn dùng interpreter. |
| Log VM cho thấy hàm X được JIT trong phiên đó. | X đã được JIT vào thời điểm quan sát. | Mọi hàm và mọi phiên đều được JIT. |
| Profiler thấy code chạy trong hàm dispatcher của interpreter. | Đường xử lý đó có dấu hiệu diễn giải. | Toàn bộ ứng dụng không bao giờ chuyển sang native code. |
| Một binary chứa cả runtime và mã ứng dụng. | Runtime có thể được đóng gói cùng ứng dụng. | Chương trình không cần runtime, hoặc mã nghiệp vụ chắc chắn native. |
| Ứng dụng chạy bên trong container. | Có lớp đóng gói/cô lập triển khai. | Container quyết định interpreter/JIT/AOT. |
| Chương trình dùng event loop. | Có cơ chế điều phối công việc theo sự kiện. | Chương trình chắc chắn là interpreter hoặc chỉ có một luồng OS. |
| Không thấy thư viện VM trong danh sách nạp. | Chưa phát hiện VM dưới dạng thư viện động riêng. | Chắc chắn không có VM liên kết tĩnh hoặc engine nhúng. |

Điều này ngăn **nhảy từ dấu hiệu có liên quan sang kết luận mạnh hơn dữ liệu**.

## 11. Những ví dụ đi từ bằng chứng đến kết luận

### Ví dụ A: tệp chạy trực tiếp trên hệ điều hành

Một nhóm bàn giao executable và thư viện dùng chung. Header cho thấy tệp thuộc định dạng native phù hợp CPU của máy triển khai. OS nạp executable; profiler cho thấy hàm tính tổng được thực thi bằng địa chỉ mã máy thuộc binary.

**Kết luận:** phần tính toán quan sát được chạy bằng native code đã được chuẩn bị trước khi chạy. Chưa thể kết luận ứng dụng không sử dụng runtime; nó có thể vẫn cần thư viện, bộ cấp phát, exception handler hoặc engine cho một phần chức năng khác.

**Bằng chứng bổ sung nếu cần:** cấu hình build, bản đồ symbol, phụ thuộc, cách plugin/extension được tải.

### Ví dụ B: module bytecode trong dịch vụ lâu dài

Dịch vụ nhận module bytecode, verify rồi bắt đầu chạy bằng interpreter. Sau một khoảng thời gian, log engine ghi nhận JIT một số hàm gọi thường xuyên. Profiler thể hiện cùng một tác vụ có một phần thời gian ở interpreter và một phần trong mã đã JIT.

**Kết luận:** mô hình của tác vụ là **lai interpreter–JIT** trong giai đoạn quan sát. Nói “bytecode = thông dịch” hoặc “có JIT = tất cả native ngay từ đầu” đều quá mức.

**Bằng chứng bổ sung nếu cần:** log theo hàm và thời điểm, cấu hình ngưỡng JIT, profile trong các giai đoạn warm-up và steady state.

### Ví dụ C: một tệp script để khởi động hệ thống

Người dùng chạy script. Dòng lệnh thực tế gọi một engine; engine parse và biên dịch nội bộ ra bytecode, rồi thực thi. Bản phát hành khác có thể chuyển những lệnh chạy nhiều sang native bằng JIT.

**Kết luận:** **đầu vào phân phối là mã nguồn/script**; chiến lược engine phải được xác minh riêng. Không thể suy ra từ đuôi tệp hoặc từ cú pháp của script.

**Bằng chứng bổ sung nếu cần:** log cache bytecode, profiler và tài liệu cấu hình engine của đúng phiên bản.

### Ví dụ D: một tệp executable duy nhất

Sản phẩm chỉ có một file để chạy. Phân tích gói phát hiện executable host chứa runtime nhúng và dữ liệu bytecode nén. Khi khởi động, host thiết lập engine rồi nạp mã nghiệp vụ.

**Kết luận:** file đầu vào là **native launcher**, nhưng mã nghiệp vụ trong trường hợp này được thực hiện bởi **VM bên trong tiến trình**. Kiểu đóng gói “một file” không quyết định mô hình thực thi của logic ứng dụng.

**Bằng chứng bổ sung nếu cần:** đường nạp dữ liệu nhúng, trace engine, call stack khi xử lý nghiệp vụ.

### Ví dụ E: chương trình trong trình duyệt

Một trang web có nội dung giao diện và một module tính toán. Trình duyệt tiếp nhận module, nạp vào engine và có thể dùng interpreter, JIT hoặc mã đã biên dịch trước tùy định dạng/runtime. Phía máy chủ trả dữ liệu lại chạy trong một service khác.

**Kết luận:** cần tách **đoạn chạy trên client** và **đoạn chạy trên server**, sau đó xét engine của từng phần. Câu “web app chạy theo mô hình X” là quá chung nếu sản phẩm có nhiều thành phần.

**Bằng chứng bổ sung nếu cần:** trace và profile trình duyệt, kiến trúc frontend/backend, thông tin module và bản build server.

### Ví dụ F: dịch vụ nằm trong container

Container image có entrypoint trỏ đến một launcher; launcher sau đó khởi chạy VM để nạp module. Máy khác dùng cùng code nhưng image mới chọn executable native AOT.

**Kết luận:** container cho biết **cách đóng gói và cô lập**, không tự xác định mô hình thực thi. Hai deployment dùng cùng nguồn nhưng khác artifact/runtime có thể chạy theo mô hình khác.

**Bằng chứng bổ sung nếu cần:** image manifest, entrypoint, cây tiến trình, artifact thật bên trong image, runtime flags.

## 12. Mô hình thực thi khác mô hình đồng thời và triển khai

Một nhầm lẫn phổ biến là gọi “single-thread”, “event-driven”, “microservice” hoặc “containerized” như thể chúng đồng nghĩa với interpreter/JIT/native.

Những khía cạnh này nên được phân loại độc lập:

| Khía cạnh | Ví dụ | Nó trả lời điều gì? |
| --- | --- | --- |
| **Dạng mã và chuyển mã** | Native/AOT, source + interpreter, bytecode + JIT. | Chương trình được chuyển thành thao tác CPU bằng cách nào? |
| **Mô hình đồng thời** | Luồng OS, coroutine, actor, event loop, task scheduler. | Nhiều đơn vị công việc được sắp xếp và phối hợp ra sao? |
| **Mô hình tiến trình** | Một tiến trình, nhiều worker process, plugin trong host. | Ranh giới không gian địa chỉ và vòng đời nằm đâu? |
| **Mô hình triển khai** | Bare metal, VM hệ thống, container, serverless. | Ai cung cấp/cô lập tài nguyên để chương trình chạy? |
| **Mô hình giao tiếp** | Gọi hàm tại chỗ, IPC, message queue, RPC. | Thành phần trao đổi dữ liệu và điều khiển ra sao? |

Một runtime JIT hoàn toàn có thể sử dụng nhiều luồng OS. Một executable native có thể chạy event loop. Một VM bytecode có thể nằm trong container. Mô hình đồng thời giúp giải thích **chờ, tranh chấp và độ trễ**, trong khi mô hình chuyển mã giúp giải thích **dispatch, compilation, warm-up và tối ưu hóa**.

Khi nhận diện, có thể điền một câu riêng cho mỗi khía cạnh. Cách này giữ mô tả chính xác mà không cố ép mọi đặc tính vào một nhãn.

## 13. Những câu hỏi cần hỏi khi thiếu quyền quan sát sâu

Trong môi trường chỉ có package và log vận hành, chưa chắc có profiler hoặc quyền xem mã. Khi đó, hãy hỏi các nhóm chịu trách nhiệm build/triển khai những câu cụ thể:

1. **Artifact** được phát hành ở dạng nào: mã máy, bytecode, module, script, hay gói chứa nhiều loại?
2. **Entrypoint** thực tế là gì? Có wrapper, launcher, service manager hoặc host nhúng không?
3. **Runtime** nào được nạp; có thể lấy phiên bản và cấu hình ở đâu?
4. **Cấu hình tối ưu** sử dụng interpreter, JIT, AOT hay nhiều tầng? Có bật/tắt theo nền tảng hoặc môi trường?
5. **Mức quan sát** nào sẵn có: log module, trace biên dịch, profile, map địa chỉ mã, runtime diagnostics?
6. **Phần nào cần kết luận?** Hàm nghiệp vụ, plugin, renderer, worker hay toàn bộ request đi qua nhiều dịch vụ?

Nếu không có dữ liệu bổ sung, hãy ghi **giả thuyết với điều kiện**. Ví dụ: “Theo manifest, module dành cho VM X; chưa xác nhận chế độ JIT trong bản chạy thực tế.” Đó là báo cáo đúng mức, không phải kết luận thiếu hoàn chỉnh.

## 14. Mức độ tin cậy của một kết luận

Một cách báo cáo thực dụng là dùng ba mức:

| Mức | Điều kiện điển hình | Cách diễn đạt |
| --- | --- | --- |
| **Thấp – giả thuyết** | Chỉ có tên ngôn ngữ, extension, thông tin marketing. | “Có khả năng sử dụng VM, cần xác minh artifact và host.” |
| **Trung bình – cấu hình/định dạng xác định** | Có header tệp, manifest, command line, phiên bản và cấu hình engine. | “Bản triển khai dùng bytecode module với runtime X; chưa quan sát đường thực thi từng hàm.” |
| **Cao – quan sát trên workload cụ thể** | Có log/trace/profiler liên kết rõ đoạn mã, thời điểm và engine. | “Trong phiên đo, hàm A được JIT lúc T; hàm B vẫn được interpreter xử lý.” |

**Tin cậy cao không có nghĩa khái quát vô hạn.** Nó chỉ áp dụng cho phiên bản, cấu hình, workload và thời điểm được quan sát. Khi runtime có adaptive optimization, hai lần chạy có thể chọn đường tối ưu khác nhau.

## 15. Nhận diện đúng giúp giải quyết vấn đề gì?

### 15.1. Khả năng tương thích và chuyển nền tảng

Nếu artifact là **native code**, cần xem kiến trúc CPU, định dạng OS, ABI và phụ thuộc native. Nếu là **bytecode**, cần thêm engine tương thích, phiên bản module, thư viện và host API. Nếu là **script**, còn cần xác định interpreter và khả năng xử lý cú pháp/feature.

Việc biết runtime được **đóng gói bên trong** hay **cài riêng** giúp giải thích lỗi “máy này chạy được, máy kia không”.

### 15.2. Khởi động và hiệu năng

Với **interpreter**, có thể quan sát chi phí giải mã/dispatch. Với **JIT**, chú ý chi phí biên dịch, warm-up, code cache và quá trình chuyển tầng. Với **AOT/native**, chú ý chi phí nạp thư viện, khởi tạo runtime, I/O, page faults và giới hạn CPU.

**Không lấy tên chiến lược làm kết luận về tốc độ.** Phải đo đúng dữ liệu và workload. Một ứng dụng chủ yếu chờ I/O có thể ít hưởng lợi từ thay đổi compiler hơn ứng dụng tính toán nặng. Một runtime có JIT có thể vẫn khởi động nhanh hoặc chậm tùy cấu hình.

### 15.3. Quan sát và gỡ lỗi

Stack trace cấp bytecode, call stack native, thông tin symbol của JIT và dấu vết từ host có thể ở **nhiều tầng khác nhau**. Nếu chọn sai tầng quan sát, profiler dễ cho thấy “CPU dùng ở engine” nhưng không gắn được với hàm nghiệp vụ cụ thể.

Cần công cụ nối **địa chỉ mã native ↔ hàm runtime ↔ module/bytecode**, đặc biệt ở hệ thống interpreter/JIT kết hợp.

### 15.4. An toàn và quyền hạn

VM bytecode có thể hỗ trợ kiểm tra và sandbox, nhưng **không phải cứ là bytecode thì tự an toàn**. Host API, native extension và quyền OS quyết định nhiều khả năng truy cập. Native cũng không tự động đồng nghĩa thiếu bảo vệ: OS vẫn cung cấp cơ chế cách ly tiến trình và quyền tài nguyên.

Biết rõ host và ranh giới giúp xác định **chỗ chính sách được áp dụng** thay vì suy từ nhãn “VM” hoặc “container”.

## 16. Các suy luận sai thường gặp

**“Ứng dụng viết bằng ngôn ngữ A nên chắc chắn là thông dịch.”** Sai vì cách thực thi phụ thuộc compiler/runtime và bản build; có thể là native, bytecode, interpreter hoặc kết hợp.

**“Đã thấy tệp .exe nên toàn bộ logic native.”** Sai. Executable có thể là launcher, host plugin hoặc đóng gói VM với bytecode.

**“Có bytecode nên không có mã máy.”** Sai. CPU vẫn chạy mã máy của interpreter, và bytecode có thể được JIT/AOT thành mã máy.

**“Đã thấy runtime hỗ trợ JIT nên request này được JIT.”** Sai. Phải chứng minh đoạn mã đúng đã được biên dịch trong phiên chạy.

**“Không thấy process interpreter nên không có interpreter.”** Sai. Engine có thể nằm trong một thư viện hoặc được liên kết tĩnh vào host.

**“Chạy trong Docker/container nên có một kiểu runtime cụ thể.”** Sai. Container là mô hình triển khai; ứng dụng bên trong vẫn có nhiều lựa chọn thực thi.

**“Dùng event loop nghĩa là thông dịch.”** Sai. Event loop là cơ chế tổ chức tác vụ; nó có thể được triển khai trong code native hoặc trong một runtime bytecode.

**“Mã nguồn đã biên dịch nghĩa là không còn runtime.”** Sai. Ứng dụng AOT/native vẫn có thể cần thư viện runtime và dịch vụ OS khi chạy.

**“Có IR nghĩa là luôn chạy trên máy ảo.”** Sai. IR cũng là biểu diễn nội bộ để tối ưu và sinh mã native; không nhất thiết được phân phối hoặc nạp bởi VM lúc chạy.

## 17. Bài tập tự phân loại

### Bài tập 1: phiên bản công cụ dòng lệnh

Một binary được OS nạp trực tiếp; phần tính toán chạy trong code native, nhưng binary liên kết với thư viện quản lý cấp phát và ngoại lệ. Hãy phân loại:

- **Dạng được phân phối:** native executable.
- **Chiến lược thực thi đã quan sát:** native code cho phần tính toán.
- **Runtime:** có thư viện hỗ trợ chạy.
- **Kết luận cần tránh:** “không có runtime” chỉ vì không có VM bytecode.

### Bài tập 2: cùng module, hai môi trường

Cùng một module bytecode được gửi đến môi trường A và B. A dùng interpreter; B dùng JIT trên các hàm thường xuyên gọi. Hãy phân loại:

- **Dạng được phân phối:** giống nhau, là bytecode.
- **Chiến lược thực thi:** khác nhau theo runtime và cấu hình.
- **Kết luận cần tránh:** “định dạng bytecode quyết định duy nhất interpreter hay JIT”.

### Bài tập 3: app desktop và plugin

Host desktop là native executable, plugin là script. Sau khi nạp plugin, profiler cho thấy engine thực thi một số đoạn qua bytecode nội bộ. Hãy phân loại:

- **Host:** native.
- **Đầu vào plugin:** script.
- **Cơ chế bên trong engine:** có bytecode nội bộ; cần kiểm tra interpreter/JIT trên đoạn cụ thể.
- **Kết luận cần tránh:** mô tả toàn bộ sản phẩm bằng một nhãn duy nhất.

### Bài tập 4: hệ thống ba tầng

Client chạy trong trình duyệt, API service chạy native, worker xử lý một module trên VM. Cùng một yêu cầu đi qua cả ba tầng. Hãy phân loại:

- **Đối tượng cần nhận diện:** chia thành client, API và worker.
- **Đường thực thi:** từng thành phần được xác minh riêng.
- **Kết luận cần tránh:** suy ra mô hình của toàn request từ ngôn ngữ hoặc một runtime duy nhất.

### Bài tập 5: log chưa đủ

Bạn thấy thông báo “JIT compiler initialized”, nhưng chưa có log hàm nào được biên dịch. Hãy chọn cách báo cáo:

- **Điều đã biết:** runtime có khởi tạo thành phần JIT.
- **Điều chưa biết:** tác vụ cụ thể đã chạy mã được JIT hay chưa.
- **Cần thêm:** log biên dịch theo hàm, profiler hoặc trace liên kết với workload.

## 18. Mẫu báo cáo nhận diện có thể dùng lại

Khi ghi nhận một thành phần, có thể dùng mẫu ngắn sau:

~~~text
Đối tượng: [dịch vụ / tiến trình / module / hàm cụ thể]
Môi trường: [phiên bản, OS, CPU, bản build, cấu hình]
Đầu vào được nạp: [native / source / bytecode / gói hỗn hợp]
Entrypoint và host: [ai khởi chạy, tiến trình nào, engine nào]
Runtime: [thành phần hỗ trợ và phiên bản được xác nhận]
Chiến lược thực thi:
  - Giai đoạn khởi động: [quan sát được]
  - Giai đoạn ổn định: [quan sát được]
  - Đoạn mã quan trọng: [interpreter / JIT / AOT / chưa rõ]
Ranh giới: [process, plugin, host API, OS, container nếu có]
Bằng chứng: [header, manifest, command line, log, trace, profiler]
Mức tin cậy: [thấp / trung bình / cao và phạm vi]
Chưa xác minh: [điều còn thiếu]
~~~

Mẫu này phân biệt **dữ kiện nhìn thấy** với **suy luận** và biến kết quả thành tài liệu có thể kiểm tra lại, nhất là khi nhiều thành viên điều tra các môi trường khác nhau.

## 19. Ghi nhớ

**Không thể xác định mô hình thực thi chỉ bằng ngôn ngữ lập trình.** Ngôn ngữ cho biết cách chương trình được biểu diễn, còn con đường chạy thực tế do **artifact, compiler, bộ nạp, interpreter/VM/JIT/AOT, host và cấu hình môi trường** cùng quyết định.

Ba nguyên tắc đủ để bắt đầu mọi cuộc điều tra:

1. **Xác định phạm vi:** đang nói về tệp, một đoạn mã, một tiến trình hay toàn hệ thống? Ở giai đoạn nào?
2. **Đọc bằng chứng theo thứ tự:** artifact và entrypoint → runtime/host → quan sát thực tế → kết luận có mức tin cậy.
3. **Phân loại từng chiều độc lập:** dạng mã, chiến lược thực thi, runtime, đồng thời và triển khai là các khía cạnh liên quan nhưng không thay thế nhau.

Khi dữ kiện chưa đủ, câu trả lời chính xác nhất là **“chưa xác minh”** kèm bằng chứng cần thu thập. Cách tiếp cận này áp dụng cho runtime của chương trình và phần mềm nói chung, bất kể chương trình ban đầu được viết bằng ngôn ngữ nào.
