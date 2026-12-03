# Cơ chế phổ quát và cơ chế tùy chọn như máy ảo, JIT hoặc GC

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định những **chức năng nền tảng** phải được đáp ứng để một chương trình thực sự chạy, bất kể chương trình được viết bằng ngôn ngữ nào.
- Phân biệt một **yêu cầu về chức năng** của môi trường thực thi với một **cơ chế triển khai** có thể có hoặc không.
- Giải thích máy ảo (virtual machine), biên dịch đúng lúc (just-in-time compilation, **JIT**) và thu gom bộ nhớ tự động (garbage collection, **GC**) giải quyết vấn đề gì.
- Nhận ra rằng VM, JIT và GC có thể xuất hiện riêng lẻ hoặc kết hợp; không cơ chế nào trong số đó là điều kiện bắt buộc để gọi một môi trường là runtime.
- Phân tích một hệ thống cụ thể bằng cách đặt câu hỏi về đường đi thực thi, trạng thái, tài nguyên và các cơ chế được chọn.

## 1. Runtime ở đây có nghĩa là gì?

**Runtime** là ngữ cảnh, các thành phần và các quy tắc có hiệu lực **khi chương trình đang thực thi**. Theo nghĩa rộng của hệ thống phần mềm, runtime có thể bao gồm phần cứng thực hiện lệnh, hệ điều hành cung cấp dịch vụ, bộ nạp chương trình, thư viện hỗ trợ, bộ thông dịch, máy ảo, bộ quản lý bộ nhớ hoặc những thành phần khác tùy kiến trúc.

Không phải lúc nào cũng có một phần mềm riêng mang tên “runtime”. Chẳng hạn, một chương trình biên dịch thành mã máy có thể chạy trực tiếp trên CPU với các dịch vụ của hệ điều hành; một chương trình điều khiển thiết bị nhúng có thể chạy mà không có hệ điều hành; một chương trình khác có thể chạy qua một bộ thông dịch hoặc một máy ảo ứng dụng. Cả ba đều có **điều kiện và cơ chế thực thi**, nhưng cấu trúc runtime khác nhau.

Do đó, khi tìm hiểu **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, cần tách hai câu hỏi:

1. **Cần có khả năng gì để chương trình chạy được?** Đây là các yêu cầu mang tính phổ quát ở mức khái niệm.
2. **Hệ thống cung cấp các khả năng ấy bằng cách nào?** Đây là lựa chọn triển khai: trực tiếp bằng phần cứng, thông qua hệ điều hành, bộ thông dịch, VM, JIT, GC, v.v.

> “Phổ quát” trong bài này chỉ những **nhu cầu thực thi nền tảng**; không có nghĩa mọi runtime đều chứa cùng một mô-đun, cùng một API, có hệ điều hành, có heap hoặc có một vòng lặp thông dịch.

## 2. Các chức năng nền tảng của môi trường thực thi

Một chương trình muốn chạy phải có một cách thực hiện các chức năng sau. Chúng có thể nằm trong CPU, firmware, hệ điều hành, thư viện, máy ảo hoặc được phối hợp giữa nhiều tầng.

| Chức năng nền tảng | Câu hỏi cần trả lời | Những cách hiện thực khác nhau |
| --- | --- | --- |
| **Biểu diễn hành vi cần thực hiện** | Những bước xử lý được mô tả dưới dạng nào? | Lệnh máy; bytecode; mã trung gian; cây lệnh cho bộ thông dịch; cấu hình của một máy trạng thái. |
| **Thực thi hành vi** | Ai hoặc cái gì diễn giải và thực hiện bước tiếp theo? | CPU thực thi lệnh máy; bộ thông dịch; động cơ VM; mã máy sinh bởi trình biên dịch. |
| **Duy trì trạng thái** | Dữ liệu hiện hành và thông tin vị trí thực thi được lưu ở đâu? | Thanh ghi, bộ nhớ tĩnh, stack, heap, bộ nhớ thiết bị hoặc vùng dữ liệu do runtime quản lý. |
| **Điều khiển luồng thực thi** | Hệ thống biết tiếp tục, rẽ nhánh, lặp, gọi và trả về bằng cách nào? | Lệnh nhảy/gọi của CPU; quy tắc chuyển trạng thái; bộ thực thi bytecode; cơ chế gọi hàm. |
| **Tương tác với môi trường** | Chương trình nhận đầu vào, tạo đầu ra hoặc tác động bên ngoài ra sao? | Lệnh I/O thiết bị, system call, API hệ điều hành, hàm do môi trường nhúng cung cấp, giao diện host của VM. |
| **Thiết lập và kết thúc phiên thực thi** | Trạng thái ban đầu được tạo và tài nguyên được xử lý khi dừng ra sao? | Reset vector, bộ nạp, mã khởi tạo, entry point, quy tắc hủy đối tượng hoặc giải phóng tài nguyên của hệ thống. |

Hai lưu ý để tránh hiểu sai bảng:

- **Chức năng có thể tối giản.** Một chương trình nhỏ chỉ dùng thanh ghi và bộ nhớ tĩnh không cần heap; một tác vụ được nạp sẵn trong firmware không cần bộ nạp tệp; một vòng lặp vô hạn có thể không có pha kết thúc bình thường. Những trường hợp này không làm mất đi sự cần thiết của biểu diễn lệnh, trạng thái và cơ chế thực thi.
- **Chức năng không đồng nghĩa tính năng nâng cao.** Việc chương trình sử dụng bộ nhớ không bắt buộc phải có GC. Việc CPU thực hiện lệnh không bắt buộc phải có JIT. Việc có một môi trường thực thi cũng không đồng nghĩa phải có VM.

### Nhìn theo vòng đời thực thi

```mermaid
flowchart TD
    A["Có biểu diễn chương trình<br/>(mã máy, bytecode, mô tả lệnh...)"]
    B["Chuẩn bị ngữ cảnh chạy<br/>(nạp/định vị mã, khởi tạo trạng thái nếu cần)"]
    C["Thực hiện bước xử lý<br/>(CPU, bộ thông dịch hoặc engine)"]
    D["Đọc/đổi trạng thái<br/>(thanh ghi, stack, vùng nhớ...)"]
    E["Tương tác môi trường<br/>(I/O, hệ điều hành, thiết bị, host)"]
    F{"Tiếp tục chạy?"}
    G["Dừng hoặc chuyển quyền điều khiển<br/>(xử lý tài nguyên theo cơ chế hệ thống)"]
    A --> B --> C
    C <--> D
    C <--> E
    C --> F
    F -- "Có" --> C
    F -- "Không" --> G
```

Sơ đồ diễn tả **quan hệ khái niệm**, không phải mã nguồn của một runtime cụ thể. Khi chương trình là mã máy, CPU trực tiếp đi qua các lệnh; không cần tồn tại một vòng `while` trong phần mềm để điều khiển CPU.

### Ví dụ trung lập với ngôn ngữ

Giả sử một thiết bị nhận số đo nhiệt độ, so sánh với ngưỡng rồi bật hoặc tắt quạt:

```text
khởi_tạo_ngưỡng(30)

lặp:
    nhiệt_độ = đọc_cảm_biến()
    nếu nhiệt_độ > 30:
        bật_quạt()
    ngược_lại:
        tắt_quạt()
```

Ví dụ này cần có lệnh có thể thực thi, nơi lưu ngưỡng và giá trị đo, quy tắc rẽ nhánh/lặp và đường tương tác cảm biến/quạt. Nhưng nó **không nhất thiết cần** máy ảo, JIT, GC, tiến trình hệ điều hành hoặc thậm chí bộ nhớ cấp phát động. Cùng một hành vi có thể được thực hiện bằng firmware chạy trực tiếp hoặc bằng chương trình chạy trên một hệ điều hành.

## 3. Phân biệt yêu cầu phổ quát với lựa chọn triển khai

Những nhóm sau thường bị trộn lẫn khi nói đến runtime:

| Điều chương trình cần | Ví dụ cách triển khai | Tính bắt buộc của ví dụ |
| --- | --- | --- |
| Có cách chạy các thao tác | CPU chạy mã máy, bộ thông dịch, VM, mã do JIT tạo | **Cần khả năng thực thi**, nhưng không bắt buộc dùng bộ thông dịch/VM/JIT |
| Có nơi giữ trạng thái cần thiết | Thanh ghi, stack, heap, vùng nhớ tĩnh | **Cần trạng thái phù hợp**, nhưng không nhất thiết có heap |
| Có cách quản lý thời gian sống dữ liệu | Bộ nhớ tĩnh, cấp phát/thu hồi thủ công, ownership, reference counting, GC | **Cần quy tắc sử dụng tài nguyên**, nhưng không bắt buộc có GC |
| Có cách làm việc với môi trường | Truy cập thiết bị, system call, host function, thư viện I/O | **Cần giao diện phù hợp với nhiệm vụ**, nhưng không bắt buộc có hệ điều hành |
| Có quy tắc điều khiển thực thi | Lệnh rẽ nhánh, call stack, state machine, scheduler | **Cần khả năng xác định bước tiếp theo**, nhưng không bắt buộc đa luồng hay scheduler phần mềm |

Đây cũng là lý do thuật ngữ **“runtime” không tự suy ra bộ công nghệ đi kèm**. Nếu một tài liệu viết “runtime A có GC”, đó là thuộc tính của A; nếu viết “mọi runtime đều cần GC”, đó là khái quát không đúng.

## 4. Máy ảo (VM): thêm một tầng mô hình thực thi

**Máy ảo** cung cấp một hình ảnh trừu tượng của môi trường hoặc máy thực thi. Chương trình nhắm đến các quy tắc của môi trường ảo; thành phần phía dưới chuyển các thao tác đó thành hành vi trên hệ thống thật.

Có ít nhất hai cách dùng từ “VM” cần phân biệt:

| Loại | Đối tượng được mô phỏng/trừu tượng hóa | Ví dụ chức năng | Quan hệ với runtime |
| --- | --- | --- | --- |
| **Máy ảo ứng dụng / máy ảo tiến trình** | Mô hình lệnh, bộ nhớ và dịch vụ để chạy một chương trình | Thực thi bytecode, kiểm tra định dạng lệnh, quản lý ngữ cảnh ứng dụng | Có thể là **một thành phần** của runtime ứng dụng |
| **Máy ảo hệ thống** | Một máy tính đủ khả năng chạy hệ điều hành khách | CPU ảo, bộ nhớ ảo của máy khách, thiết bị ảo | Là một **môi trường hạ tầng**; chương trình trong hệ điều hành khách vẫn có runtime của riêng nó |

Ở đây, khi đặt VM cạnh JIT và GC, thông thường ta đang bàn về **máy ảo ứng dụng**. Không nên tự động đồng nhất nó với máy ảo do hypervisor tạo ra, hay với **bộ nhớ ảo** do hệ điều hành quản lý: ba khái niệm có mục đích khác nhau.

Một máy ảo ứng dụng có thể:

- Cung cấp bộ lệnh hoặc định dạng chương trình độc lập với tập lệnh CPU cụ thể.
- Định nghĩa quy tắc gọi hàm, kiểm soát truy cập bộ nhớ, liên kết với các khả năng của host.
- Thực thi bằng **thông dịch**, bằng **biên dịch trước**, bằng **JIT**, hoặc kết hợp nhiều chiến lược.
- Áp dụng các hạn chế và kiểm tra theo thiết kế; mức độ cô lập hoặc an toàn thực tế phụ thuộc vào cách triển khai và cấu hình, chứ không tự động được bảo đảm chỉ vì có VM.

Ví dụ, cùng một tệp bytecode có thể chạy trên các kiến trúc CPU khác nhau khi mỗi kiến trúc có một engine tương thích. Điều đó hỗ trợ **tính di động**, nhưng phải đổi lại bằng việc cần có engine ở nền tảng đích và phải tuân thủ giao diện môi trường mà chương trình sử dụng.

**Không có VM vẫn có runtime:** một chương trình mã máy được CPU thực thi trực tiếp vẫn có ngữ cảnh chạy, trạng thái, các quy tắc bộ nhớ và cách tương tác với môi trường.

## 5. JIT: tạo mã thực thi trong lúc chương trình chạy

**JIT (just-in-time compilation)** là kỹ thuật biên dịch một phần hoặc toàn bộ biểu diễn chương trình thành mã đích **trong giai đoạn chạy**, thay vì nhất thiết tạo sẵn mọi mã đích trước khi chạy.

Đối chiếu ba chiến lược:

| Chiến lược | Khi nào tạo/đọc mã thực thi? | Điểm cần đánh đổi |
| --- | --- | --- |
| **Biên dịch trước (AOT)** | Tạo mã đích trước khi triển khai/chạy, sau đó thực thi mã đã có | Giảm hoặc tránh công biên dịch khi chạy; mức tối ưu có thể thiếu thông tin hành vi thực tế lúc chạy |
| **Thông dịch** | Engine đọc và thực hiện lệnh của một biểu diễn tại thời điểm chạy | Linh hoạt, dễ kiểm soát ở mức engine; có chi phí giải mã/điều phối lệnh |
| **JIT** | Biên dịch thành mã đích trong lúc chương trình chạy; sau đó thực thi mã mới tạo | Có thể tối ưu nhờ thông tin runtime, nhưng tốn CPU, bộ nhớ và thời gian biên dịch |

Ba chiến lược **không loại trừ nhau ở cấp toàn hệ thống**. Một chương trình có thể được AOT thành bytecode, bắt đầu bằng thông dịch, sau đó JIT các đoạn chạy nhiều lần. Một số hệ thống dùng nhiều tầng biên dịch với các mức tối ưu khác nhau.

### Một luồng JIT thường gặp

```mermaid
flowchart LR
    A["Biểu diễn chương trình"] --> B["Thông dịch / chạy phiên bản ban đầu"]
    B --> C["Thu thập thông tin khi chạy<br/>(ví dụ tần suất đoạn mã)"]
    C --> D{"Đáng biên dịch tối ưu?"}
    D -- "Chưa" --> B
    D -- "Có" --> E["JIT tạo mã máy"]
    E --> F["Chạy mã vừa biên dịch"]
    F --> C
```

Đây là **một thiết kế điển hình**, không phải điều kiện của mọi JIT. Có hệ thống JIT không cần bước thông dịch ban đầu; có hệ thống không đo “đoạn nóng” theo đúng cách trong sơ đồ.

Trong một engine tối ưu động, các giả định dựa trên dữ liệu runtime có thể không còn đúng. Engine **có thể** cần bỏ tối ưu, chuyển về mã tổng quát hơn hoặc biên dịch lại (*deoptimization*). Đây cũng là lựa chọn triển khai, không phải chức năng bắt buộc của mọi JIT.

### JIT giúp và tốn chi phí ở đâu?

- **Có thể cải thiện thông lượng:** đoạn lặp nhiều lần được chuyển thành mã máy tối ưu hơn.
- **Có chi phí làm nóng (warm-up):** những lần chạy đầu có thể chậm do thu thập thông tin và biên dịch.
- **Dùng thêm tài nguyên:** bộ nhớ lưu mã sinh ra, metadata và CPU cho trình biên dịch.
- **Không bảo đảm chương trình nhanh hơn trong mọi trường hợp:** với chương trình chạy rất ngắn, chi phí biên dịch có thể lớn hơn lợi ích.

**Không có JIT vẫn có runtime:** chương trình AOT thành mã máy hoặc được thông dịch từ đầu đến cuối đều có thể thực thi đầy đủ.

## 6. GC: tự động thu hồi một số loại vùng nhớ

**GC (garbage collection)** là nhóm cơ chế tự động xác định và **thu hồi bộ nhớ** không còn được chương trình sử dụng theo mô hình quản lý bộ nhớ của hệ thống. Thông thường, GC xét khả năng truy cập đến các đối tượng từ các điểm gốc (*roots*) như stack, biến tĩnh hoặc các tham chiếu mà runtime giữ.

Ví dụ khái niệm:

```text
gốc -> đối_tượng_A -> đối_tượng_B

đối_tượng_C -> đối_tượng_D    (không còn đường tham chiếu từ các gốc)
```

Với mô hình GC dựa trên *reachability*, A và B còn truy cập được; C và D có thể được coi là đối tượng cần thu hồi. Việc hai đối tượng còn tham chiếu lẫn nhau **không nhất thiết giữ chúng sống** nếu không có đường từ gốc tới chúng.

Phải hiểu chính xác giới hạn này:

1. **GC quản lý bộ nhớ theo quy tắc của bộ thu gom.** Nó không mặc nhiên quản lý mọi tài nguyên như tệp đang mở, socket, khóa hoặc giao dịch. Những tài nguyên đó có thể cần `close`, `release` hoặc cơ chế tương đương.
2. **Không phải vừa hết dùng là được thu hồi ngay.** Lịch chạy GC thường phụ thuộc vào ngưỡng sử dụng bộ nhớ, áp lực cấp phát hoặc thuật toán của hệ thống. Không nên dựa vào thời điểm GC để bảo đảm đóng tài nguyên đúng hạn.
3. **Có nhiều thuật toán và đánh đổi:** tracing, mark-and-sweep, copying, generational, concurrent, incremental... khác nhau về thông lượng, độ trễ, bộ nhớ phụ và độ phức tạp. Không phải runtime có GC nào cũng dừng toàn bộ chương trình giống nhau.
4. **GC chỉ là một cách quản lý thời gian sống bộ nhớ.** Hệ thống khác có thể dùng giải phóng thủ công, ownership/borrowing, đếm tham chiếu, arena/region, bộ cấp phát tĩnh hoặc phối hợp nhiều kỹ thuật. Đếm tham chiếu thuần túy thường cần xử lý riêng nếu có chu trình tham chiếu.

### GC có xóa bỏ lỗi bộ nhớ không?

GC có thể giảm lỗi do thu hồi bộ nhớ thủ công không đúng cách trong **vùng nhớ mà nó quản lý**, nhưng không tự động loại bỏ mọi lỗi: vẫn có thể giữ tham chiếu tới dữ liệu quá lâu gây tăng dùng bộ nhớ, truy cập sai qua giao diện native hoặc rò rỉ tài nguyên ngoài heap. Tính an toàn bộ nhớ còn phụ thuộc mô hình tham chiếu, kiểm tra truy cập và các thành phần khác.

**Không có GC vẫn có runtime:** chương trình có thể hoạt động với bộ nhớ tĩnh, quản lý thủ công hoặc với một mô hình thời gian sống khác.

## 7. VM, JIT và GC là ba câu trả lời cho ba vấn đề khác nhau

| Cơ chế | Câu hỏi chủ yếu được giải quyết | Có bắt buộc đi kèm cơ chế khác không? |
| --- | --- | --- |
| **VM ứng dụng** | Chương trình nhắm đến **mô hình thực thi** nào và được engine thực hiện thế nào? | Không bắt buộc có JIT hoặc GC |
| **JIT** | **Khi nào** và bằng cách nào biểu diễn chương trình được biến thành mã đích? | Không bắt buộc có VM hoặc GC |
| **GC** | Bộ nhớ được cấp phát động theo mô hình quản lý của hệ thống được **thu hồi** thế nào? | Không bắt buộc có VM hoặc JIT |

Một sơ đồ lớp giúp đặt đúng vị trí các cơ chế:

```text
    Ứng dụng và dữ liệu của ứng dụng
                |
    Biểu diễn có thể chạy
    (mã máy, bytecode, dạng trung gian...)
                |
    Cơ chế thực thi
    (CPU trực tiếp / bộ thông dịch / engine VM)
                |
    Nền tảng hỗ trợ
    (bộ nhớ, I/O, hệ điều hành nếu có, thiết bị)

    VM  = có thể định nghĩa một mô hình thực thi ở giữa các lớp
    JIT = có thể tạo mã đích trong quá trình thực thi
    GC  = có thể quản lý việc thu hồi vùng nhớ tại lớp phù hợp
```

**Lưu ý:** đây là mô hình minh họa để phân tích. Trong hệ thống thực, các lớp có thể gộp lại; JIT thường là thành phần trong engine VM nhưng cũng có thể dùng ngoài VM; GC có thể nằm trong thư viện hoặc hệ thống cấp phát mà không cần VM.

### Các tổ hợp có thể gặp

| Kiểu triển khai giả định | VM ứng dụng | JIT | GC | Cách chạy |
| --- | --- | --- | --- | --- |
| Chương trình mã máy native, dùng quản lý bộ nhớ thủ công | Không | Không | Không | CPU chạy mã được biên dịch trước |
| Engine bytecode chỉ dùng thông dịch, thu hồi thủ công | Có | Không | Không | VM đọc và thực hiện bytecode |
| Engine bytecode có tối ưu động và quản lý bộ nhớ tự động | Có | Có | Có | VM có thể thông dịch, JIT mã nóng và chạy GC |
| Chương trình biên dịch sẵn có thư viện GC | Không cần | Không | Có | CPU chạy mã native; thư viện/runtime thực hiện GC |
| Hệ thống sinh mã khi chạy nhưng tự quản lý bộ nhớ | Không bắt buộc | Có | Không | JIT tạo mã máy khi cần |

Các dòng là **kiến trúc khả dĩ**, không phải tên sản phẩm hay lời khẳng định mọi hệ thống đều rơi vào đúng một ô. Sự lựa chọn thực tế phụ thuộc yêu cầu về môi trường triển khai, hiệu năng, độ trễ, bộ nhớ, mức cô lập và công cụ phát triển.

## 8. Ba tình huống phân tích runtime

### Tình huống A: Bộ điều khiển nhúng nhỏ

Firmware được lưu trong bộ nhớ thiết bị và CPU chạy lệnh máy sau khi khởi động. Chương trình đọc cảm biến, cập nhật trạng thái và điều khiển đầu ra. Dữ liệu chủ yếu ở thanh ghi hoặc vùng nhớ tĩnh; không nhất thiết có hệ điều hành, VM, JIT hay GC.

- **Chức năng phổ quát:** thực thi lệnh, giữ trạng thái, điều khiển luồng, truy cập thiết bị.
- **Cơ chế được chọn:** chạy trực tiếp, tài nguyên cố định, khởi động theo quy tắc phần cứng/firmware.
- **Điều không thể suy ra:** “không có VM/GC nên không có runtime”.

### Tình huống B: Dịch vụ xử lý yêu cầu chạy trên hệ điều hành

Hệ điều hành tạo ngữ cảnh tiến trình và cung cấp system call. Mã chương trình đã được biên dịch trước; nó nhận yêu cầu, xử lý dữ liệu, gửi phản hồi và kết thúc hoặc tiếp tục phục vụ. Thư viện có thể quản lý kết nối, bộ cấp phát bộ nhớ và luồng thực thi.

- **Chức năng phổ quát:** thực thi, trạng thái, I/O, xử lý vòng đời.
- **Cơ chế được chọn:** mã native và dịch vụ hệ điều hành; có thể không cần VM/JIT/GC.
- **Điều cần kiểm tra:** thư viện nào giữ tài nguyên, ai chịu trách nhiệm đóng kết nối và giải phóng bộ nhớ.

### Tình huống C: Ứng dụng trên engine bytecode

Ứng dụng được phân phối dưới dạng bytecode. Engine nạp và xác minh biểu diễn theo thiết kế, bắt đầu thực thi, có thể JIT một số đoạn được chạy thường xuyên và có thể dùng GC để thu hồi heap. Host vẫn cung cấp dịch vụ hệ điều hành và thiết bị.

- **Chức năng phổ quát:** giống hai tình huống trên ở cấp nhu cầu, dù cách hiện thực khác.
- **Cơ chế được chọn:** VM ứng dụng; tùy sản phẩm mà có JIT, GC hoặc cả hai.
- **Điều cần kiểm tra:** VM hỗ trợ những giao diện host nào, có warm-up không, GC ảnh hưởng độ trễ thế nào.

Ba tình huống cùng đáp ứng điều kiện để **chương trình hoạt động**. Sự khác biệt là cách cung cấp khả năng thực thi, mức trừu tượng và chiến lược quản lý tài nguyên.

## 9. Cách đánh giá một runtime cụ thể

Khi gặp thuật ngữ “runtime X”, đừng vội kết luận X có VM, JIT hoặc GC. Hãy lần lượt làm rõ:

1. **Chương trình được biểu diễn bằng gì khi triển khai?** Mã máy native, bytecode hay dạng khác?
2. **Thành phần nào thực hiện lệnh?** CPU trực tiếp, bộ thông dịch, VM, trình biên dịch động hay kết hợp?
3. **Trạng thái nằm ở đâu và được ai quản lý?** Thanh ghi, stack, heap, bộ nhớ dùng chung, bộ nhớ thiết bị?
4. **Mã được biên dịch khi nào?** Trước khi chạy, trong lúc chạy hay cả hai? Có phải đoạn nào cũng đi qua JIT?
5. **Tài nguyên được thu hồi theo quy tắc nào?** Cấp phát tĩnh, thủ công, ownership, đếm tham chiếu, GC hoặc hỗn hợp?
6. **Môi trường nào cung cấp I/O và dịch vụ ngoài chương trình?** Hệ điều hành, firmware, host của VM hay một hệ thống khác?
7. **Yêu cầu vận hành nào chi phối thiết kế?** Khởi động nhanh, thông lượng, độ trễ ổn định, bộ nhớ thấp, khả năng di động hoặc cách ly?

Ví dụ, nếu một nhiệm vụ chỉ chạy trong vài mili giây, thời gian làm nóng JIT có thể là vấn đề; nếu một dịch vụ chạy lâu, khả năng tối ưu trong lúc chạy có thể hữu ích hơn. Nếu ứng dụng có yêu cầu độ trễ rất chặt, cần xem đặc tính *cụ thể* của bộ quản lý bộ nhớ và lịch tác vụ thay vì chỉ hỏi “có GC không?”.

## 10. Các nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
| --- | --- |
| “Có runtime là phải có VM.” | Runtime là ngữ cảnh thực thi; nhiều chương trình native và firmware không dùng VM ứng dụng. |
| “VM luôn chạy bằng thông dịch.” | VM có thể thông dịch, dùng JIT, dùng AOT hoặc phối hợp nhiều cơ chế. |
| “JIT là đặc tính bắt buộc của mọi ngôn ngữ hiện đại.” | JIT là một chiến lược triển khai engine; ngôn ngữ không tự quyết định bắt buộc phải có JIT. |
| “GC quản lý mọi tài nguyên của tiến trình.” | GC chủ yếu thu hồi bộ nhớ theo mô hình của nó; socket, tệp và khóa thường cần quản lý vòng đời riêng. |
| “Không có GC thì không có quản lý bộ nhớ.” | Bộ nhớ có thể được quản lý bằng nhiều phương pháp khác, kể cả vùng nhớ tĩnh. |
| “GC luôn dừng toàn bộ ứng dụng trong thời gian dài.” | Cách tạm dừng phụ thuộc thuật toán, cấu hình và tải; có các thiết kế concurrent/incremental với đánh đổi riêng. |
| “Mã native là không cần môi trường thực thi.” | CPU, bộ nhớ, điều kiện khởi động và giao diện nền tảng vẫn tạo nên ngữ cảnh thực thi. |
| “Máy ảo ứng dụng và máy ảo hệ điều hành là một.” | Một bên mô hình hóa môi trường thực thi của ứng dụng; bên kia mô hình hóa cả một máy tính. |
| “JIT luôn nhanh hơn AOT.” | Kết quả phụ thuộc khối lượng công việc, cách tối ưu và chi phí biên dịch lúc chạy. |

## 11. Tự kiểm tra hiểu biết

**Câu 1.** Một thiết bị chạy chương trình trên CPU mà không có hệ điều hành, VM, JIT hay GC. Thiết bị có runtime không?

**Gợi ý trả lời:** Có ngữ cảnh và cơ chế thực thi theo nghĩa rộng: mã lệnh, CPU, trạng thái, điều khiển luồng và tương tác thiết bị. Không nhất thiết có một thành phần phần mềm riêng tên là runtime.

**Câu 2.** Một engine thực thi bytecode bằng thông dịch và giải phóng bộ nhớ thủ công. Có thể gọi nó là VM ứng dụng không?

**Gợi ý trả lời:** Có, nếu engine cung cấp mô hình thực thi ảo cho chương trình. VM ứng dụng không bắt buộc có JIT hoặc GC.

**Câu 3.** Có JIT thì chắc chắn phải có GC không?

**Gợi ý trả lời:** Không. JIT quyết định việc tạo mã đích lúc chạy; GC quyết định việc thu hồi bộ nhớ được quản lý. Hai cơ chế giải quyết hai vấn đề khác nhau.

**Câu 4.** Vì sao một hệ thống dùng GC vẫn cần đóng tệp hoặc socket?

**Gợi ý trả lời:** Vì thu hồi bộ nhớ của đối tượng không đồng nghĩa giải phóng tức thời tài nguyên của hệ điều hành; thời điểm GC thường không xác định chính xác.

**Câu 5.** Một dịch vụ khởi động chậm nhưng chạy lâu rất nhanh. Có thể kết luận chắc chắn nguyên nhân là JIT không?

**Gợi ý trả lời:** Không. JIT warm-up là **một giả thuyết**, nhưng còn có thể do nạp dữ liệu, khởi tạo kết nối, cache, I/O hoặc nhiều nguyên nhân khác. Cần quan sát đường chạy và đo đạc thực tế.

## Ghi nhớ

Một runtime phải **đáp ứng được các nhu cầu thực thi** của chương trình: biểu diễn hành vi, thực hiện hành vi, giữ trạng thái, điều khiển luồng và tương tác môi trường theo yêu cầu của hệ thống. Còn **VM** là một cách tạo mô hình thực thi, **JIT** là một chiến lược sinh mã trong lúc chạy, và **GC** là một chiến lược thu hồi bộ nhớ tự động. Chúng là những cơ chế **tùy chọn, độc lập về mục đích và có thể kết hợp**, không phải ba thành phần bắt buộc của mọi runtime.
