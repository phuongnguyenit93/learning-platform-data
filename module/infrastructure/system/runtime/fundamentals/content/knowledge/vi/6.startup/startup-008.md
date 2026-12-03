# Thứ tự khởi tạo, phụ thuộc vòng và lỗi trước điểm vào ứng dụng

> **Chương:** Khởi động  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học tập trung vào cách xác định thứ tự chuẩn bị các thành phần, phát hiện và xử lý phụ thuộc vòng, cũng như khoanh vùng lỗi khiến chương trình chưa thể chuyển quyền đến điểm vào của mã ứng dụng.

## 1. Vì sao thứ tự khởi tạo quan trọng?

Một ứng dụng thường được tạo thành từ nhiều thành phần: cấu hình, bộ ghi log, bộ cấp phát bộ nhớ, thư viện, module, kết nối dữ liệu, bộ xử lý yêu cầu, scheduler hoặc các dịch vụ nền. Mỗi thành phần có thể cần một số thành phần khác tồn tại và sẵn sàng trước khi nó hoạt động.

Ví dụ, một dịch vụ xử lý báo cáo cần cấu hình để biết nơi lưu dữ liệu; kết nối dữ liệu cần cấu hình địa chỉ và thông tin xác thực; bộ tiếp nhận yêu cầu chỉ nên nhận công việc khi bộ xử lý báo cáo đã sẵn sàng. Nếu khởi tạo sai thứ tự, chương trình có thể:

- Đọc một dịch vụ khi dịch vụ đó chưa được thiết lập.
- Quan sát một đối tượng hoặc module mới chỉ được khởi tạo một phần.
- Chờ vô hạn vì hai thành phần đang chờ nhau.
- Tạo tài nguyên rồi thất bại ở bước tiếp theo mà không thu hồi đúng cách.
- Báo lỗi trước khi điểm vào ứng dụng được gọi, khiến người vận hành nhầm lỗi khởi động với lỗi nghiệp vụ.

Khởi tạo là một bài toán **phụ thuộc và điều phối**. Ta cần biết thành phần nào cần thành phần nào, điều kiện nào phải được đáp ứng, ai sở hữu vòng đời và cách xử lý khi một bước thất bại.

Sau bài học, bạn cần có khả năng:

1. Mô hình hóa phụ thuộc khởi tạo thành đồ thị và xác định thứ tự hợp lệ.
2. Phân biệt phụ thuộc khởi tạo, phụ thuộc khi chạy và phụ thuộc tùy chọn.
3. Nhận diện phụ thuộc vòng trực tiếp, gián tiếp và các kiểu vòng chờ khi khởi tạo.
4. Chọn cách xử lý phù hợp: thay đổi kiến trúc, tách giai đoạn, trì hoãn hoặc điều phối qua một thành phần trung gian.
5. Phân tích lỗi trước điểm vào ứng dụng bằng mốc trạng thái, log, mã lỗi và đồ thị phụ thuộc.

## 2. Khái niệm nền tảng

| Khái niệm | Ý nghĩa | Câu hỏi thực tế |
|---|---|---|
| **Thành phần (component)** | Một đơn vị có trách nhiệm và vòng đời xác định | Thành phần này cung cấp chức năng gì? |
| **Khởi tạo (initialization)** | Chuẩn bị trạng thái và tài nguyên để thành phần hoạt động | Điều gì phải đúng trước khi thành phần được dùng? |
| **Phụ thuộc (dependency)** | Quan hệ trong đó một thành phần cần năng lực hoặc trạng thái từ thành phần khác | Ai cần ai, và cần ở giai đoạn nào? |
| **Đồ thị phụ thuộc (dependency graph)** | Mô hình các thành phần và quan hệ phụ thuộc | Có thứ tự khởi tạo hợp lệ không? |
| **Phụ thuộc vòng (cycle)** | Một chuỗi quan hệ phụ thuộc quay trở lại thành phần ban đầu | Có thành phần nào chờ chính nó thông qua thành phần khác không? |
| **Khởi tạo một phần (partial initialization)** | Thành phần đã bắt đầu tạo trạng thái nhưng chưa đạt điều kiện sẵn sàng | Ai có thể nhìn thấy trạng thái chưa hoàn chỉnh? |
| **Điều phối khởi tạo (startup orchestration)** | Cơ chế quyết định bước nào được chạy, khi nào và xử lý kết quả ra sao | Ai quản lý thứ tự, timeout và lỗi? |
| **Điểm vào ứng dụng (application entry point)** | Điểm runtime/framework gọi để bắt đầu logic ứng dụng theo hợp đồng | Những điều kiện nào phải hoàn tất trước khi gọi? |
| **Readiness** | Trạng thái đáp ứng điều kiện nhận công việc | Thành phần đã thực sự phục vụ được chưa? |

Một phụ thuộc có thể là **phụ thuộc về dữ liệu**, **dịch vụ**, **module**, **tài nguyên**, **quyền**, **thứ tự sự kiện** hoặc **khả năng môi trường**. Không phải mọi phụ thuộc đều là một lời gọi hàm trực tiếp.

### Phụ thuộc khởi tạo khác phụ thuộc khi chạy

- **Phụ thuộc khởi tạo:** B không thể hoàn tất chuẩn bị nếu A chưa hoàn tất một điều kiện nào đó. Ví dụ: bộ tiếp nhận yêu cầu cần cấu hình cổng trước khi mở listener.
- **Phụ thuộc khi chạy:** B chỉ cần A khi một thao tác cụ thể được thực hiện. Ví dụ: một nhánh xử lý chỉ gọi dịch vụ chuyển đổi tiền tệ khi có giao dịch ngoại tệ.
- **Phụ thuộc tùy chọn:** B có thể hoạt động ở chế độ giảm năng lực nếu A không có. Ví dụ: không có dịch vụ gợi ý thì chức năng gợi ý bị tắt, còn chức năng chính vẫn phục vụ.

Một thành phần có thể không cần phụ thuộc nào để khởi tạo nhưng lại cần nó khi chạy; cũng có thể cần một cấu hình ở thời điểm khởi tạo nhưng không cần truy cập cấu hình đó ở mọi thao tác sau này.

## 3. Mô hình hóa thứ tự bằng đồ thị phụ thuộc

Hãy coi mỗi thành phần là một nút. Nếu B cần A sẵn sàng trước khi B khởi tạo, ta biểu diễn quan hệ **A → B**: A phải được chuẩn bị trước B.

~~~mermaid
flowchart TD
    CFG["Cấu hình"] --> LOG["Log"]
    CFG --> DB["Kết nối dữ liệu"]
    LOG --> REPORT["Bộ xử lý báo cáo"]
    DB --> REPORT
    REPORT --> API["Bộ tiếp nhận yêu cầu"]
    CFG --> API
~~~

Trong đồ thị này:

- Cấu hình là điều kiện đầu vào cho log và kết nối dữ liệu.
- Bộ xử lý báo cáo cần cả log lẫn kết nối dữ liệu.
- Bộ tiếp nhận yêu cầu cần cấu hình và bộ xử lý báo cáo.

Một thứ tự hợp lệ có thể là:

~~~text
1. Cấu hình
2. Log
3. Kết nối dữ liệu
4. Bộ xử lý báo cáo
5. Bộ tiếp nhận yêu cầu
~~~

Log và kết nối dữ liệu độc lập với nhau trong đồ thị này nên có thể khởi tạo song song, nếu việc khởi tạo của chúng an toàn khi chạy đồng thời và tài nguyên dùng chung đã sẵn sàng.

### 3.1. Đồ thị có hướng không chu trình (DAG)

Nếu đồ thị phụ thuộc không có chu trình, nó là một **DAG** (directed acyclic graph). Một DAG có ít nhất một thứ tự tuyến tính thỏa mãn mọi quan hệ phụ thuộc. Thứ tự đó được gọi là **topological order**.

Điều này không có nghĩa chỉ có một thứ tự đúng. Nếu hai thành phần không phụ thuộc nhau, chúng có thể đổi vị trí hoặc khởi tạo song song.

### 3.2. Cách tìm một thứ tự hợp lệ

Một thuật toán phổ biến là **Kahn**:

1. Đếm số phụ thuộc đầu vào còn chưa hoàn tất của mỗi nút (in-degree theo hướng A → B).
2. Đưa các nút có số đếm bằng 0 vào hàng đợi.
3. Lấy một nút ra, ghi nó vào thứ tự khởi tạo.
4. Xem các nút phụ thuộc vào nút vừa xử lý; giảm bộ đếm của chúng.
5. Khi một nút có bộ đếm về 0, đưa nó vào hàng đợi.
6. Lặp đến khi hàng đợi rỗng.
7. Nếu vẫn còn nút chưa được xử lý, phần còn lại chứa ít nhất một chu trình hoặc phụ thuộc chưa được mô hình hóa đúng.

Mã giả:

~~~text
THỨ_TỰ_KHỞI_TẠO(đồ_thị):
    với mỗi nút v:
        còn_thiếu[v] = số phụ thuộc cần hoàn tất của v

    hàng_đợi = tất cả nút có còn_thiếu[v] = 0
    kết_quả = []

    trong khi hàng_đợi không rỗng:
        a = lấy_một_nút(hàng_đợi)
        thêm a vào kết_quả

        với mỗi nút b phụ thuộc vào a:
            còn_thiếu[b] = còn_thiếu[b] - 1
            nếu còn_thiếu[b] = 0:
                thêm b vào hàng_đợi

    nếu số nút trong kết_quả < tổng số nút:
        báo "có chu trình hoặc phụ thuộc chưa giải quyết"

    trả về kết_quả
~~~

Với biểu diễn đồ thị phù hợp, thuật toán có độ phức tạp tuyến tính theo số nút và số cạnh, thường viết là **O(V + E)**. Đây là chi phí tìm thứ tự, không phải thời gian thực tế để khởi tạo các dịch vụ.

### 3.3. Thứ tự tĩnh và điều kiện động

Không phải mọi phụ thuộc đều biết được trước khi chạy. Ví dụ:

- Cấu hình có thể quyết định module tùy chọn nào được nạp.
- Một plugin có thể được phát hiện từ thư mục triển khai.
- Một dịch vụ bên ngoài có thể chỉ được xác định qua khám phá dịch vụ.
- Một thành phần có thể sẵn sàng sau một số lần thử kết nối.

Với phụ thuộc động, runtime có thể xây dựng hoặc cập nhật đồ thị trong lúc chạy. Khi đó phải xác định rõ **thời điểm chốt đồ thị**, cách xử lý phụ thuộc mới và điều kiện không cho phép thay đổi sau khi readiness đạt.

## 4. Phân loại phụ thuộc để chọn cách khởi tạo

Không phải tất cả cạnh trong đồ thị đều có cùng ý nghĩa. Nếu gom mọi quan hệ thành “cần trước” mà không phân loại, hệ thống dễ tạo thứ tự quá chặt hoặc phụ thuộc vòng không cần thiết.

| Loại phụ thuộc | Mô tả | Ví dụ | Cách xử lý |
|---|---|---|---|
| **Bắt buộc và sớm** | Cần có trước khi thành phần khởi tạo | Bộ cấp phát cần trước dịch vụ tạo đối tượng | Đưa vào đồ thị khởi tạo |
| **Bắt buộc khi dùng** | Chỉ cần tại thao tác cụ thể | Module xuất báo cáo cần khi người dùng yêu cầu xuất | Nạp/kiểm tra khi sử dụng hoặc chuẩn bị trước nếu SLA yêu cầu |
| **Tùy chọn** | Có thể thiếu mà chức năng chính vẫn chạy | Dịch vụ gợi ý hoặc thống kê phụ | Khởi tạo có điều kiện, công bố năng lực giảm |
| **Có thể trì hoãn (lazy)** | Không cần cho giai đoạn sẵn sàng ban đầu | Module hiếm dùng | Khởi tạo khi truy cập đầu tiên, xử lý lỗi tại điểm dùng |
| **Theo thứ tự sự kiện** | Cần một sự kiện hoặc trạng thái trước khi tiếp tục | Nhận tín hiệu cấu hình đã nạp | Điều phối bằng trạng thái/sự kiện có timeout |
| **Ngoại vi** | Phụ thuộc hệ thống ngoài tiến trình | Cơ sở dữ liệu, dịch vụ mạng, thiết bị | Kiểm tra khả năng truy cập, timeout, retry có giới hạn |

### Eager và lazy initialization

**Eager initialization** chuẩn bị thành phần sớm, thường trong giai đoạn khởi động. Lợi ích là lỗi được phát hiện sớm và đường xử lý đầu tiên có thể ổn định hơn; chi phí là thời gian khởi động và tài nguyên ban đầu tăng.

**Lazy initialization** chỉ chuẩn bị thành phần khi có nhu cầu. Lợi ích là không tốn tài nguyên cho chức năng chưa dùng; đổi lại, lần sử dụng đầu tiên có thể chậm và lỗi khởi tạo xuất hiện muộn trong quá trình phục vụ.

~~~mermaid
flowchart TD
    A["Ứng dụng khởi động"] --> B{"Chiến lược"}
    B -->|Eager| C["Khởi tạo thành phần ngay"]
    C --> D["Kiểm tra thành công trước readiness"]
    B -->|Lazy| E["Đăng ký cách tạo thành phần"]
    E --> F["Ứng dụng đạt readiness nếu thành phần không bắt buộc"]
    F --> G["Lần đầu có yêu cầu dùng thành phần"]
    G --> H["Tạo và kiểm tra thành phần"]
    D --> I["Xử lý công việc"]
    H --> I
~~~

Lazy không có nghĩa là bỏ qua phụ thuộc. Nó **chuyển thời điểm đáp ứng phụ thuộc** từ lúc khởi động sang lúc dùng. Nếu thành phần là bắt buộc cho mọi yêu cầu, lazy initialization có thể chỉ chuyển lỗi khởi động thành lỗi yêu cầu đầu tiên.

## 5. Phụ thuộc vòng: nhận diện và hiểu nguyên nhân

### 5.1. Vòng trực tiếp

Một thành phần tự phụ thuộc vào chính nó:

~~~mermaid
flowchart LR
    A["Thành phần A"] --> A
~~~

Ví dụ: hàm khởi tạo của một bộ quản lý cấu hình gọi lại chính thao tác khởi tạo đó trước khi đánh dấu hoàn tất. Nếu không có cơ chế nhận diện trạng thái đang khởi tạo, nó có thể đệ quy vô hạn hoặc chờ chính mình.

### 5.2. Vòng gián tiếp

Một chuỗi phụ thuộc quay về thành phần ban đầu:

~~~mermaid
flowchart LR
    A["A: cấu hình"] --> B["B: logger"]
    B --> C["C: dịch vụ thông báo"]
    C --> A
~~~

Ví dụ:

- A cần B để đọc/ghi thông tin.
- B cần C để gửi thông báo khi có lỗi.
- C cần A để đọc cấu hình endpoint.

Không thành phần nào có thể hoàn tất nếu chờ thành phần tiếp theo khởi tạo xong. Đây là **chu trình trong đồ thị**, dù mỗi lời gọi riêng lẻ có vẻ hợp lý.

### 5.3. Vòng phụ thuộc dịch vụ khi khởi tạo

Vòng không nhất thiết đến từ module import. Nó có thể xuất hiện giữa các dịch vụ:

~~~mermaid
sequenceDiagram
    participant A as Dịch vụ A
    participant B as Dịch vụ B
    A->>B: Chờ B sẵn sàng
    B->>A: Chờ A sẵn sàng
    Note over A,B: Cả hai chưa thể hoàn tất
~~~

Hai dịch vụ có thể đã mở kết nối nhưng vẫn không đạt trạng thái ready vì mỗi bên chờ bên kia công bố readiness. Đây là **vòng chờ trạng thái**, không nhất thiết là vòng tham chiếu module.

### 5.4. Vòng khóa và deadlock

Một kiểu khác là hai thành phần lấy khóa theo thứ tự đối nghịch:

- A giữ khóa L1 và chờ L2.
- B giữ khóa L2 và chờ L1.

Không có lời gọi khởi tạo quay về trực tiếp, nhưng hai tác vụ không thể tiến triển. Đây là deadlock ở mức đồng bộ/tài nguyên. Khi phân tích khởi động, cần phân biệt:

1. **Dependency cycle:** quan hệ phụ thuộc giữa thành phần tạo thành chu trình.
2. **Wait-for cycle:** tác vụ đang chờ tài nguyên hoặc trạng thái của nhau.
3. **Call recursion:** lời gọi lặp quay về cùng đường thực thi.

Chúng có thể cùng xuất hiện, nhưng cách phát hiện và khắc phục khác nhau.

## 6. Điều gì xảy ra khi khởi tạo qua một chu trình?

Giả sử hệ thống cho phép A và B tham chiếu nhau, và mỗi thành phần được đánh dấu hoàn tất sau khi initializer kết thúc.

~~~text
Khởi tạo A
  -> cần B
       -> khởi tạo B
            -> cần A
                 -> A đang khởi tạo, chưa hoàn tất
~~~

Tùy cơ chế, kết quả có thể là:

- **Đệ quy vô hạn:** A lại gọi khởi tạo A và tiếp tục lặp.
- **Deadlock:** A chờ B hoàn tất; B chờ A hoàn tất.
- **Quan sát trạng thái một phần:** B nhận được tham chiếu đến A nhưng một số trường/dịch vụ của A chưa sẵn sàng.
- **Lỗi phát hiện chu trình:** runtime hoặc bộ quản lý module từ chối phụ thuộc vòng.
- **Hành vi phụ thuộc thứ tự:** chương trình chạy được ở một thứ tự khởi tạo nhưng thất bại ở thứ tự khác.

### 6.1. Trạng thái “đang khởi tạo” cần được phân biệt

Một thành phần nên có trạng thái vòng đời rõ ràng, ví dụ:

~~~text
UNINITIALIZED
    -> INITIALIZING
    -> READY
    -> FAILED
    -> STOPPING
    -> STOPPED
~~~

Nếu một thành phần được yêu cầu trong khi đang ở **INITIALIZING**, hệ thống phải có chính sách cụ thể:

- Báo lỗi chu trình.
- Trả một handle/proxy chỉ cho phép một số thao tác an toàn.
- Cho phép tham chiếu nhưng cấm gọi dịch vụ cho đến khi ready.
- Dùng một pha đăng ký trước rồi hoàn thiện liên kết sau.

Không có chính sách rõ ràng, tham chiếu một phần rất dễ biến thành lỗi khó tái hiện.

### 6.2. Module cycle và service cycle không giống nhau

| Vòng phụ thuộc module | Vòng phụ thuộc dịch vụ |
|---|---|
| Quan hệ giữa module/package/đơn vị nạp mã | Quan hệ giữa các thành phần đang cung cấp chức năng |
| Có thể xảy ra trong phân giải import, symbol hoặc khởi tạo module | Có thể xảy ra khi chờ kết nối, readiness hoặc phản hồi |
| Thường phát hiện qua đồ thị nạp/liên kết hoặc import | Cần xem đồ thị dịch vụ, log trạng thái và wait-for |
| Có thể xử lý bằng tách module hoặc đổi hướng phụ thuộc | Có thể xử lý bằng tách giao thức, bỏ chờ vòng hoặc dùng điều phối ngoài |

Một module có thể không có vòng import nhưng hai dịch vụ bên trong vẫn chờ nhau. Ngược lại, vòng import có thể được hệ thống cho phép nếu chỉ chia sẻ khai báo và không truy cập trạng thái khởi tạo một phần. Cần xem **ngữ nghĩa thực tế**, không chỉ nhìn tên module.

## 7. Phát hiện chu trình trước khi chạy

### 7.1. Kiểm tra đồ thị

Nếu danh sách phụ thuộc được biết trước, hãy kiểm tra đồ thị trước khi bắt đầu khởi tạo. Một topological sort không xử lý hết tất cả nút là dấu hiệu có chu trình hoặc cạnh phụ thuộc chưa được giải quyết.

Một cách khác là DFS với ba trạng thái:

- **WHITE:** chưa thăm.
- **GRAY:** đang nằm trên đường duyệt hiện tại.
- **BLACK:** đã duyệt xong.

Nếu DFS gặp một nút GRAY, đã có cạnh quay về một nút trên đường đi hiện tại; đó là bằng chứng của chu trình.

~~~text
DFS(v):
    đánh_dấu v = GRAY

    với mỗi phụ_thuộc u của v:
        nếu u là GRAY:
            ghi_nhận_chu_trình(v, u)
        nếu u là WHITE:
            DFS(u)

    đánh_dấu v = BLACK
~~~

Từ các cạnh quay lại, công cụ có thể dựng một chuỗi giải thích như **A → B → C → A** thay vì chỉ báo “không thể khởi tạo”.

### 7.2. Kiểm tra tĩnh có giới hạn

Không phải mọi phụ thuộc đều được biết trước. Một dịch vụ có thể phát hiện plugin khi chạy, đọc cấu hình từ hệ thống ngoài hoặc chọn backend theo môi trường. Vì vậy:

- Phân tích tĩnh giúp phát hiện vòng trong phần phụ thuộc đã biết.
- Kiểm tra lúc chạy giúp phát hiện cạnh mới và chu trình thực tế.
- Theo dõi trạng thái chờ giúp phát hiện deadlock không hiện rõ trong đồ thị module.

Một báo cáo tốt nên chỉ ra **phạm vi đồ thị đã kiểm tra** và những phụ thuộc động chưa thể xác nhận.

### 7.3. Ghi nhận phụ thuộc khi khởi tạo

Mỗi lần một thành phần yêu cầu thành phần khác trong giai đoạn khởi tạo, có thể ghi một sự kiện:

~~~text
component=A
phase=INITIALIZING
requires=B
reason=configuration-provider
timestamp=...
~~~

Từ các sự kiện này, hệ thống có thể dựng đồ thị thực tế và phát hiện:

- Thành phần đang chờ ai.
- Thành phần nào đang giữ trạng thái INITIALIZING quá lâu.
- Chu trình xuất hiện ở lần chạy nào.
- Phụ thuộc nào chỉ xuất hiện trong một cấu hình cụ thể.

Không nên ghi bí mật cấu hình, token hoặc dữ liệu nhạy cảm vào sự kiện chẩn đoán.

## 8. Cách phá hoặc thiết kế lại phụ thuộc vòng

Không có một kỹ thuật duy nhất giải quyết mọi chu trình. Trước hết hãy hỏi: **Hai thành phần thực sự cần nhau ở cùng một giai đoạn không?** Nhiều chu trình chỉ xuất hiện vì trách nhiệm bị đặt sai chỗ hoặc khởi tạo quá sớm.

### 8.1. Tách phần dùng chung thành thành phần thứ ba

Nếu A cần một phần của B và B cần một phần của A, có thể cả hai đang phụ thuộc vào cùng một năng lực nền. Tách năng lực đó thành C:

~~~mermaid
flowchart LR
    subgraph Before["Trước"]
        A1["A"] --> B1["B"]
        B1 --> A1
    end
    subgraph After["Sau"]
        A2["A"] --> C["C: chức năng chung"]
        B2["B"] --> C
    end
~~~

Ví dụ, nếu logger cần cấu hình và dịch vụ cấu hình lại dùng logger để báo lỗi, hãy tạo một kênh lỗi tối thiểu độc lập hoặc một giao diện log nền không phụ thuộc cấu hình đầy đủ. Sau khi cấu hình sẵn sàng, logger có thể chuyển sang cấu hình hoàn chỉnh.

### 8.2. Đảo chiều phụ thuộc qua giao diện hoặc sự kiện

Thay vì A trực tiếp tạo và chờ B, A có thể công bố một giao diện mà B đăng ký sau. Hoặc A phát sự kiện “đã sẵn sàng”, còn B phản ứng khi nhận sự kiện.

Điều này làm giảm liên kết trực tiếp, nhưng cần quy định:

- Ai sở hữu giao diện và vòng đời đăng ký?
- Nếu sự kiện phát ra trước khi B đăng ký thì sao?
- Sự kiện có được lưu để phát lại hay không?
- Nếu B khởi tạo thất bại thì A có tiếp tục được không?

Event-driven không tự động loại bỏ mọi chu trình; hai thành phần vẫn có thể chờ sự kiện của nhau. Cần kiểm tra trạng thái và điều kiện chờ.

### 8.3. Tách hai pha: đăng ký trước, kích hoạt sau

Một số hệ thống cần hai thành phần biết nhau nhưng không cần gọi nhau ngay khi tạo:

1. **Pha đăng ký:** tạo đối tượng/handle và đăng ký tham chiếu, chưa gọi chức năng phụ thuộc.
2. **Pha kích hoạt:** sau khi mọi tham chiếu cần thiết đã được gắn, mới cho phép gọi dịch vụ.

~~~mermaid
flowchart TD
    A["Tạo thành phần A"] --> B["Đăng ký tham chiếu A"]
    C["Tạo thành phần B"] --> D["Đăng ký tham chiếu B"]
    B --> E["Kiểm tra các tham chiếu"]
    D --> E
    E --> F["Kích hoạt A và B"]
    F --> G["Cho phép xử lý công việc"]
~~~

Đây là mô hình hai pha. Nó chỉ an toàn nếu **không có lời gọi nghiệp vụ trước pha kích hoạt** và hệ thống biết xử lý trường hợp một thành phần không hoàn tất.

### 8.4. Trì hoãn phụ thuộc bằng provider/factory

A có thể giữ một đối tượng cung cấp khả năng lấy B khi cần, thay vì tạo B ngay trong lúc A khởi tạo. Cách này phá phụ thuộc khởi tạo nếu A chưa cần B để trở thành ready.

Tuy nhiên, provider chỉ trì hoãn thời điểm tạo. Nếu A gọi provider trong initializer còn B lại cần A, chu trình vẫn xảy ra. Nếu B là điều kiện bắt buộc cho mọi thao tác, lỗi có thể chỉ xuất hiện ở yêu cầu đầu tiên.

### 8.5. Đưa điều phối ra ngoài các thành phần

Thay vì A và B tự khởi tạo lẫn nhau, một startup coordinator có thể tạo theo thứ tự:

~~~text
coordinator:
    tạo A ở trạng thái chưa kích hoạt
    tạo B ở trạng thái chưa kích hoạt
    kết nối các tham chiếu cần thiết
    kiểm tra phụ thuộc
    kích hoạt A
    kích hoạt B
    công bố readiness
~~~

Coordinator làm rõ trách nhiệm và thứ tự. Nhưng nó không nên trở thành một thành phần khổng lồ biết mọi chi tiết nội bộ; mỗi thành phần vẫn cần công bố hợp đồng khởi tạo, điều kiện sẵn sàng và cách đóng.

### 8.6. Chấp nhận phụ thuộc vòng có kiểm soát

Một số mô hình cho phép tham chiếu vòng, ví dụ hai cấu trúc dữ liệu có quan hệ hai chiều hoặc các khai báo kiểu tham chiếu lẫn nhau. Điều này khác với việc **khởi tạo đồng thời hai dịch vụ cần nhau ngay lập tức**.

Vòng tham chiếu có thể an toàn nếu:

- Việc tạo cấu trúc ban đầu không cần gọi qua lại.
- Các trường cần thiết được gán trước khi đối tượng được công bố.
- Có quy tắc rõ về trạng thái một phần.
- Các thao tác chỉ được gọi sau khi hoàn tất pha kích hoạt.

Hãy đánh giá chu trình theo **thời điểm và loại tương tác**, không chỉ theo việc có cạnh vòng hay không.

## 9. Khởi tạo song song và đồng bộ

Các nhánh không phụ thuộc có thể chạy đồng thời để giảm thời gian khởi động. Nhưng việc chạy song song làm xuất hiện vấn đề đồng bộ và lỗi tổng hợp.

### 9.1. Điều kiện để chạy song song

- Không có phụ thuộc thứ tự giữa hai nhánh.
- Trạng thái dùng chung đã được chuẩn bị và truy cập an toàn.
- Tài nguyên nền đủ đáp ứng mức song song.
- Mỗi nhánh có timeout/deadline và cách báo kết quả.
- Có quy tắc khi một nhánh thất bại: hủy nhánh còn lại, tiếp tục chế độ giảm năng lực hay rollback.

### 9.2. Barrier và tổng hợp kết quả

Một **barrier** có thể yêu cầu tất cả thành phần bắt buộc hoàn tất trước khi chuyển sang giai đoạn tiếp:

~~~mermaid
flowchart TD
    A["Cấu hình sẵn sàng"] --> B["Khởi tạo log"]
    A --> C["Khởi tạo dữ liệu"]
    A --> D["Khởi tạo cache"]
    B --> E{"Barrier: các nhánh bắt buộc hoàn tất?"}
    C --> E
    D --> E
    E -->|Có| F["Kích hoạt bộ xử lý"]
    E -->|Không / có lỗi| G["Xử lý thất bại hoặc chế độ degraded"]
~~~

Nếu một nhánh tùy chọn thất bại, barrier không nhất thiết phải chặn toàn bộ ứng dụng. Cần phân loại phụ thuộc bắt buộc và tùy chọn trước khi định nghĩa điều kiện hoàn tất.

### 9.3. Deadlock và lock ordering

Khi khởi tạo đồng thời, hai nhánh có thể lấy khóa theo thứ tự khác nhau. Một quy tắc phổ biến là **quy định thứ tự toàn cục khi lấy nhiều khóa**, để mọi đường đi tuân thủ cùng thứ tự. Một lựa chọn khác là giảm phạm vi khóa hoặc tránh gọi mã bên ngoài trong lúc đang giữ khóa.

Không nên giữ khóa khởi tạo toàn cục trong khi chờ mạng hoặc dịch vụ ngoài. Điều đó có thể làm một lần chậm hoặc treo khiến mọi nhánh khởi tạo khác bị chặn theo.

## 10. Lỗi trước điểm vào ứng dụng

### 10.1. Phân loại lỗi theo giai đoạn

| Giai đoạn | Ví dụ | Dấu hiệu |
|---|---|---|
| **Launch/context** | Sai tham số, thiếu quyền, môi trường không hợp lệ | Host/bộ điều phối từ chối tạo phiên |
| **Loading** | Sai định dạng, không đọc được ảnh mã, thiếu module | Loader báo lỗi trước runtime entry |
| **Linking/binding** | Không tìm được symbol, sai phiên bản hoặc giao ước | Lỗi resolve/link trước mã ứng dụng |
| **Runtime bootstrap** | Không tạo được vùng nhớ, scheduler hoặc cơ chế nền | Runtime entry đã bắt đầu nhưng bootstrap chưa hoàn tất |
| **Dependency initialization** | Thành phần cần nhau, chờ nhau hoặc chưa sẵn sàng | Đồ thị còn nút chưa hoàn tất, trạng thái INITIALIZING kéo dài |
| **Application initialization** | Cấu hình sai, kết nối bắt buộc thất bại | Mã khởi tạo ứng dụng đã chạy nhưng entry/handler chưa được công bố |
| **Handoff/entry contract** | Sai tham số, lỗi trong callback hoặc điều kiện bàn giao | Runtime gọi entry nhưng ứng dụng không tiếp tục đúng hợp đồng |

Một lỗi trước điểm vào ứng dụng không nhất thiết là lỗi trước mọi mã. Loader, runtime hoặc mã khởi tạo module có thể đã chạy nhiều lệnh. Cụm từ **trước application entry** chỉ xác định rằng điểm bắt đầu logic ứng dụng theo hợp đồng chưa được gọi hoặc chưa hoàn tất handoff.

### 10.2. Fail fast hay tiếp tục với năng lực giảm?

| Loại lỗi | Hướng xử lý thường phù hợp | Lý do |
|---|---|---|
| Sai định dạng tạo tác/không tương thích | Fail fast | Không có cơ sở an toàn để tiếp tục |
| Thiếu phụ thuộc bắt buộc | Dừng khởi tạo hoặc chờ có giới hạn nếu có thể phục hồi | Chức năng chính chưa thể hoạt động đúng |
| Thiếu phụ thuộc tùy chọn | Có thể tiếp tục ở trạng thái degraded | Chỉ một năng lực không thiết yếu bị ảnh hưởng |
| Lỗi cấu hình không hợp lệ | Fail fast với thông báo rõ | Retry không sửa được dữ liệu cấu hình sai |
| Dịch vụ ngoài tạm thời không phản hồi | Retry có giới hạn, backoff và deadline | Có thể phục hồi nhưng không được chờ vô hạn |
| Lỗi tài nguyên vượt giới hạn | Dừng hoặc giảm mức sử dụng theo chính sách | Retry ngay có thể làm cạn tài nguyên hơn |

### 10.3. Truyền lỗi qua các tầng

Khi một thành phần B phụ thuộc A, lỗi khởi tạo của A cần được truyền đến nơi điều phối B. Một báo cáo lỗi hữu ích nên gồm:

- Thành phần khởi tạo thất bại và giai đoạn.
- Phụ thuộc trực tiếp đang cần.
- Lỗi gốc (root cause) và lỗi bao ngoài nếu có.
- Thời điểm bắt đầu, thời gian chờ, số lần thử.
- Trạng thái tài nguyên đã tạo và hành động cleanup.
- Quyết định cuối cùng: retry, degraded, abort hay fail.

Không nên chỉ báo “B khởi tạo thất bại” nếu nguyên nhân thật là “A không thể đọc cấu hình”. Giữ chuỗi nguyên nhân giúp người vận hành tránh sửa nhầm tầng.

## 11. Retry, timeout, rollback và tính nguyên tử

Khởi tạo có thể tạo tác dụng phụ. Nếu thất bại giữa chừng, hệ thống phải biết phần nào đã hoàn thành và tài nguyên nào cần thu hồi.

### 11.1. Retry có phân loại

Một chính sách retry nên xác định:

1. **Loại lỗi nào được thử lại?** Timeout mạng có thể tạm thời; sai cấu hình thường không.
2. **Số lần tối đa?** Tránh vòng lặp vô hạn.
3. **Khoảng chờ?** Backoff giúp giảm áp lực lên dịch vụ đang lỗi.
4. **Deadline tổng?** Một bước không được chiếm vô hạn thời gian khởi động.
5. **Điều kiện dừng?** Khi có tín hiệu shutdown hoặc phiên đã bị hủy.

Ví dụ:

~~~text
thử kết nối tối đa 4 lần
  nếu thành công:
      đánh dấu phụ thuộc READY
      tiếp tục
  nếu lỗi không thể retry:
      báo lỗi gốc và dừng
  nếu còn lượt:
      chờ theo backoff, không vượt deadline

nếu hết lượt:
    báo phụ thuộc bắt buộc không sẵn sàng
~~~

Các con số trong ví dụ chỉ minh họa. Giá trị thực tế cần dựa trên SLA, đặc tính dịch vụ ngoài và thời hạn khởi động.

### 11.2. Rollback và cleanup

Nếu bước khởi tạo thứ ba thất bại sau khi hai bước đầu đã tạo tài nguyên, có thể thu hồi theo thứ tự ngược:

~~~text
khởi tạo A thành công
khởi tạo B thành công
khởi tạo C thất bại

đóng B
đóng A
báo lỗi C là nguyên nhân ban đầu
~~~

Thứ tự ngược thường phù hợp khi B phụ thuộc A: B cần được đóng trước khi A bị thu hồi. Tuy nhiên, cleanup có thể thất bại hoặc không thể hoàn tác mọi tác dụng phụ.

### 11.3. Hoàn tác không phải lúc nào cũng tuyệt đối

Một thao tác như tạo tài nguyên bên ngoài, gửi thông điệp hoặc cập nhật dữ liệu có thể đã được hệ thống khác quan sát. Không thể đơn giản xóa sự kiện đã gửi. Khi đó cần:

- **Compensation:** thực hiện thao tác bù có ý nghĩa nghiệp vụ.
- **Idempotency key:** nhận diện lần thực hiện để tránh tạo tác dụng phụ trùng khi retry.
- **Ownership:** xác định thành phần nào chịu trách nhiệm đóng/hoàn tác.
- **Durable state:** ghi nhận tiến độ nếu cần phục hồi sau khi tiến trình bị dừng.

### 11.4. Failure atomicity

Một giai đoạn khởi tạo có tính **nguyên tử về mặt trạng thái công bố** nếu thành phần chỉ được coi là sẵn sàng sau khi tất cả điều kiện bắt buộc hoàn tất. Trong quá trình chuẩn bị, trạng thái một phần không được lộ cho người dùng khác nếu hợp đồng không cho phép.

Không phải mọi tác dụng phụ bên ngoài đều có thể nguyên tử. Nhưng có thể thiết kế để **không công bố đối tượng/dịch vụ chưa hoàn tất** và có quy trình bù/cleanup rõ ràng khi thất bại.

## 12. Quan sát và chẩn đoán chuỗi khởi tạo

### 12.1. Mỗi bước cần có trạng thái và mốc thời gian

Một bản ghi khởi tạo hữu ích có thể chứa:

| Trường | Mục đích |
|---|---|
| run/session ID | Gom các sự kiện thuộc một lần khởi chạy |
| component | Xác định thành phần |
| phase | Loading, initializing, activating, ready hoặc stopping |
| dependency | Thành phần đang chờ, nếu có |
| state | Pending, initializing, ready, failed hoặc skipped |
| started_at/duration | Tìm bước chậm hoặc chờ lâu |
| attempt | Theo dõi retry |
| error_code/cause | Giữ nguyên nhân gốc |

Không nhất thiết log mọi chi tiết ở mức debug trong môi trường phát hành. Nên bảo đảm các sự kiện quan trọng như bắt đầu, hoàn tất, lỗi và chuyển readiness có thể liên kết với cùng một run/session ID.

### 12.2. Đọc timeline

~~~text
09:00:00.000 startup requested
09:00:00.010 configuration READY
09:00:00.015 logger INITIALIZING
09:00:00.020 logger waits for notification-service
09:00:00.021 notification-service INITIALIZING
09:00:00.022 notification-service waits for configuration
09:00:05.000 startup deadline exceeded
~~~

Timeline này gợi ý chu trình **configuration → logger → notification-service → configuration** hoặc một phụ thuộc trạng thái tương đương. Nhưng cần kiểm tra chiều cạnh chính xác và xác nhận “waits for” nghĩa là chờ hoàn tất khởi tạo, không chỉ đăng ký tham chiếu.

### 12.3. Phân biệt khởi tạo chậm với deadlock

| Dấu hiệu | Khởi tạo chậm | Deadlock/vòng chờ |
|---|---|---|
| Trạng thái | Có bước đang tiến triển | Các bước đứng yên ở trạng thái chờ |
| Log | Có sự kiện hoàn tất hoặc retry tiến triển | Lặp lại trạng thái chờ, không có chuyển tiếp |
| CPU | Có thể đang dùng CPU hoặc chờ I/O | Có thể thấp, nhưng không phải tiêu chí duy nhất |
| Đồ thị chờ | Có đường tiến triển đến điều kiện cần | Có chu trình chờ hoặc khóa |
| Thử nghiệm | Tăng timeout có thể giúp nếu phụ thuộc thật sự chậm | Tăng timeout thường chỉ kéo dài thời gian thất bại |

Không kết luận deadlock chỉ vì một bước mất nhiều thời gian. Cần quan sát đồ thị chờ, trạng thái khóa, deadline và tiến triển thực tế.

### 12.4. Đo thời gian khởi động

~~~text
T_startup =
    T_context
  + T_load_and_link
  + T_runtime_bootstrap
  + T_application_initialization
  + T_readiness
~~~

Đây là cách phân tích theo giai đoạn; các bước có thể chạy song song nên tổng thực tế không nhất thiết bằng tổng số thời gian từng nhánh. Với khởi tạo song song, thời gian của một giai đoạn thường bị chi phối bởi nhánh bắt buộc chậm nhất và chi phí đồng bộ.

Hãy đo:

- Thời gian từ yêu cầu launch đến runtime entry.
- Thời gian bootstrap.
- Thời gian từng thành phần khởi tạo.
- Thời gian chờ phụ thuộc và số lần retry.
- Thời gian từ application entry đến readiness.
- Số tài nguyên được tạo và còn tồn tại sau khởi động.

## 13. Tình huống thực tế: vòng phụ thuộc giữa log và cấu hình

Một dịch vụ cần ghi log trong lúc khởi động. Logger đọc cấu hình đầu ra từ Configuration Service. Khi Configuration Service gặp lỗi, nó cũng gọi logger để ghi nguyên nhân.

~~~mermaid
flowchart TD
    A["Khởi tạo Logger"] --> B["Chờ Configuration Service"]
    B --> C["Khởi tạo Configuration Service"]
    C --> D["Gặp lỗi cấu hình"]
    D --> E["Gọi Logger để ghi lỗi"]
    E --> A
~~~

### Cách phân tích

1. **Xác định thời điểm:** lỗi xuất hiện trong startup, trước application entry.
2. **Ghi quan hệ:** logger cần cấu hình; cấu hình cần logger để báo lỗi.
3. **Phân biệt nhu cầu:** Configuration Service cần khả năng ghi thông tin lỗi, nhưng có thể không cần logger đầy đủ với output/format đã cấu hình.
4. **Tách trách nhiệm:** tạo một kênh chẩn đoán bootstrap tối thiểu không phụ thuộc Configuration Service, hoặc cho logger dùng cấu hình mặc định an toàn ở giai đoạn đầu.
5. **Kích hoạt theo pha:** sau khi cấu hình hợp lệ, chuyển logger sang cấu hình hoàn chỉnh.
6. **Kiểm tra lỗi:** cố tình cung cấp cấu hình sai để xác nhận lỗi gốc vẫn được ghi nhận mà không tạo vòng gọi.

### Một thiết kế sau khi tách pha

~~~mermaid
flowchart TD
    A["Bootstrap diagnostic: đầu ra tối thiểu"] --> B["Đọc và xác thực cấu hình"]
    B --> C{"Cấu hình hợp lệ?"}
    C -->|Không| D["Ghi lỗi bằng kênh bootstrap và dừng"]
    C -->|Có| E["Hoàn thiện logger theo cấu hình"]
    E --> F["Khởi tạo dịch vụ còn lại"]
    F --> G["Application entry"]
~~~

Kênh bootstrap có thể chỉ ghi thông tin tối thiểu ra stderr, console, buffer bộ nhớ hoặc một cơ chế nền khác tùy môi trường. Nó không cần thay thế logger đầy đủ; mục tiêu là phá phụ thuộc vòng và bảo đảm lỗi sớm vẫn có thể quan sát.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Chỉ cần sắp xếp theo tên module là đủ.” | Thứ tự phải dựa trên quan hệ cần thiết, không dựa vào thứ tự từ điển hay thứ tự file. |
| “Có phụ thuộc vòng thì chương trình chắc chắn không thể chạy.” | Một số vòng tham chiếu có thể an toàn nếu không cần gọi qua lại trong lúc khởi tạo; cần xét ngữ nghĩa và thời điểm. |
| “Lazy initialization giải quyết mọi cycle.” | Lazy chỉ trì hoãn thời điểm tạo; vòng vẫn xuất hiện nếu thành phần được gọi trước khi phụ thuộc sẵn sàng. |
| “Khởi tạo song song luôn giảm thời gian.” | Tranh chấp tài nguyên, đồng bộ và khóa có thể khiến tổng thời gian tăng hoặc gây deadlock. |
| “Nếu runtime bootstrap xong thì app entry đã chạy.” | Còn có thể phải khởi tạo dịch vụ ứng dụng và hoàn tất handoff. |
| “Tiến trình tồn tại nghĩa là ứng dụng ready.” | Tiến trình có thể đang nạp, chờ phụ thuộc hoặc thất bại ở application initialization. |
| “Retry là cách xử lý chung cho lỗi khởi động.” | Cần phân biệt lỗi tạm thời, lỗi cấu hình, lỗi quyền và lỗi thiết kế. |
| “Cleanup có thể hoàn tác mọi thứ.” | Tác dụng phụ bên ngoài có thể cần compensation hoặc cơ chế phục hồi riêng. |
| “Đồ thị tĩnh bắt được mọi deadlock.” | Phụ thuộc động và wait-for cycle cần quan sát trong lúc chạy. |
| “Thông báo lỗi cuối cùng là nguyên nhân gốc.” | Lỗi cuối có thể chỉ là hệ quả của phụ thuộc thất bại trước đó. |

## 15. Bài tập vận dụng

### Bài 1 — Tìm thứ tự khởi tạo

Một ứng dụng có các thành phần:

- A: cấu hình.
- B: logger, cần A.
- C: kết nối dữ liệu, cần A.
- D: bộ xử lý nghiệp vụ, cần B và C.
- E: HTTP listener, cần D.
- F: cache tùy chọn, cần A nhưng không bắt buộc cho readiness.

Hãy:

1. Vẽ đồ thị phụ thuộc với chiều A → B nghĩa là B cần A.
2. Đưa ra một topological order cho các thành phần bắt buộc.
3. Xác định thành phần nào có thể khởi tạo song song.
4. Mô tả readiness khi F thất bại.

**Đáp án định hướng:** Một thứ tự là A → (B và C) → D → E. F có thể chạy song song với B/C hoặc được trì hoãn; nếu F thực sự tùy chọn, thất bại của F không nhất thiết chặn readiness, nhưng ứng dụng cần công bố chức năng cache đang suy giảm.

### Bài 2 — Phát hiện phụ thuộc vòng

Cho quan hệ:

~~~text
A cần B
B cần C
C cần A
D cần A
~~~

1. Viết chu trình.
2. Thành phần nào nằm ngoài chu trình nhưng vẫn bị ảnh hưởng?
3. Vì sao chỉ bỏ cạnh C → A có thể chưa phải giải pháp kiến trúc tốt?
4. Đề xuất cách tách một năng lực chung hoặc chuyển quan hệ sang sự kiện.

**Đáp án định hướng:** Chu trình A → B → C → A; D phụ thuộc A nên không thể hoàn tất nếu A không sẵn sàng. Bỏ một cạnh có thể phá chu trình về mặt đồ thị nhưng vẫn cần xác minh chức năng có còn đúng và quan hệ đó có được thay bằng hợp đồng rõ ràng hay không.

### Bài 3 — Phân biệt cycle và deadlock

Hai thành phần A và B không tham chiếu trực tiếp nhau trong đồ thị module. Trong lúc khởi tạo song song, A giữ khóa L1 rồi chờ L2; B giữ L2 rồi chờ L1.

- Đây có phải module dependency cycle không?
- Đây là loại chu trình nào?
- Hãy đề xuất hai cách giảm nguy cơ.

**Đáp án định hướng:** Không nhất thiết có module dependency cycle; đây là wait-for cycle/deadlock. Có thể thống nhất thứ tự lấy khóa, thu hẹp phạm vi khóa hoặc không giữ khóa khi chờ thao tác bên ngoài.

### Bài 4 — Phân loại lỗi trước application entry

Một dịch vụ có log:

~~~text
loader: image loaded
runtime: bootstrap complete
startup: configuration validated
startup: data service connection pending
startup: timeout waiting for data service
startup: application entry not invoked
~~~

Hãy xác định:

1. Những giai đoạn nào đã hoàn tất?
2. Giai đoạn nào thất bại?
3. Có bằng chứng nào cho thấy mã ứng dụng đã chạy không?
4. Cần kiểm tra điều kiện gì trước khi retry?

**Đáp án định hướng:** Loader, runtime bootstrap và xác thực cấu hình đã hoàn tất. Application initialization thất bại ở phụ thuộc dữ liệu. Log nói rõ entry chưa được gọi nên chưa có bằng chứng logic ứng dụng bắt đầu. Cần kiểm tra endpoint, quyền, trạng thái dịch vụ, deadline và tính tạm thời của lỗi.

### Bài 5 — Thiết kế chính sách retry và rollback

Một startup coordinator khởi tạo A, B, C theo thứ tự; A và B tạo tài nguyên bên ngoài, C thất bại do cấu hình sai. Hãy mô tả:

- Có nên retry C không? Vì sao?
- B và A nên được cleanup theo thứ tự nào?
- Nếu B không thể hoàn tác một thông điệp đã gửi ra ngoài, cần cơ chế gì?
- Hệ thống nên báo trạng thái readiness ra sao?

**Đáp án định hướng:** Sai cấu hình thường không nên retry vô hạn; cần sửa cấu hình. Nếu B phụ thuộc A, đóng B trước A. Tác dụng phụ đã phát ra có thể cần compensation/idempotency thay vì rollback tuyệt đối. Readiness phải false hoặc startup failed cho đến khi điều kiện bắt buộc được đáp ứng.

## 16. Checklist thiết kế và điều tra khởi tạo

Khi thiết kế hoặc vận hành một runtime/phần mềm, hãy kiểm tra:

1. **Đã liệt kê thành phần và phụ thuộc chưa?** Phân biệt phụ thuộc lúc khởi tạo, lúc chạy và tùy chọn.
2. **Đồ thị có chu trình không?** Có thứ tự topological hợp lệ không?
3. **Có phụ thuộc động không?** Khi nào đồ thị được chốt, ai chịu trách nhiệm kiểm tra?
4. **Thành phần có trạng thái vòng đời rõ ràng không?** INITIALIZING có khác READY không?
5. **Có công bố trạng thái một phần không?** Ai được phép truy cập khi khởi tạo chưa hoàn tất?
6. **Khởi tạo song song có an toàn không?** Khóa, tài nguyên dùng chung, barrier và lỗi tổng hợp đã được xác định chưa?
7. **Eager/lazy có đúng với SLA không?** Lỗi có bị chuyển sang yêu cầu đầu tiên ngoài dự kiến không?
8. **Retry có giới hạn không?** Loại lỗi, backoff, deadline và điều kiện hủy có rõ không?
9. **Rollback/cleanup có thứ tự không?** Tác dụng phụ không thể hoàn tác được xử lý thế nào?
10. **Application entry chỉ được gọi khi nào?** Hợp đồng handoff và readiness có thể kiểm chứng không?
11. **Có đủ dấu vết để điều tra không?** Run ID, component, dependency, phase, thời gian và nguyên nhân gốc có được ghi nhận?
12. **Đã thử nghiệm các đường thất bại chưa?** Sai cấu hình, thiếu phụ thuộc, timeout, cycle và shutdown giữa chừng?

Thứ tự khởi tạo hợp lệ bắt đầu từ việc mô tả đúng **ai cần ai và cần vào lúc nào**. Phụ thuộc vòng thường là dấu hiệu các thành phần đang gánh trách nhiệm hoặc thời điểm khởi tạo không phù hợp. Khi đồ thị, trạng thái vòng đời, hợp đồng handoff và cách truyền lỗi được làm rõ, runtime có thể khởi động có kiểm soát và chỉ chuyển quyền cho mã ứng dụng khi các điều kiện cần thiết đã thực sự sẵn sàng.
