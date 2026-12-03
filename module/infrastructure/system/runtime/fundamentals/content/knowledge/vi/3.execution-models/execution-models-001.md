# Thực thi mã máy trực tiếp và vai trò của bộ xử lý

Khi mở một ứng dụng, chạy một chương trình dòng lệnh hay khởi động một dịch vụ, cuối cùng các phép tính và thao tác điều khiển đều phải được thực hiện bằng phần cứng. Trong các hệ thống dùng CPU thông dụng, một cơ chế nền tảng là **bộ xử lý thực thi trực tiếp các chỉ thị mã máy mà kiến trúc của nó hỗ trợ**. Hiểu cơ chế này giúp giải thích vì sao một tệp chạy được trên máy này nhưng không chạy được trên máy khác, điều gì xảy ra khi chương trình đọc bộ nhớ, tại sao CPU cần hệ điều hành hỗ trợ và vì sao tốc độ thực thi không chỉ phụ thuộc vào số lượng chỉ thị.

Bài học thuộc chương **Mô hình thực thi** của **RUNTIME_FUNDAMENTALS**, với mục tiêu tìm hiểu runtime của chương trình và phần mềm nói chung, **không phụ thuộc vào một ngôn ngữ lập trình cụ thể**. “Thực thi trực tiếp” ở đây chỉ việc CPU thực hiện các chỉ thị máy thuộc tập lệnh được nó hỗ trợ; khái niệm này không có nghĩa chương trình luôn hoạt động mà không cần bộ nạp, hệ điều hành, thư viện hoặc cơ chế quản lý lúc chạy.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mã máy, tập lệnh máy (ISA), bộ xử lý và ý nghĩa của thực thi mã máy trực tiếp.
2. Mô tả đường đi điển hình từ chương trình đã được chuyển thành mã máy đến khi CPU bắt đầu thực thi.
3. Diễn giải vai trò của thanh ghi, bộ đếm lệnh, bộ nhớ, các khối xử lý và các bước lấy lệnh – giải mã – thực hiện.
4. Phân biệt công việc của CPU với trách nhiệm của hệ điều hành, bộ nạp, thư viện và runtime hỗ trợ.
5. Nhận diện tác động của kiến trúc CPU, điều phối tác vụ, ngắt, bộ nhớ ảo và đặc tính phần cứng đến hành vi quan sát được.
6. So sánh thực thi mã máy trực tiếp với thông dịch, máy ảo thực thi mã trung gian, dịch lúc chạy và mô phỏng kiến trúc khác.

## 1. Mã máy và ý nghĩa của thực thi trực tiếp

### 1.1. CPU thực thi chỉ thị máy, không tự hiểu mã nguồn tùy ý

**Mã máy** (*machine code*) là các chuỗi bit biểu diễn những **chỉ thị** (*instructions*) theo quy ước của một **kiến trúc tập lệnh** (*instruction set architecture – ISA*). Ví dụ về nhóm thao tác mà một ISA có thể cung cấp:

- Đưa dữ liệu vào hoặc ra khỏi các thanh ghi, đọc hoặc ghi bộ nhớ.
- Cộng, trừ, so sánh, thực hiện phép toán logic hoặc các phép toán số học đặc thù.
- Chuyển hướng thực thi bằng rẽ nhánh, gọi hàm hoặc quay về.
- Phối hợp truy cập bộ nhớ giữa các luồng thực thi bằng chỉ thị nguyên tử hoặc đồng bộ phù hợp.
- Yêu cầu thao tác đặc quyền hay chuyển quyền điều khiển qua cơ chế được kiến trúc hỗ trợ.

Một đoạn mã nguồn, bất kể viết bằng ngôn ngữ nào, **không mặc nhiên** là thứ CPU có thể lấy và thi hành. Trước khi CPU thực hiện công việc đó, hành vi của chương trình phải được biểu diễn bằng chỉ thị máy phù hợp. Quá trình này có nhiều cách: biên dịch trước lúc chạy, sinh mã lúc chạy hoặc dùng một chương trình thông dịch đã được xây dựng từ mã máy. Cách nào được chọn là đặc tính của mô hình thực thi và nền tảng, không phải quy luật cố định của mọi ngôn ngữ.

### 1.2. “Trực tiếp” là trực tiếp ở ranh giới nào?

Trong ngữ cảnh này, **thực thi mã máy trực tiếp** (*native/direct machine-code execution*) nghĩa là CPU đọc và thực hiện các chỉ thị thuộc ISA mà CPU đang cung cấp, thay vì cần một bộ mô phỏng để diễn giải từng chỉ thị của một ISA không được hỗ trợ.

Điều đó **không** có nghĩa:

- Mã máy tự xuất hiện trong bộ nhớ mà không có bước chuẩn bị hoặc nạp.
- CPU thực hiện tất cả chỉ thị trong đúng một chu kỳ đồng hồ.
- Mọi thao tác của chương trình đều được phép truy cập phần cứng không giới hạn.
- Chương trình không dùng hệ điều hành, thư viện, bộ cấp phát bộ nhớ hay runtime của nền tảng.
- Phần cứng luôn có một đường xử lý đơn giản, theo tuần tự từng chỉ thị, ở bên trong.

Ví dụ: một dịch vụ đã được biên dịch thành mã máy tương thích với CPU có thể chạy dưới quyền quản lý của hệ điều hành. CPU trực tiếp thi hành mã máy của dịch vụ khi dịch vụ được cấp thời gian xử lý, nhưng quyền truy cập tệp hoặc mạng vẫn thường đi qua các giao diện và cơ chế của hệ điều hành.

### 1.3. ISA là hợp đồng giữa phần mềm và bộ xử lý

ISA mô tả những gì phần mềm ở mức mã máy được phép trông đợi: tập chỉ thị, thanh ghi nhìn thấy bởi phần mềm, quy tắc truy cập bộ nhớ và rẽ nhánh, các loại ngoại lệ, cùng những đặc tính kiến trúc liên quan. Hai CPU có thiết kế vật lý rất khác nhau vẫn có thể chạy cùng một chương trình mã máy nếu đều triển khai tập con ISA và các tính năng mà chương trình thực sự yêu cầu, đồng thời đáp ứng các điều kiện phần mềm khác.

**Ví dụ kiến trúc:** x86-64 và AArch64 đều là những ISA được dùng rộng rãi; mã máy tạo cho kiến trúc này thường không thể đem trực tiếp cho CPU chỉ hỗ trợ kiến trúc kia để thực thi. Ngay trong cùng một họ ISA, một chương trình dùng phần mở rộng chỉ thị mà CPU đích không hỗ trợ vẫn có thể gặp lỗi.

| Khái niệm | Mô tả | Vì sao cần phân biệt? |
| --- | --- | --- |
| Mã nguồn | Biểu diễn chương trình ở dạng con người hoặc công cụ phát triển làm việc với. | CPU thường không trực tiếp thực thi biểu diễn này. |
| Mã máy | Các byte mã hóa chỉ thị theo ISA. | Là dạng CPU có thể thực thi khi được nạp và cấp ngữ cảnh phù hợp. |
| ISA | Quy tắc mà chỉ thị máy và trạng thái kiến trúc tuân theo. | Quyết định khả năng tương thích về chỉ thị. |
| Vi kiến trúc (*microarchitecture*) | Cách một thiết kế CPU hiện thực ISA bằng pipeline, cache, các đơn vị thực thi, v.v. | Ảnh hưởng hiệu năng và hành vi vật lý, dù cùng ISA. |
| ABI (*application binary interface*) | Quy ước nhị phân của môi trường phần mềm: cách gọi hàm, truyền tham số, bố trí dữ liệu, liên kết, giao tiếp hệ thống, v.v. | Cùng ISA chưa chắc chạy được cùng tệp thực thi trong mọi môi trường. |
| Định dạng tệp thực thi | Cách lưu mã, dữ liệu và thông tin cần nạp/liên kết. | Bộ nạp phải hiểu cách bố trí tệp trước khi khởi chạy. |

**Kết luận ở ranh giới tương thích:** ISA phù hợp là điều kiện quan trọng, nhưng chưa đủ. Hệ điều hành, ABI, định dạng tệp, thư viện phụ thuộc và các tính năng CPU phải phù hợp với chương trình.

## 2. Từ tệp chương trình đến chỉ thị đang chạy trên CPU

### 2.1. Các bước điển hình

Với một chương trình thực thi dưới hệ điều hành thông dụng, có thể hình dung luồng như sau:

```mermaid
flowchart TD
    A["Biểu diễn chương trình"] --> B["Tạo mã máy phù hợp với ISA"]
    B --> C["Đóng gói mã, dữ liệu và metadata nhị phân"]
    C --> D["Hệ điều hành / bộ nạp kiểm tra và ánh xạ chương trình"]
    D --> E["Thiết lập ngữ cảnh chạy: bộ nhớ, ngăn xếp, điểm vào, tài nguyên"]
    E --> F["Bộ điều phối cho luồng cơ hội chạy trên CPU"]
    F --> G["CPU lấy, giải mã và thực hiện chỉ thị máy"]
    G --> H{"Tiếp tục?"}
    H -->|"Có"| G
    H -->|"Dừng, thoát, bị ngắt"| I["Chuyển điều khiển hoặc kết thúc theo cơ chế hệ thống"]
```

Đây là **một mô hình tham chiếu**, không phải đường đi bắt buộc của mọi thiết bị. Trong hệ thống nhúng chạy trực tiếp trên phần cứng (*bare metal*), firmware có thể thiết lập bộ nhớ và chuyển điều khiển tới mã máy mà không có hệ điều hành đa nhiệm. Một chương trình cũng có thể nhận mã máy mới được sinh ra ngay trong lúc đang chạy, chẳng hạn bởi bộ biên dịch *just-in-time* (JIT).

### 2.2. Tại sao cần bộ nạp?

Một tệp chứa mã máy không nhất thiết được tổ chức như bộ nhớ mà CPU cần. Trước khi chạy, bộ nạp (*loader*) hoặc thành phần tương đương thường phải:

1. Xác định định dạng và các yêu cầu của chương trình.
2. Đưa hoặc ánh xạ phần mã và dữ liệu vào những vùng bộ nhớ thích hợp.
3. Thiết lập quyền truy cập vùng nhớ (ví dụ vùng mã có quyền thực thi, vùng dữ liệu có quyền ghi nếu phù hợp).
4. Chuẩn bị ngữ cảnh ban đầu như điểm bắt đầu thực thi, ngăn xếp, đối số hoặc môi trường.
5. Phối hợp nạp hoặc liên kết các thành phần phụ thuộc theo mô hình triển khai.
6. Chuyển điều khiển tới điểm vào được chỉ định khi điều kiện khởi tạo cho phép.

Các định dạng như **ELF**, **PE** hoặc **Mach-O** là ví dụ về cách đóng gói nhị phân trong một số hệ sinh thái. Chúng không phải là ISA. Hai tệp có chỉ thị thuộc cùng ISA vẫn có thể dùng định dạng và ABI khác nhau, từ đó đòi hỏi bộ nạp và môi trường khác nhau.

Trong nhiều hệ điều hành, các trang chứa mã có thể được **ánh xạ** từ tệp và chỉ nạp dữ liệu vật lý khi thực sự được truy cập. Vì vậy, “nạp chương trình” không nhất thiết đồng nghĩa sao chép toàn bộ tệp vào RAM ngay từ đầu.

### 2.3. Chuỗi thực thi và các lớp tham gia

```text
Lệnh khởi chạy / sự kiện bắt đầu
        |
        v
Bộ nạp và cơ chế tạo ngữ cảnh thực thi
        |
        v
Mã máy + dữ liệu được ánh xạ trong không gian địa chỉ
        |
        v
Hệ thống cấp thời gian CPU cho luồng đang sẵn sàng
        |
        v
CPU trực tiếp thực hiện các chỉ thị máy của luồng
        |
        +--> Chỉ thị tính toán / thao tác bộ nhớ được phép
        |
        +--> Yêu cầu dịch vụ hệ thống hoặc ngoại lệ
                    |
                    v
              Xử lý qua cơ chế đặc quyền / hệ điều hành
```

Ở sơ đồ này, CPU chịu trách nhiệm thực thi chỉ thị máy tại thời điểm được giao, còn các thành phần khác thiết lập và quản lý điều kiện để việc thực thi an toàn, có ý nghĩa và liên kết được với tài nguyên của hệ thống.

## 3. Bộ xử lý gồm những gì xét từ góc nhìn chương trình?

### 3.1. Thanh ghi và trạng thái kiến trúc

**Thanh ghi** (*register*) là các vị trí lưu trạng thái nhanh và trực tiếp được dùng bởi chỉ thị. Tùy ISA, các thanh ghi nhìn thấy bởi phần mềm có thể gồm:

- **Thanh ghi đa dụng:** giữ số, địa chỉ, giá trị trung gian hoặc đối số.
- **Con trỏ lệnh / bộ đếm chương trình** (*instruction pointer/program counter – IP/PC*): biểu thị vị trí lệnh hiện tại hoặc vị trí tiếp theo theo quy ước kiến trúc.
- **Con trỏ ngăn xếp** (*stack pointer – SP*): thường dùng để quản lý vùng ngăn xếp của luồng.
- **Thanh ghi trạng thái:** ghi nhận hoặc điều khiển các trạng thái kiến trúc, trong đó có thể có các cờ ảnh hưởng rẽ nhánh.
- **Thanh ghi đặc biệt:** phục vụ bảo vệ bộ nhớ, điều khiển ngoại lệ hoặc chế độ đặc quyền, thường có hạn chế truy cập.

Tập và tên thanh ghi cụ thể khác nhau giữa các ISA. Không phải mọi kiến trúc đều có một bộ cờ trạng thái giống nhau, và không phải mọi phép tính đều đọc hoặc ghi cờ.

### 3.2. Các khối thực thi và đường dữ liệu

Ở mức khái quát, CPU có cơ chế lấy và giải mã lệnh, các đơn vị tính toán số nguyên, logic, dấu phẩy động hoặc vector tùy thiết kế, các đường đọc/ghi dữ liệu, bộ nhớ đệm và các cơ chế điều khiển luồng lệnh. Bộ quản lý bộ nhớ (*MMU*), khi có, hỗ trợ dịch địa chỉ và kiểm soát quyền theo cấu hình hệ thống.

Không có một sơ đồ phần cứng cố định cho mọi CPU. Một số CPU rất đơn giản; một số khác có nhiều bộ giải mã, bộ thực thi, khả năng dự đoán nhánh, thực thi ngoài thứ tự và nhiều cấp cache. Điểm chung ở bài học này là: **phần mềm thấy mô hình ISA**, còn vi kiến trúc quyết định cách phần cứng thực hiện mô hình đó.

| Thành phần khái niệm | Vai trò chính | Điều không nên suy ra |
| --- | --- | --- |
| PC/IP | Đánh dấu luồng chỉ thị đang được thực thi. | Không luôn tăng một lượng cố định sau mỗi chỉ thị. |
| Thanh ghi | Giữ toán hạng và trạng thái gần đơn vị tính toán. | Không thay thế hoàn toàn bộ nhớ chính. |
| Đơn vị số học/logic | Thực hiện các phép toán theo chỉ thị. | Mọi phép toán có độ trễ bằng nhau. |
| Cơ chế đọc/ghi bộ nhớ | Đưa dữ liệu giữa trạng thái CPU và hệ thống bộ nhớ. | Mỗi lần đọc/ghi đều đến RAM vật lý. |
| Cache | Giảm chi phí truy cập dữ liệu/lệnh thường dùng. | Luôn có sẵn dữ liệu cần thiết. |
| MMU và TLB, nếu có | Dịch địa chỉ và tăng tốc truy vấn ánh xạ địa chỉ. | Chương trình người dùng được truy cập tùy ý mọi địa chỉ vật lý. |
| Bộ điều khiển / pipeline | Tổ chức việc thực hiện chỉ thị. | Mỗi lệnh chỉ mất một chu kỳ hoặc chạy hoàn toàn tuần tự bên trong. |

### 3.3. Mô hình lấy lệnh – giải mã – thực hiện

Để hiểu nguyên lý, có thể dùng một vòng lặp trừu tượng:

```text
while còn chỉ thị hợp lệ để thực hiện:
    instruction = fetch(instruction_address)
    operation = decode(instruction)
    effects = execute(operation, registers, memory)
    update_architectural_state(effects)
    select_next_instruction_address()
```

Đó là **mô hình giảng dạy**, không phải mã giả mô tả chính xác đường đi điện tử của tất cả bộ xử lý. Ở CPU hiện đại, nhiều lệnh có thể được lấy trước, giải mã, đưa vào hàng đợi và thực thi chồng lấp; một số được thực hiện ngoài thứ tự. CPU vẫn cần cung cấp những hiệu ứng kiến trúc tuân thủ quy tắc ISA và mô hình bộ nhớ của nó. Việc suy đoán hoặc thực thi sớm không có nghĩa mọi hiệu ứng đều được phép xuất hiện như thể chương trình đã đi vào nhánh sai.

### 3.4. Một ví dụ nhỏ bằng giả hợp ngữ

Giả sử muốn tính tổng của hai số nằm trong bộ nhớ và ghi kết quả vào vị trí thứ ba. Ta mô tả bằng **giả lệnh** để minh họa, không khẳng định đây là cú pháp chính xác của bất kỳ ISA nào:

```asm
LOAD  R1, [A]      ; R1 <- gia tri tai dia chi A
LOAD  R2, [B]      ; R2 <- gia tri tai dia chi B
ADD   R3, R1, R2   ; R3 <- R1 + R2
STORE [C], R3      ; ghi ket qua den dia chi C
```

Ở mức khái niệm, CPU dùng bộ đếm lệnh để xác định chỉ thị kế tiếp, giải mã thao tác, đọc dữ liệu, tính toán, cập nhật thanh ghi và ghi lại kết quả. Nhưng kết quả “đúng” còn đòi hỏi địa chỉ `A`, `B`, `C` hợp lệ, dữ liệu có biểu diễn phù hợp, vùng nhớ có quyền truy cập và quy tắc xử lý tràn số được xác định.

Một CPU có thể thực hiện nhiều vi thao tác để hoàn thành một chỉ thị, trong khi một CPU khác có thể thực hiện các công đoạn theo cách khác. **Ý nghĩa kiến trúc của phép tính** cần tương thích với ISA; **cách tổ chức mạch** và thời gian thực hiện có thể khác.

## 4. CPU thay đổi luồng điều khiển như thế nào?

Các chương trình hữu ích không chỉ thực hiện chuỗi phép tính thẳng. Chúng có điều kiện, vòng lặp, lời gọi thành phần khác và các tình huống bất thường.

### 4.1. Rẽ nhánh và lời gọi

Chỉ thị rẽ nhánh có thể làm thay đổi vị trí chỉ thị tiếp theo. Một nhánh có điều kiện sử dụng kết quả so sánh hoặc trạng thái theo ISA. Lời gọi hàm có thể lưu thông tin để sau đó quay lại điểm gọi; cách lưu địa chỉ quay về và cách dùng ngăn xếp, thanh ghi được quy định bởi kiến trúc và quy ước gọi hàm.

```text
Đọc điều kiện
      |
      v
  Điều kiện đúng? --- có ---> Nhánh A
      |
     không
      |
      v
    Nhánh B
      |
      v
  Tiếp tục chương trình
```

Trong một chương trình mã máy, các nhánh này thường tương ứng với việc thay đổi PC/IP; CPU không cần hiểu các khái niệm cấp cao như “vòng lặp nghiệp vụ”, “giao diện” hoặc “báo cáo”.

### 4.2. Ngắt và ngoại lệ

Trong khi mã máy chạy, quyền điều khiển có thể được chuyển sang một trình xử lý do sự kiện hoặc tình huống đặc biệt:

- **Ngắt** (*interrupt*) thường đến từ sự kiện bên ngoài luồng chỉ thị đang chạy, chẳng hạn bộ định thời hoặc thiết bị phát tín hiệu; cách phân loại tùy kiến trúc.
- **Ngoại lệ đồng bộ** (*synchronous exception*) có thể phát sinh từ chính chỉ thị, chẳng hạn truy cập bộ nhớ không hợp lệ hoặc chỉ thị không được hỗ trợ.
- **Chuyển điều khiển có chủ ý** (*trap/system-call instruction*) có thể được chương trình sử dụng để yêu cầu dịch vụ đặc quyền theo giao diện của hệ thống.

Thông thường, cơ chế phần cứng và hệ thống phối hợp bảo lưu trạng thái cần thiết, chọn mã xử lý tương ứng và sau đó có thể quay lại chỉ thị đang chạy, tiếp tục từ vị trí thích hợp hoặc chấm dứt tác vụ. Không phải mọi ngoại lệ đều có thể phục hồi; điều này phụ thuộc nguyên nhân và chính sách xử lý.

**Ví dụ:** chương trình tham chiếu một trang địa chỉ ảo chưa được ánh xạ vào RAM. Một lỗi trang (*page fault*) có thể khiến hệ điều hành đưa trang cần thiết vào bộ nhớ rồi cho phép chương trình tiếp tục. Nhưng nếu địa chỉ không hợp lệ hoặc quyền truy cập không đáp ứng, chương trình có thể nhận lỗi và bị dừng. Vì vậy “page fault” không phải lúc nào cũng đồng nghĩa chương trình có lỗi logic, và cũng không phải lúc nào có thể khôi phục.

### 4.3. Chế độ đặc quyền

Nhiều nền tảng phân biệt các mức đặc quyền. Chương trình ứng dụng thông thường chạy với những quyền bị giới hạn; mã hệ điều hành có thể chạy trong chế độ đặc quyền để cấu hình ánh xạ bộ nhớ, điều khiển thiết bị và quản lý tiến trình.

Một chương trình người dùng **không thể tùy ý thực hiện mọi chỉ thị đặc quyền** hoặc truy cập mọi thanh ghi điều khiển. Nó yêu cầu những dịch vụ được phép thông qua giao diện hệ thống, sau đó phần mềm đặc quyền quyết định có thực hiện thao tác hay không.

Việc phân quyền là thuộc tính của kiến trúc và cách hệ thống được cấu hình. Trên các hệ thống nhỏ không có phân tách quyền, mã chương trình có thể được thực thi trực tiếp với khả năng truy cập phần cứng rộng hơn. Không nên áp dụng mặc định mô hình hệ điều hành máy tính để bàn cho mọi thiết bị.

## 5. CPU, hệ điều hành và môi trường runtime phối hợp ra sao?

### 5.1. Phân chia trách nhiệm

| Tác nhân | Trách nhiệm điển hình | Ví dụ |
| --- | --- | --- |
| CPU | Thi hành chỉ thị máy, cập nhật trạng thái kiến trúc, xử lý cơ chế ngắt/ngoại lệ, áp dụng kiểm tra phần cứng. | Cộng hai thanh ghi, thực hiện nhánh, phát hiện truy cập bộ nhớ vi phạm quy tắc. |
| Hệ điều hành | Tạo và quản lý tiến trình/luồng, cấp phát tài nguyên, cung cấp dịch vụ và cơ chế bảo vệ. | Lập lịch, ánh xạ bộ nhớ, quản lý tệp, cung cấp giao diện mạng. |
| Bộ nạp / bộ liên kết động | Chuẩn bị mã, dữ liệu, thư viện và điểm bắt đầu cho chương trình. | Ánh xạ phân đoạn, xử lý thông tin liên kết cần thiết. |
| Runtime hỗ trợ / thư viện | Cung cấp các cơ chế khi chạy tùy nền tảng và kiểu ứng dụng. | Cấp phát vùng nhớ, quản lý tác vụ, xử lý lỗi, dịch vụ I/O trừu tượng. |
| Thiết bị và dịch vụ ngoài | Đưa dữ liệu, lưu trữ, giao tiếp và thực hiện thao tác ngoài CPU. | Ổ lưu trữ, mạng, màn hình, dịch vụ từ xa. |

Sự phân chia này chỉ mô tả những vai trò thường thấy. Một cơ chế runtime có thể được tích hợp trong hệ điều hành, thư viện, firmware hoặc trong chính chương trình. Tùy môi trường, một số vai trò có thể không tồn tại thành thành phần riêng.

### 5.2. Ví dụ: đọc một tệp

Giả sử chương trình muốn đọc dữ liệu từ tệp trên hệ điều hành đa nhiệm:

1. CPU thực thi mã máy của ứng dụng và của thư viện mà nó gọi.
2. Mã ứng dụng hoặc thư viện yêu cầu dịch vụ đọc tệp qua giao diện hệ thống phù hợp.
3. Hệ điều hành kiểm tra quyền, xử lý dữ liệu đệm và phối hợp với hệ thống tệp hoặc thiết bị khi cần.
4. CPU thực thi mã xử lý của hệ điều hành; dữ liệu có thể được dịch chuyển nhờ CPU và/hoặc bộ điều khiển thiết bị tùy thiết kế.
5. Ứng dụng nhận dữ liệu, số byte đọc được hoặc dấu hiệu lỗi; CPU tiếp tục thực thi chỉ thị của ứng dụng khi được điều phối.

**Điểm then chốt:** CPU thực thi chỉ thị máy của cả ứng dụng và mã hệ thống trong phạm vi được phép. Tuy nhiên, chỉ thị “cộng hai số” và yêu cầu “mở một tệp” thuộc những tầng trách nhiệm khác nhau. Không có một chỉ thị máy phổ quát “mở tệp” hoạt động giống hệt trên mọi hệ điều hành.

### 5.3. Nếu không có hệ điều hành thì sao?

Trong môi trường *bare metal*, firmware hoặc chương trình có thể tự thiết lập ngắt, vùng nhớ, khởi tạo thiết bị và thực thi trực tiếp trên CPU. Điều này cho thấy **mã máy trực tiếp không đòi hỏi phải có hệ điều hành**. Tuy vậy, các điều kiện cần thiết để chương trình chạy vẫn phải được cung cấp ở đâu đó, chẳng hạn từ firmware khởi động hoặc mã khởi tạo của chính chương trình.

## 6. Bộ nhớ: CPU thực thi trên trạng thái nào?

### 6.1. Bộ nhớ không đồng nhất với thanh ghi

CPU thường thao tác trực tiếp trên thanh ghi và thông qua các chỉ thị đọc/ghi để trao đổi với bộ nhớ. Thanh ghi chứa lượng trạng thái nhỏ, rất gần các đơn vị xử lý. Bộ nhớ chính chứa vùng mã, dữ liệu và ngăn xếp lớn hơn nhiều. Bộ nhớ đệm (*cache*) giúp CPU giảm thời gian chờ khi truy cập những dữ liệu có tính địa phương; đây là cơ chế phần cứng và không làm biến mất yêu cầu quản lý bộ nhớ.

Một mô hình đơn giản:

```mermaid
flowchart LR
    A["Chỉ thị đang được CPU xử lý"] <--> B["Thanh ghi"]
    A <--> C["Cache / hệ thống bộ nhớ"]
    C <--> D["Bộ nhớ chính"]
    D <--> E["Dữ liệu, mã và ngăn xếp của ngữ cảnh chạy"]
```

Sơ đồ biểu thị quan hệ chức năng; dữ liệu thực tế có thể được truyền theo nhiều tầng cache và nhiều đường phần cứng khác nhau. Một số hệ thống có thêm cấp lưu trữ, cơ chế chia sẻ cache giữa lõi hoặc bộ nhớ gắn với thiết bị.

### 6.2. Địa chỉ ảo và địa chỉ vật lý

Trong hệ thống có bộ nhớ ảo, chương trình thường thao tác với **địa chỉ ảo**. CPU và hệ điều hành phối hợp qua cơ chế dịch địa chỉ để xác định vùng vật lý tương ứng, kiểm tra quyền và xử lý trường hợp trang chưa sẵn sàng. MMU/TLB là những thành phần thường tham gia quá trình đó, nếu kiến trúc hỗ trợ.

Hai tiến trình có thể dùng cùng một giá trị địa chỉ ảo nhưng tham chiếu đến các vùng vật lý khác nhau. Vì vậy, không thể coi địa chỉ trong chương trình là quyền trực tiếp truy cập một ô RAM cố định của toàn máy.

### 6.3. Bộ nhớ có quyền truy cập

Các vùng nhớ có thể có quyền đọc, ghi hoặc thực thi khác nhau. Chương trình cố đọc, ghi hoặc thực thi ở vùng không được phép có thể gây ngoại lệ. Một số hệ thống áp dụng chính sách hạn chế trang vừa ghi được vừa thực thi được (*W^X*) và bố trí địa chỉ ngẫu nhiên (*ASLR*) để giảm rủi ro khai thác lỗi. Hiệu lực thực tế phụ thuộc hệ điều hành, phần cứng và cấu hình.

Mã máy “hợp lệ theo ISA” vẫn có thể không được phép thực thi trong ngữ cảnh hiện tại nếu truy cập vùng nhớ sai quyền, dùng chỉ thị đặc quyền hoặc vi phạm điều kiện khác của hệ thống.

## 7. Thời gian CPU, luồng, lõi và chạy đồng thời

### 7.1. Một chương trình không sở hữu CPU mãi mãi

Trong hệ điều hành đa nhiệm, một tiến trình có thể có một hoặc nhiều luồng thực thi. Hệ điều hành chọn luồng nào được chạy trên một bộ xử lý logic vào từng thời điểm, có thể cho luồng dừng chờ I/O hoặc tạm ngừng để luồng khác chạy.

**Chuyển ngữ cảnh** (*context switch*) là việc hệ thống lưu và khôi phục trạng thái cần thiết khi chuyển thực thi giữa các ngữ cảnh, như thanh ghi và thông tin quản lý tương ứng. CPU có thể cung cấp cơ chế hỗ trợ, còn chính sách điều phối thuộc về phần mềm hệ thống. Chi phí chuyển ngữ cảnh tùy kiến trúc, trạng thái cache, bộ nhớ và cách cài đặt.

### 7.2. Đa lõi và đa luồng phần cứng

- **Lõi CPU** (*core*) là một đơn vị có thể thực thi luồng chỉ thị; các lõi có thể chia sẻ một số tài nguyên.
- **Bộ xử lý logic** (*logical processor*) là một ngữ cảnh thực thi mà hệ điều hành có thể điều phối; một lõi có thể cung cấp một hoặc nhiều ngữ cảnh logic tùy tính năng phần cứng.
- **Luồng phần mềm** (*software thread*) là đơn vị thực thi được hệ điều hành hoặc runtime quản lý, thường có trạng thái thanh ghi/ngăn xếp riêng khi chạy.

Số luồng phần mềm có thể lớn hơn số bộ xử lý logic. Khi đó, luồng lần lượt nhận thời gian xử lý; điều này tạo **đồng thời** (*concurrency*) nhưng không có nghĩa tất cả luồng đều chạy **song song** (*parallelism*) tại cùng một thời điểm.

### 7.3. Bộ xử lý và thứ tự quan sát giữa các luồng

Giả sử hai luồng cùng tăng một biến đếm dùng chung. Nếu thao tác được hiện thực bằng “đọc → cộng → ghi” riêng rẽ mà không có đồng bộ phù hợp, hai luồng có thể cùng đọc giá trị cũ rồi cùng ghi giá trị mới giống nhau, khiến mất một lượt tăng:

```text
Ban đầu: counter = 10

Luồng A: đọc 10 ───── cộng thành 11 ───── ghi 11
Luồng B: ─── đọc 10 ───── cộng thành 11 ───── ghi 11

Kết quả: counter = 11, dù hai luồng đều đã thực hiện việc tăng
```

Để có kết quả đúng cần cơ chế đồng bộ hoặc phép toán nguyên tử có ngữ nghĩa phù hợp, đồng thời tuân theo mô hình bộ nhớ và quy tắc của môi trường lập trình. Việc cả hai luồng cùng chạy mã máy trực tiếp **không tự bảo đảm** kết quả cuối cùng đúng khi truy cập trạng thái chia sẻ.

Cũng cần phân biệt **thứ tự lệnh trong mã máy**, **thứ tự thao tác được CPU xử lý nội bộ** và **thứ tự các hiệu ứng mà những luồng khác có thể quan sát**. Một số ISA cho phép những dạng sắp xếp lại có giới hạn và cung cấp cơ chế đồng bộ khi cần. Không nên dùng một lần thử nghiệm làm bằng chứng rằng thứ tự quan sát luôn cố định trên mọi CPU.

## 8. Thực thi trực tiếp so với các mô hình thực thi khác

| Mô hình | Dạng chương trình được xử lý | CPU thực sự thực thi gì? | Đặc điểm cần nhớ |
| --- | --- | --- | --- |
| Mã máy tương thích chạy trực tiếp (*native*) | Chỉ thị thuộc ISA CPU hỗ trợ. | Chỉ thị máy của chương trình, cùng mã hệ thống liên quan. | Vẫn cần các điều kiện tương thích về ABI, hệ điều hành, tài nguyên. |
| Thông dịch | Biểu diễn được bộ thông dịch đọc và xử lý. | Mã máy của bộ thông dịch; bộ thông dịch thực hiện ý nghĩa của chương trình đầu vào. | Không đồng nghĩa phần cứng thực thi trực tiếp cú pháp hoặc bytecode đầu vào. |
| Máy ảo xử lý mã trung gian | Bytecode hoặc biểu diễn trung gian theo quy ước máy ảo. | Mã máy của máy ảo và mã máy được sinh ra, nếu có. | Có thể kiểm tra, thông dịch hoặc biên dịch mã trung gian tùy hệ thống. |
| Biên dịch lúc chạy (JIT) | Mã hoặc biểu diễn trung gian được chuyển thành mã máy trong lúc chạy. | Mã máy mới được sinh và mã của runtime. | Phần mã đã sinh cũng có thể chạy trực tiếp trên CPU tương ứng. |
| Mô phỏng kiến trúc (*emulation*) | Chỉ thị dành cho ISA khác hoặc phần cứng được mô phỏng. | Mã máy của bộ mô phỏng; có thể có dịch nhị phân. | Bổ sung khả năng chạy phần mềm khác ISA nhưng có chi phí và giới hạn riêng. |

**Điều chung của mọi trường hợp:** CPU vật lý vẫn thực thi những chỉ thị máy mà phần cứng thực tế hỗ trợ. Khác biệt nằm ở **ai chuyển biểu diễn chương trình thành những chỉ thị ấy, ở thời điểm nào và theo cơ chế nào**.

### 8.1. Máy ảo hệ thống và container không hoàn toàn giống thông dịch

Các thuật ngữ “máy ảo” có thể chỉ những kỹ thuật khác nhau:

- **Máy ảo của môi trường ngôn ngữ hoặc mã trung gian** cung cấp một tập quy tắc thực thi trừu tượng. Nó có thể thông dịch hoặc sinh mã máy cho CPU bên dưới.
- **Máy ảo hệ thống** tạo môi trường như một máy tính khách. Khi phần cứng và bộ giám sát ảo hóa cho phép, nhiều chỉ thị của hệ thống khách có thể chạy trực tiếp trên CPU vật lý, với các thao tác nhạy cảm được kiểm soát; trong trường hợp khác có thể cần mô phỏng hoặc dịch.
- **Container** chủ yếu cô lập và quản lý các tiến trình chia sẻ kernel của máy chủ theo cơ chế hệ điều hành; bản thân việc dùng container không đòi hỏi mọi chỉ thị máy của ứng dụng phải được thông dịch.

Do đó, cụm “đang chạy trong môi trường ảo” **không đủ** để kết luận CPU có đang thực thi mã máy của ứng dụng trực tiếp hay không. Cần xác định lớp ảo hóa và cơ chế thực thi cụ thể.

### 8.2. “Native” không phải lời bảo đảm về hiệu năng

Biên dịch thành mã máy tương thích tránh được một số chi phí diễn giải ở mỗi bước, nhưng tốc độ còn phụ thuộc thuật toán, chất lượng mã được tạo, kích thước và cách bố trí dữ liệu, cache, dự đoán nhánh, I/O, điều phối luồng và đặc tính CPU. Một runtime có JIT có thể dùng thông tin thu thập khi chạy để tối ưu các đoạn mã nóng; một chương trình native vẫn có thể bị nghẽn vì chờ mạng hoặc truy cập bộ nhớ.

Vì vậy không thể kết luận “native luôn nhanh hơn mọi phương án khác” nếu chưa quy định bài toán, môi trường và cách đo.

## 9. Những yếu tố khiến cùng mã máy chạy khác nhau

### 9.1. ISA giống nhau, hiệu năng có thể khác nhau

Hai CPU hỗ trợ cùng một chương trình có thể khác về số đơn vị thực thi, độ rộng pipeline, số lõi, dung lượng và cấu trúc cache, băng thông bộ nhớ hoặc xung nhịp. Chương trình sẽ có cùng các hiệu ứng mà ISA đòi hỏi trong phạm vi hành vi đã xác định, nhưng thời gian hoàn thành có thể khác đáng kể.

**Xung nhịp** không phải thước đo hiệu năng duy nhất. Một phép toán có thể hoàn thành sau nhiều chu kỳ, còn CPU khác có thể xử lý nhiều thao tác chồng lấp trong một số chu kỳ tương ứng. Chương trình chờ thiết bị có thể tiêu tốn ít thời gian CPU nhưng mất nhiều thời gian thực tế.

### 9.2. Các lớp thời gian cần phân biệt

| Chỉ số | Phản ánh | Dễ bị hiểu nhầm thành |
| --- | --- | --- |
| Thời gian thực tế (*wall-clock time*) | Khoảng thời gian từ khi bắt đầu đến khi hoàn tất theo đồng hồ đo thích hợp. | Toàn bộ khoảng thời gian ấy CPU đều bận với chương trình. |
| Thời gian CPU | Lượng thời gian CPU dành cho luồng/tiến trình theo cách hạch toán của hệ thống. | Thời gian người dùng phải chờ. |
| Mức sử dụng CPU | Tỷ lệ thời gian tài nguyên CPU được tính là đang bận trong một khoảng đo. | Bằng chứng chắc chắn ứng dụng xử lý có hiệu quả. |
| Thông lượng | Số lượng công việc hoàn thành trên một đơn vị thời gian. | Độ trễ của một yêu cầu riêng lẻ. |
| Độ trễ | Thời gian một công việc phải đợi để có kết quả. | Tổng năng lực xử lý của hệ thống. |

Trong hệ thống nhiều lõi, công cụ có thể biểu diễn thời gian CPU và mức sử dụng CPU theo quy ước khác nhau. Luôn đọc định nghĩa của công cụ đo trước khi so sánh số liệu.

### 9.3. Tác động của bộ nhớ và I/O

Một phép tính trên thanh ghi có thể khác rất xa về chi phí so với lần đọc dữ liệu không có trong cache. Thao tác mạng hoặc đĩa có thể khiến tác vụ chờ trong khi CPU chạy công việc khác. Chương trình có nhiều chỉ thị không chắc chậm hơn chương trình ít chỉ thị nếu cách truy cập bộ nhớ và kiểu công việc khác nhau.

Khi đánh giá khả năng thực thi trực tiếp, cần đo trên **khối lượng công việc và môi trường thực tế**, thay vì chỉ đếm chỉ thị hoặc chỉ so sánh tốc độ đồng hồ CPU.

## 10. Lỗi thường gặp và cách xác định lớp gây lỗi

| Hiện tượng | Nguyên nhân khả dĩ | Lớp cần kiểm tra đầu tiên |
| --- | --- | --- |
| Chương trình không được chấp nhận để khởi chạy. | Định dạng tệp không hỗ trợ, sai kiến trúc, quyền thực thi thiếu, thư viện cần thiết vắng mặt. | Bộ nạp, ISA, ABI, cấu hình hệ điều hành. |
| Chương trình gặp lỗi chỉ thị bất hợp lệ. | Dùng chỉ thị CPU không hỗ trợ, luồng điều khiển sai, tệp mã bị hỏng. | Mã máy được sinh và tính năng ISA của CPU đích. |
| Truy cập bộ nhớ gây ngoại lệ. | Địa chỉ hoặc quyền sai, ánh xạ chưa có, tình trạng trang đặc biệt. | Trạng thái bộ nhớ ảo, lệnh gây ngoại lệ, chính sách xử lý lỗi trang. |
| CPU hoạt động nhiều nhưng ít công việc hoàn tất. | Tính toán dư thừa, vòng lặp không dừng, tranh chấp, truy cập cache kém. | Thuật toán, hồ sơ thực thi và tương tác luồng. |
| Độ trễ cao dù CPU không bận. | Chờ đĩa, mạng, khóa hoặc cơ chế điều phối. | Trạng thái chờ và tài nguyên bên ngoài CPU. |
| Kết quả khác nhau giữa các lần chạy đồng thời. | Tranh chấp dữ liệu, thiếu đồng bộ, phụ thuộc thứ tự sự kiện. | Quy tắc truy cập trạng thái chia sẻ và mô hình bộ nhớ. |
| Chạy được trên máy phát triển nhưng không trên máy triển khai. | Khác ISA, phần mở rộng, ABI, hệ điều hành, thư viện, cấu hình. | Hợp đồng tương thích của bản dựng và môi trường chạy. |

Một lỗi như “chỉ thị bất hợp lệ” hoặc “lỗi trang” là **triệu chứng được hệ thống báo**, chưa đủ để kết luận nguyên nhân gốc nếu không biết ngữ cảnh lệnh và trạng thái chương trình. Ví dụ, CPU có thể báo truy cập bộ nhớ sai, nhưng lỗi thực chất phát sinh từ việc chương trình tính sai một địa chỉ trước đó.

### Quy trình đọc một sự cố thực thi

Khi nhận một báo cáo “chương trình không chạy được”, hãy xác minh theo thứ tự hợp lý:

1. Chương trình đã tới giai đoạn nào: chưa nạp được, vừa khởi tạo, đang chạy hay đã thoát?
2. Mã máy và định dạng nhị phân có tương thích với CPU, hệ điều hành, ABI và các tính năng đã công bố không?
3. Tình huống báo lỗi thuộc cơ chế nào: nạp, quyền, bộ nhớ, chỉ thị, phụ thuộc, tài nguyên hay lỗi ứng dụng?
4. Có thể đối chiếu địa chỉ lệnh, luồng, thông điệp lỗi và diễn biến tài nguyên với sự kiện thực tế không?
5. Có cách tái hiện tối thiểu nào kiểm tra được giả thuyết mà không phụ thuộc vào trạng thái ngẫu nhiên của một lần chạy?

Đối với chương trình gây ra thay đổi dữ liệu, việc thử lại cần tránh các tác động lặp không mong muốn. Không nên coi sự cố ở mức CPU là lý do để khởi chạy lại vô điều kiện.

## 11. Ví dụ tổng hợp: một chương trình tính tổng và ghi báo cáo

Xét một chương trình thực hiện công việc: nhận đường dẫn dữ liệu đầu vào, tính tổng các số hợp lệ rồi ghi báo cáo. Có thể phân tích theo các lớp như sau:

| Giai đoạn | Điều xảy ra | Vai trò nổi bật |
| --- | --- | --- |
| Chuẩn bị | Biểu diễn chương trình được chuyển thành mã máy cho CPU đích, đóng gói theo môi trường triển khai. | Công cụ tạo bản thực thi. |
| Khởi chạy | Tạo ngữ cảnh chạy, ánh xạ mã và dữ liệu, chuẩn bị tham số. | Bộ nạp và hệ điều hành hoặc firmware tương đương. |
| Đọc đầu vào | Chương trình yêu cầu truy cập tệp; dữ liệu đi vào bộ nhớ theo cơ chế hệ thống. | Mã máy ứng dụng, hệ điều hành và thiết bị. |
| Tính tổng | CPU thực hiện tải dữ liệu, phép cộng, so sánh, rẽ nhánh. | Các đơn vị thực thi và trạng thái kiến trúc của CPU. |
| Ghi báo cáo | Chương trình yêu cầu ghi dữ liệu và tiếp nhận kết quả hoặc lỗi. | Mã ứng dụng, cơ chế hệ thống tệp và thiết bị lưu trữ. |
| Hoàn tất | Chương trình đóng hoặc giải phóng tài nguyên phù hợp, thông báo kết quả và kết thúc. | Ứng dụng cùng cơ chế vòng đời của môi trường chạy. |

Trong ví dụ này, CPU **không biết** “báo cáo” là khái niệm nghiệp vụ gì. Nó chỉ thực hiện các chỉ thị máy có ngữ nghĩa xác định. Tính đúng đắn của báo cáo phụ thuộc cả thuật toán và dữ liệu; khả năng ghi báo cáo phụ thuộc thêm môi trường và dịch vụ hệ thống. Việc chia lớp giúp trả lời chính xác câu hỏi “CPU thực thi gì?” mà không nhầm nó với “chương trình đang giải quyết bài toán gì?”.

### Thí nghiệm tư duy: ba thay đổi, ba nguyên nhân

1. **Thay CPU bằng loại cùng ISA và hỗ trợ đủ tính năng:** mã máy có thể vẫn chạy, nhưng tốc độ và mức tiêu thụ tài nguyên thay đổi.
2. **Thay hệ điều hành bằng hệ khác:** dù CPU hiểu mã máy, tệp chạy và các lời gọi hệ thống có thể không còn tương thích.
3. **Giữ nguyên máy nhưng giới hạn quyền đọc tệp:** CPU vẫn hiểu chỉ thị, song chương trình không còn thỏa điều kiện truy cập dữ liệu.

Ba trường hợp cho thấy tương thích ISA, tương thích phần mềm hệ thống và các giả định runtime là những vấn đề liên quan nhưng không đồng nhất.

## 12. Câu hỏi luyện tập và đáp án gợi ý

### Câu 1. CPU có thực thi trực tiếp một tệp mã nguồn không?

**Gợi ý:** Thông thường CPU thực thi mã máy. Mã nguồn phải được chuyển thành mã máy trước hoặc được xử lý bằng một chương trình như trình thông dịch, mà bản thân chương trình ấy được CPU thực thi ở dạng mã máy. Không được đánh đồng việc CPU chạy bộ thông dịch với việc CPU hiểu trực tiếp mọi cú pháp đầu vào của bộ thông dịch.

### Câu 2. Hai máy có CPU cùng họ ISA có chắc chạy được cùng một tệp chương trình không?

**Gợi ý:** Không chắc. Cần xét phần mở rộng ISA, ABI, định dạng tệp, hệ điều hành, thư viện, quyền và cấu hình. “Cùng ISA” chỉ giải quyết một phần hợp đồng tương thích.

### Câu 3. Vì sao một chương trình được biên dịch thành mã máy vẫn cần hệ điều hành khi đọc tệp?

**Gợi ý:** Chỉ thị máy không đồng nghĩa với dịch vụ tệp. Trong hệ điều hành thông dụng, quyền truy cập, hệ thống tệp, trình điều khiển và thiết bị được quản lý qua cơ chế hệ thống; mã ứng dụng yêu cầu dịch vụ và CPU cũng thực thi mã xử lý của hệ thống khi cần.

### Câu 4. Cùng thuật toán và dữ liệu, vì sao hai máy cho thời gian hoàn thành khác nhau?

**Gợi ý:** Có thể do vi kiến trúc CPU, cache, băng thông bộ nhớ, xung nhịp, tải máy, điều phối, phụ thuộc I/O và các đặc tính khác. Cùng ngữ nghĩa ISA không hứa cùng số chu kỳ hay thời gian thực tế.

### Câu 5. Nếu hai luồng đều thực hiện chỉ thị mã máy hợp lệ để tăng một biến dùng chung thì kết quả có luôn tăng đúng hai đơn vị không?

**Gợi ý:** Không. Nếu quá trình đọc, sửa và ghi không có đồng bộ phù hợp, các thao tác có thể xen kẽ và làm mất cập nhật. Cần dùng phép toán nguyên tử hoặc cơ chế phối hợp đáp ứng quy tắc của môi trường.

### Câu 6. Máy ảo hệ thống có khiến CPU không còn chạy mã máy trực tiếp?

**Gợi ý:** Không nhất thiết. Một số hình thức ảo hóa cho phép chỉ thị máy của hệ thống khách chạy trực tiếp trên CPU với cơ chế kiểm soát; các thao tác nhạy cảm có thể cần xử lý riêng. Phải biết kỹ thuật ảo hóa cụ thể mới kết luận được.

## Ghi nhớ

- CPU **thực thi mã máy theo ISA**; mã nguồn và các dạng biểu diễn khác cần được chuyển đổi hoặc được xử lý bằng một thành phần đã có mã máy tương ứng.
- “Thực thi trực tiếp” chỉ mối quan hệ giữa **chỉ thị máy và CPU**, không loại trừ bộ nạp, hệ điều hành, thư viện hoặc runtime hỗ trợ.
- CPU cung cấp thanh ghi, phép toán, thao tác bộ nhớ, điều khiển luồng và cơ chế ngoại lệ; **ISA** mô tả hành vi kiến trúc, còn **vi kiến trúc** quyết định cách hiện thực và ảnh hưởng hiệu năng.
- Mã máy chạy được còn phụ thuộc **định dạng nhị phân, ABI, quyền, tài nguyên và môi trường hệ thống**.
- Lập lịch, bộ nhớ ảo, ngắt, nhiều lõi và truy cập dữ liệu chia sẻ tạo ra các điều kiện thực thi mà chương trình phải xử lý đúng.
- Khi phân tích sự cố, hãy tách **CPU thực thi chỉ thị gì**, **môi trường cung cấp điều kiện gì** và **người dùng quan sát kết quả gì**.
