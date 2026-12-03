# Các vùng mã, dữ liệu khởi tạo và dữ liệu chưa khởi tạo

## Mục tiêu học tập

Trong chương **Mã và tạo tác** của **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt **mã thực thi**, **dữ liệu có giá trị khởi tạo** và **dữ liệu chưa có nội dung khởi tạo lưu trong tệp**.
2. Hiểu các tên **.text**, **.rodata**, **.data**, **.bss** thường biểu diễn điều gì trong một số định dạng tệp native, đồng thời biết những tên này **không phải chuẩn chung cho mọi runtime**.
3. Giải thích đường đi từ **tạo tác chương trình** trên thiết bị lưu trữ đến **các vùng địa chỉ** được chuẩn bị lúc chạy.
4. Phân biệt vùng dữ liệu tĩnh với **stack**, **heap**, vùng ánh xạ động, dữ liệu của từng luồng và mã được sinh trong lúc chạy.
5. Phân tích hệ quả đối với kích thước tệp, bộ nhớ, thời gian khởi động, quyền truy cập và cách điều tra sự cố.

> **Phạm vi:** Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình cụ thể. Các phần trình bày về section, segment và tên vùng dữ liệu là **mô hình thường gặp ở chương trình native**; chúng chỉ là một trong những cách hiện thực mã và dữ liệu trong một môi trường thực thi.

## 1. Vì sao phải phân chia mã và dữ liệu?

Để chương trình làm việc, hệ thống cần biết **những lệnh nào có thể được thực thi**, **những giá trị nào phải có sẵn lúc bắt đầu**, và **những vùng lưu trữ nào cần được chuẩn bị nhưng không cần chép toàn bộ nội dung từ tệp**. Phân chia các loại nội dung này giúp công cụ tạo chương trình và môi trường nạp:

- Tổ chức nội dung cần phân phối trong một **tạo tác** như tệp thực thi, thư viện, firmware hay gói bytecode.
- Đặt mã và dữ liệu vào những vùng có **quyền truy cập** phù hợp: thực thi, đọc, ghi.
- Cấp phát vùng nhớ cần thiết, khởi tạo trạng thái trước khi chạy chương trình.
- Cho phép nhiều lần chạy hoặc nhiều tiến trình có những vùng chia sẻ và vùng riêng theo khả năng của nền tảng.
- Tránh lưu những khối giá trị mặc định giống nhau một cách không cần thiết trong tệp phân phối.

Tuy vậy, **không phải chương trình nào cũng có bốn section .text/.rodata/.data/.bss**. Một chương trình thông dịch có thể chỉ gồm văn bản hoặc bytecode; firmware có thể được tổ chức theo địa chỉ flash/RAM; engine JIT có thể tạo thêm mã máy sau khi chương trình bắt đầu. Ta cần học **vai trò của từng loại vùng** trước khi ghi nhớ tên gọi của một định dạng tệp.

## 2. Ba nhóm cốt lõi và vùng hằng thường đi kèm

| Loại nội dung | Ý nghĩa khái niệm | Ví dụ | Quy ước thường gặp ở một số tệp native |
| --- | --- | --- | --- |
| **Vùng mã** | Những lệnh hoặc biểu diễn thao tác để thành phần thực thi xử lý | Lệnh máy của hàm tính toán; đoạn mã xử lý ngắt | Section **.text** hoặc vùng code tương đương |
| **Dữ liệu chỉ đọc** | Giá trị có thể đọc nhưng không được sửa qua vùng ánh xạ đó | Bảng tra cứu cố định, một số chuỗi hằng | **.rodata**, dữ liệu gộp với code hoặc vùng khác |
| **Dữ liệu khởi tạo** | Vùng lưu trữ có giá trị ban đầu được chuẩn bị từ thông tin trong tạo tác | Bộ đếm bắt đầu bằng 7; bảng cấu hình có sẵn | **.data**, dữ liệu TLS đã khởi tạo hoặc vùng tương đương |
| **Dữ liệu chưa khởi tạo trong tệp** | Vùng cần chiếm chỗ lúc chạy nhưng thường không chứa nguyên khối byte khởi tạo trong tệp | Bộ đệm tĩnh kích thước lớn, biến tĩnh mặc định bằng 0 theo quy tắc nền tảng | **.bss**, **.tbss**, vùng zero-fill hoặc tương đương |

Trong bảng trên, **“chưa khởi tạo trong tệp” không có nghĩa là “giá trị ngẫu nhiên khi chạy”**. Với những nền tảng và mô hình lưu trữ quy định **zero-initialization** cho biến tĩnh, bộ nạp hoặc mã khởi động phải bảo đảm vùng liên quan xuất hiện dưới dạng giá trị 0 trước khi chương trình sử dụng. Ngược lại, một vùng cấp phát không được khởi tạo bằng cơ chế khác **không mặc nhiên được phép đọc với giả định bằng 0**.

### Ví dụ trung lập với ngôn ngữ

Đọc đoạn mô tả sau như **mã giả** để phân tích vai trò; nó không cam kết một trình biên dịch cụ thể sẽ tạo ra những section nào:

~~~text
hàm xử_lý(số_đầu_vào):
    giá_trị_tạm = số_đầu_vào * 2
    trả về giá_trị_tạm + bộ_đếm

hằng_số_cố_định: BẢNG_NHÃN = ["OK", "WARN", "ERROR"]
biến_tĩnh: bộ_đếm = 7
biến_tĩnh: vùng_đệm[1_000_000]    // mặc định zero nếu môi trường quy định

khi chạy:
    vùng_mới = cấp_phát_động(4096)
~~~

Một cách phân tích hợp lý:

- **Hành vi xử_lý** được biểu diễn bằng lệnh máy, bytecode hoặc dạng lệnh khác; nếu có mã máy native, lệnh thường nằm ở vùng code.
- **BẢNG_NHÃN** có thể được biểu diễn trong dữ liệu chỉ đọc, trong mã, trong một kho đối tượng do runtime quản lý hoặc được tạo động.
- **bộ_đếm = 7** là ví dụ điển hình của dữ liệu có giá trị khởi tạo được bảo toàn qua tạo tác.
- **vùng_đệm** có thể nằm ở vùng zero-fill tương tự **.bss**, nếu được cấp phát tĩnh và quy tắc nền tảng bảo đảm giá trị ban đầu bằng 0.
- **giá_trị_tạm** có thể nằm trên stack, trong thanh ghi hoặc thậm chí không được lưu thành một ô nhớ riêng sau tối ưu hóa.
- **vùng_mới** được cấp phát khi chạy có thể thuộc heap hoặc một bộ cấp phát khác; nó **không trở thành .bss** chỉ vì lúc đầu chưa có dữ liệu hữu ích.

Một trình biên dịch có thể loại bỏ biến, gộp hằng, tạo lại dữ liệu hoặc chuyển trạng thái sang thanh ghi. Vì vậy, bảng phân loại mô tả **cách hiểu thường gặp**, không phải hợp đồng ánh xạ một-một từ khai báo trong mã nguồn sang section của tệp.

## 3. Từ tạo tác trên đĩa đến hình ảnh chương trình trong bộ nhớ

Phải phân biệt hai đối tượng:

- **Tạo tác trong lưu trữ (file/image):** chứa byte thực sự được phân phối, metadata, bảng ký hiệu nếu có, mô tả các vùng cần nạp và thông tin hỗ trợ.
- **Hình ảnh khi thực thi (runtime memory image):** các vùng địa chỉ có hiệu lực lúc chương trình chạy, bao gồm nội dung được ánh xạ hoặc nạp, vùng zero-fill, stack, heap và các vùng phát sinh sau này.

Ví dụ minh họa với chương trình native có thông tin khởi tạo tĩnh:

~~~mermaid
flowchart LR
    subgraph F["Tạo tác được lưu"]
        FT["Mã có sẵn<br/>các byte lệnh"]
        FR["Dữ liệu đọc-only<br/>giá trị có sẵn"]
        FD["Dữ liệu khởi tạo<br/>các byte ban đầu"]
        FB["Mô tả vùng zero-fill<br/>kích thước + thuộc tính"]
    end
    subgraph M["Không gian địa chỉ khi chạy"]
        MT["Vùng mã<br/>thường đọc + thực thi"]
        MR["Vùng dữ liệu chỉ đọc"]
        MD["Vùng dữ liệu ghi được<br/>có giá trị ban đầu"]
        MB["Vùng dữ liệu ghi được<br/>đã chuẩn bị theo quy tắc khởi tạo"]
    end
    FT --> MT
    FR --> MR
    FD --> MD
    FB -. "đặt vùng nhớ / zero-fill" .-> MB
~~~

Đường nối chỉ mô tả **quan hệ nội dung và mục đích**. Trên hệ điều hành có bộ nhớ ảo, vùng mã và dữ liệu có thể được **ánh xạ từ tệp** rồi nạp trang theo nhu cầu, không nhất thiết có bước sao chép toàn bộ vào RAM ngay khi chạy. Trên hệ nhúng, mã có thể thực thi trực tiếp từ flash (*execute in place*) hoặc được chuyển sang RAM. Vùng zero-fill có thể dựa trên trang 0 dùng chung rồi chỉ cấp trang vật lý riêng khi bị ghi.

### Phân biệt section, segment và vùng địa chỉ

| Khái niệm | Vai trò | Điều nên nhớ |
| --- | --- | --- |
| **Section** | Đơn vị tổ chức nội dung và metadata thường được linker/debugger dùng | Có thể có tên như **.text**, **.data**, **.bss** trong ELF; có những định dạng dùng tên và bố cục khác. |
| **Loadable segment / vùng nạp** | Mô tả tập byte và địa chỉ mà bộ nạp cần thiết lập lúc chạy | Một segment có thể bao gồm **nhiều section**; quyền và quy tắc nạp thường xét ở cấp segment/vùng. |
| **Vùng địa chỉ khi chạy** | Một khoảng địa chỉ mà chương trình có thể truy cập theo quyền được cấp | Có thể do file mapping, anonymous mapping, bộ cấp phát, stack, JIT hoặc thiết bị tạo ra; không nhất thiết có section tương ứng trong tệp. |
| **Trang bộ nhớ** | Đơn vị ánh xạ/bảo vệ/quản lý của hệ thống có phân trang | Không nhất thiết trùng ranh giới section; dữ liệu có thể chỉ chiếm bộ nhớ vật lý khi cần. |

Đặc biệt với định dạng **ELF**, bảng section phục vụ cách công cụ tổ chức/đọc thông tin, còn các **program header** mô tả cách các segment được nạp. Khi phân tích điều gì xuất hiện trong bộ nhớ khi chạy, đừng suy chỉ từ tên section: cần xem **mô tả nạp** và cơ chế loader. Các định dạng như **PE**, **Mach-O** hay gói firmware có những thuật ngữ và quy tắc riêng.

## 4. Vùng mã: nơi chứa thao tác có thể được thực hiện

Ở chương trình native, vùng mã thường chứa những **byte lệnh mà CPU có thể giải mã và thực thi**. Một số định dạng đặt mã trong section tên **.text**; phần thực sự được ánh xạ lúc chạy thường mang quyền **đọc và thực thi** theo cơ chế bảo vệ của nền tảng.

Lưu ý:

1. **Mã không đồng nghĩa mã nguồn.** Mã nguồn có thể được biên dịch, liên kết, tối ưu hóa hoặc chuyển thành dạng trung gian trước khi thực thi.
2. **Không phải mọi thao tác chạy đều đi qua .text của tệp.** Bộ thông dịch có thể thực thi chương trình biểu diễn bằng bytecode hoặc cây lệnh; engine JIT có thể đặt mã máy vừa sinh vào vùng nhớ được tạo động.
3. **Mã có thể dùng chung trong điều kiện phù hợp.** Nhiều tiến trình có thể ánh xạ trang mã chỉ đọc từ cùng tệp; nhưng cơ chế chia sẻ, relocation và chính sách hệ thống quyết định thực tế.
4. **Quyền thực thi là thuộc tính bảo vệ, không phải cách nhận biết ý nghĩa duy nhất.** Vùng có byte giống lệnh máy chưa chắc được phép thực thi; vùng có quyền thực thi không bảo đảm mọi byte đều là một lệnh hợp lệ.

### Quyền truy cập thường gặp

| Loại vùng | Quyền thường mong muốn | Vì sao |
| --- | --- | --- |
| Mã native ổn định | **R-X**: đọc và thực thi, không ghi | Giảm nguy cơ sửa mã lúc đang chạy. |
| Dữ liệu chỉ đọc | **R--**: đọc, không ghi, không thực thi | Bảo toàn hằng và giảm bề mặt khai thác. |
| Dữ liệu có thể thay đổi | **RW-**: đọc/ghi, không thực thi | Cho phép cập nhật trạng thái nhưng tránh chạy dữ liệu như mã. |

Các quyền trên chỉ là **mẫu phổ biến**, chịu chi phối của phần cứng, ABI, linker, loader và chính sách bảo vệ. Một số hệ nhúng không có phần cứng phân quyền đầy đủ; một số môi trường có đoạn trampoline, relocation hoặc cơ chế thực thi đặc biệt. Các engine JIT thường cần một quy trình cho phép **ghi mã mới rồi thực thi**; cách đổi quyền hoặc sử dụng vùng ánh xạ kép tùy hệ thống. Không nên kết luận mọi trang mã đều luôn bất biến.

## 5. Dữ liệu khởi tạo: lưu giá trị đầu tiên thế nào?

**Dữ liệu khởi tạo** là những giá trị mà chương trình hoặc môi trường quy định phải có ở một vùng dữ liệu trước khi phần xử lý liên quan sử dụng. Ở cách tổ chức native điển hình, **.data** chứa dữ liệu tĩnh **ghi được** cùng các byte ban đầu khác 0 (hoặc các giá trị khác được cần lưu); bộ nạp hoặc mã khởi động bảo đảm vùng địa chỉ nhận đúng giá trị khởi tạo.

Ví dụ giả định:

~~~text
Thông tin trong tạo tác:
  vị_trí: bộ_đếm
  kích_thước: 4 byte
  giá_trị_ban_đầu: 07 00 00 00   (minh họa kiểu biểu diễn little-endian)

Khi bắt đầu chạy:
  bộ_đếm chứa giá trị số 7
  ứng dụng có thể thay đổi nó thành 8, 9, ...
~~~

Ở hệ thống dùng firmware, byte khởi tạo có thể được lưu tại một vùng ROM/flash rồi **sao chép sang RAM** khi khởi động. Ở chương trình trên OS có bộ nhớ ảo, nội dung có thể được ánh xạ từ tệp và sau đó trở thành dữ liệu **riêng của tiến trình** khi ghi, qua cơ chế như copy-on-write.

**Có giá trị khởi tạo** không luôn đồng nghĩa **có sẵn toàn bộ giá trị ở dạng byte cố định trên đĩa**:

- Các địa chỉ con trỏ có thể cần **relocation** khi nạp.
- Một số đối tượng cần **khởi tạo động** bằng mã chạy trong giai đoạn khởi động, sau khi các vùng nhớ cơ bản đã được thiết lập.
- Trình biên dịch hoặc linker có thể gộp các giá trị hằng, thay một biến bằng hằng số, hoặc đặt các đối tượng ở vùng khác để tối ưu.
- Dữ liệu được nén trong firmware có thể cần giải nén trước khi sử dụng.

Vì vậy nên phân biệt **giá trị ban đầu theo ngữ nghĩa chương trình**, **byte được lưu trong tạo tác**, và **thao tác khởi tạo thật sự tại thời điểm chạy**.

## 6. Dữ liệu chưa khởi tạo: hiểu đúng vùng zero-fill và .bss

Trong nhiều hệ sinh thái native, tên **BSS** thường chỉ phần lưu trữ tĩnh **có kích thước nhưng không cần mang nguyên khối byte khởi tạo trong tệp**. Ví dụ, một vùng đệm tĩnh 1 MiB mặc định bằng 0 có thể được mô tả bằng **kích thước** và địa chỉ, trong khi 1 MiB byte 0 không cần xuất hiện đầy đủ ở tệp thực thi.

~~~text
Tạo tác / metadata:
    Vùng zero-fill: kích thước = 1 MiB
    Không chứa 1 MiB dữ liệu zero như payload riêng

Ngữ cảnh khi chạy:
    Có vùng địa chỉ ứng với 1 MiB
    Nội dung có giá trị 0 trước khi ứng dụng sử dụng,
    NẾU quy tắc khởi tạo của hệ thống yêu cầu như vậy
~~~

Một chương trình bare metal có thể thực hiện khởi tạo trong **startup code**: xóa vùng RAM dành cho BSS theo linker script. Một loader của OS có thể cấp/ánh xạ các trang zero-fill. Trong ELF, phần nội dung không có mặt trong file thường được biểu diễn bằng section **NOBITS** và thông tin kích thước của vùng nạp; **p_memsz** có thể lớn hơn **p_filesz**, phản ánh phần bộ nhớ cần thiết lập thêm. Không nên biến chi tiết này thành một quy luật tuyệt đối cho mọi định dạng hoặc mọi kiểu tải.

### “Chưa khởi tạo” là thuật ngữ dễ gây nhầm

| Trường hợp | Có thể suy ra điều gì? | Không thể suy ra điều gì? |
| --- | --- | --- |
| Vùng tĩnh thuộc BSS/zero-fill theo ABI | Thường phải có giá trị 0 trước khi mã ứng dụng sử dụng. | “Đọc được byte rác bất kỳ” hoặc “không có vùng nhớ được cấp”. |
| Biến cục bộ hoặc vùng nhớ cấp phát không khởi tạo | Phải xem quy tắc của môi trường và hợp đồng API; có thể chưa có giá trị hợp lệ. | Không thể mặc định nó bằng 0 chỉ vì chưa được gán trong mã nguồn. |
| Biến tĩnh được khai báo khởi tạo bằng 0 | Có thể được đưa vào BSS nhằm tránh lưu các byte 0 trong tệp. | Không thể khẳng định nó nhất định nằm trong **.data** chỉ vì mã nguồn có phép gán 0. |
| Vùng tĩnh có constructor hoặc logic tạo giá trị khi chạy | Nội dung cuối có thể chỉ sẵn sàng sau pha khởi tạo động. | Không thể dựa vào một nhãn section để kết luận đã có giá trị sau khi vừa nạp. |

**BSS không phải một loại heap.** Nó mô tả một vùng lưu trữ do tạo tác và môi trường khởi tạo xác định, thường cho các đối tượng có **thời gian sống tĩnh**. Heap thường được quản lý bởi bộ cấp phát trong lúc chương trình chạy, có thời gian sống và kích thước điều khiển bằng thao tác động.

### BSS có thực sự tiết kiệm RAM?

BSS chủ yếu có thể **giảm byte cần lưu trong tạo tác** và tránh nạp dữ liệu 0 từ tệp. Một vùng BSS 1 MiB vẫn cần **không gian địa chỉ tương ứng** khi chạy; nó có thể đòi hỏi tới 1 MiB bộ nhớ vật lý khi được ghi vào từng trang, tùy hệ thống. Với cơ chế cấp trang theo nhu cầu, việc khai báo vùng chưa nhất thiết tiêu tốn ngay từng byte RAM vật lý.

Vì vậy không được đánh đồng ba chỉ số:

- **Kích thước tệp:** số byte của tạo tác được lưu/phân phối.
- **Kích thước vùng địa chỉ:** khoảng không gian địa chỉ mà quá trình thực thi có thể sử dụng.
- **Bộ nhớ vật lý đang cư trú:** số trang vật lý thực sự hiện diện tại một thời điểm, còn phụ thuộc chia sẻ trang, lỗi trang, copy-on-write và nền tảng.

## 7. Các vùng khác cùng tồn tại khi chương trình chạy

Để không nhầm .data hay .bss với toàn bộ bộ nhớ của chương trình, hãy nhìn một **bản đồ vai trò** rộng hơn:

~~~mermaid
flowchart TB
    A["Tệp thực thi / thư viện / firmware"]
    B["Vùng mã đã nạp hoặc ánh xạ"]
    C["Dữ liệu chỉ đọc / dữ liệu khởi tạo"]
    D["Vùng zero-fill / lưu trữ tĩnh"]
    E["Stack, thanh ghi, ngữ cảnh từng luồng"]
    F["Heap / allocator / vùng cấp phát động"]
    G["Ánh xạ bổ sung<br/>thư viện động, buffer, thiết bị"]
    H["Mã hoặc dữ liệu được tạo lúc chạy<br/>JIT / engine / cache, nếu có"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> E
    D --> E
    E --> F
    F --> G
    G --> H
~~~

Các mũi tên thể hiện **mối liên hệ trong quá trình nạp và chạy**, không phải thứ tự địa chỉ hoặc luồng cấp phát bắt buộc. Trong thực tế, stack, heap và các ánh xạ thư viện có thể nằm ở các dải địa chỉ cách xa nhau, được bố trí khác nhau giữa các lần chạy hoặc thay đổi theo thời gian.

| Vùng/nguồn trạng thái | Đặc điểm thường gặp | Quan hệ với mã, dữ liệu khởi tạo, BSS |
| --- | --- | --- |
| **Stack** | Thông tin gọi hàm, biến tạm và trạng thái luồng theo mô hình cụ thể | Không phải section **.bss**; không phải mọi biến cục bộ đều được lưu trên stack. |
| **Thanh ghi CPU** | Trạng thái và toán hạng đang được CPU xử lý | Có thể chứa giá trị được nạp từ vùng mã/dữ liệu hoặc kết quả tính toán. |
| **Heap / allocator** | Các khối được cấp phát và thu hồi theo yêu cầu trong lúc chạy | Tài nguyên thường mở rộng/thu hẹp độc lập với vùng BSS tĩnh; quy tắc mặc định 0 phụ thuộc API. |
| **Dữ liệu của từng luồng (TLS)** | Mỗi luồng có bản riêng của một số giá trị | Có thể có vùng giống **.tdata** (khởi tạo) và **.tbss** (zero-fill), nếu nền tảng hỗ trợ. |
| **Thư viện và file mapping** | Nội dung nạp/ánh xạ bổ sung, có thể chia sẻ hoặc riêng | Mỗi mô-đun có thể có các vùng mã, dữ liệu, zero-fill riêng. |
| **Dữ liệu do engine quản lý** | Heap đối tượng, bảng metadata, bytecode, cache của VM | Phụ thuộc engine; không nhất thiết ánh xạ với .data/.bss của ứng dụng. |
| **Vùng mã do JIT sinh** | Mã máy tạo ra sau khi bắt đầu chạy | Có thể nằm trong vùng cấp phát động; không cần có sẵn như một section .text trên đĩa. |

**Không có thứ tự địa chỉ phổ quát** kiểu “mã rồi .data rồi .bss rồi heap rồi stack”. Cách bố trí còn tùy địa chỉ ảo, ASLR, linker, loader, ABI, CPU và hệ điều hành, hoặc linker script của thiết bị nhúng.

## 8. Những giai đoạn khởi tạo cần phân biệt

Một cách thường gặp để nhìn vòng đời chương trình là:

~~~mermaid
flowchart LR
    S["Nguồn / mô tả chương trình"]
    C["Tạo tạo tác<br/>biên dịch, đóng gói hoặc tương đương"]
    L["Liên kết / bố trí vùng<br/>nếu có"]
    I["Tạo tác sẵn sàng triển khai"]
    P["Nạp / ánh xạ / chuẩn bị vùng nhớ"]
    Z["Khởi tạo tĩnh cần thiết<br/>sao chép dữ liệu, zero-fill"]
    R["Khởi tạo động / runtime<br/>nếu có"]
    E["Thực thi hành vi ứng dụng"]
    S --> C --> L --> I --> P --> Z --> R --> E
~~~

Đây là luồng **minh họa** cho một dạng chương trình biên dịch. Chương trình thông dịch có thể bỏ qua liên kết mã máy; chương trình nạp sẵn trong ROM có quá trình chuẩn bị khác; khởi tạo có thể diễn ra từng phần, theo nhu cầu.

| Giai đoạn | Loại việc có thể xảy ra | Cần tránh nhầm lẫn |
| --- | --- | --- |
| **Tạo tác / build** | Biến nguồn thành mã máy, bytecode; xác định ký hiệu, bố trí section | Giá trị trong mã nguồn không đồng nghĩa đã có một khối dữ liệu riêng trong file. |
| **Liên kết** | Gộp mô-đun, giải quyết ký hiệu, chọn địa chỉ tương đối, tạo metadata nạp | Vẫn có thể còn relocation chờ loader. |
| **Nạp hoặc bootstrap** | Tạo ánh xạ/vùng nhớ, cấp quyền, xử lý relocation, chuẩn bị dữ liệu | Có thể là nạp theo nhu cầu; không nhất thiết sao chép toàn bộ file. |
| **Khởi tạo tĩnh** | Bảo đảm vùng dữ liệu có sẵn giá trị quy định, thực hiện zero-fill | Có thể do loader, kernel, firmware startup hoặc phối hợp thực hiện. |
| **Khởi tạo động** | Chạy mã tạo đối tượng, thiết lập kết nối, chuẩn bị bảng/hệ thống | Có thể phát sinh chi phí và lỗi chỉ xuất hiện khi chạy; không thể suy từ kích thước .data. |
| **Chạy và cấp phát động** | Tạo stack frame, cấp heap, mở thư viện, sinh mã JIT | Bộ nhớ sau này có thể vượt xa những gì hình ảnh ban đầu mô tả. |

Thứ tự chính xác giữa các thao tác khởi tạo phụ thuộc nền tảng. Một runtime có thể thực hiện khởi tạo trì hoãn (*lazy initialization*) khi một chức năng được dùng lần đầu; các đối tượng có phụ thuộc vòng hoặc đa luồng cần tuân thủ các quy tắc riêng.

## 9. Bài toán so sánh kích thước tệp và bộ nhớ

Giả sử hai chương trình cùng khai báo vùng dữ liệu tĩnh 2 MiB và yêu cầu khi bắt đầu chạy phải chứa nội dung hợp lệ.

**Trường hợp A:** vùng này theo hợp đồng nền tảng có giá trị mặc định toàn 0. Công cụ có thể biểu diễn nó bằng metadata **zero-fill** tương tự .bss: một mô tả vùng 2 MiB thay vì 2 MiB byte 0 trong tạo tác.

**Trường hợp B:** vùng này chứa một bảng 2 MiB với các byte được quy định trước và không đơn giản là cùng một giá trị mặc định. Công cụ có thể cần phân phối dữ liệu ban đầu đó, đặt trong một vùng khởi tạo tương tự .data hoặc .rodata, hay lưu dưới dạng nén để giải mã lúc khởi động.

| Quan sát | Trường hợp A: zero-fill | Trường hợp B: dữ liệu định sẵn |
| --- | --- | --- |
| Tạo tác có thể cần bao nhiêu payload dữ liệu? | Có thể rất ít; chủ yếu metadata kích thước | Có thể cần nhiều byte hoặc biểu diễn nén/gián tiếp |
| Dải địa chỉ logic khi chạy? | Có thể cần 2 MiB | Có thể cũng cần 2 MiB |
| RAM vật lý được cấp ngay từ đầu? | **Không chắc:** phụ thuộc cơ chế cấp trang và truy cập | **Không chắc:** phụ thuộc ánh xạ/nạp theo nhu cầu, chia sẻ và truy cập |
| Quyền truy cập có thể khác? | Thường ghi được nếu là buffer tĩnh | Có thể đọc-only hoặc ghi được tùy ngữ nghĩa |
| Tốc độ khởi động cái nào tốt hơn? | Không thể kết luận chỉ từ tên section | Cần đo I/O, zero-fill, giải nén, lỗi trang và các bước khởi tạo |

Mục đích của so sánh là tránh phép suy luận: “Tệp nhỏ ⇒ dùng ít RAM” hoặc “.bss lớn ⇒ tệp thực thi cũng lớn”. **Kích thước trên đĩa, lượng địa chỉ và lượng RAM đang dùng là những đại lượng khác nhau.**

## 10. Phân tích trong một môi trường cụ thể

Trong điều tra thực tế, trước tiên xác định **dạng tạo tác** và **mô hình nạp**. Những câu hỏi sau có thể áp dụng xuyên ngôn ngữ và nền tảng:

1. **Đây là tạo tác gì?** Native executable, thư viện, firmware, bytecode, mã nguồn thông dịch hay hỗn hợp?
2. **Nền tảng dùng định dạng nào?** ELF, PE, Mach-O, ảnh firmware, gói VM hay định dạng riêng?
3. **Có mô tả vùng mã/dữ liệu ở đâu?** Section, segment, module metadata, linker script, heap của engine hay một ánh xạ khác?
4. **Byte nào thực sự được lưu và byte nào chỉ được mô tả?** Có vùng zero-fill, tài nguyên nén, relocation, dữ liệu sinh trong lúc chạy?
5. **Ai chuẩn bị nội dung ban đầu?** Loader, kernel, mã khởi động firmware, thư viện hay runtime engine?
6. **Quyền vùng nhớ là gì?** Có thể đọc, ghi, thực thi hay chia sẻ không?
7. **Dữ liệu tồn tại bao lâu và ai sở hữu?** Tĩnh theo mô-đun, theo luồng, theo lời gọi, cấp phát động hoặc cache của runtime?
8. **Dấu hiệu đo được là gì?** Kích thước tệp, kích thước image, virtual memory, resident memory, page fault, chi phí khởi tạo?

### Khi có công cụ phân tích tệp native

Với các hệ thống dùng **ELF**, nhóm công cụ đọc thông tin định dạng thường có thể chỉ ra:

- **Section header:** tên, kiểu, kích thước, cờ, địa chỉ liên kết và vị trí trong file.
- **Program header:** các segment được nạp, quyền dự kiến, kích thước phần có trong file và phần cần có trong bộ nhớ.
- **Symbol table / map file:** ký hiệu nào được đặt ở đâu, nếu tệp có metadata này và không bị loại bỏ.
- **Memory map của tiến trình:** những dải địa chỉ nào thực sự được ánh xạ khi chạy, có quyền gì, liên quan tới tệp nào.

Ví dụ các lệnh **tham khảo cho ELF**, không phải lệnh chung cho mọi hệ điều hành hay mọi định dạng:

~~~sh
readelf -S path/to/program     # section headers
readelf -l path/to/program     # program headers / loadable segments
size path/to/program          # tổng hợp một số loại section theo công cụ
~~~

Các lệnh chỉ đọc thông tin tạo tác. Kết quả có thể khác theo toolchain, architecture, định dạng và mức độ stripped. Không dùng **tổng .text + .data + .bss** làm phép đo chính xác cho toàn bộ tiêu thụ bộ nhớ khi chạy: nó không bao quát stack, heap, thư viện động, vùng do runtime tạo, paging và các vùng chia sẻ.

Khi không có công cụ này, dùng công cụ tương đương của định dạng tương ứng hoặc cấu hình bộ nạp/firmware, rồi đối chiếu với sơ đồ cấp phát và bản đồ bộ nhớ thực tế.

## 11. Những tình huống dễ nhầm khi chẩn đoán

### Tình huống A: tệp chương trình nhỏ nhưng tiến trình dùng nhiều bộ nhớ

Một dịch vụ có tệp thực thi tương đối nhỏ nhưng khi chạy giữ một cache dữ liệu lớn. Nguyên nhân có thể nằm ở **heap**, memory mapping, thư viện động hoặc bộ nhớ do engine quản lý. Không thể suy trực tiếp từ dung lượng vùng .data và .bss trong tệp để giải thích toàn bộ dung lượng tiến trình.

**Cách phân tích:** đối chiếu bộ nhớ theo vùng ánh xạ/allocator, thống kê tiến trình, vòng đời cache và tài nguyên do thư viện hoặc runtime cấp phát.

### Tình huống B: tệp thực thi không lớn lên khi tăng bộ đệm tĩnh

Một firmware khai báo vùng buffer tĩnh lớn hơn, mặc định bằng 0. Tệp chứa mã và dữ liệu khởi tạo có thể tăng rất ít vì buffer được mô tả là **zero-fill**. Tuy nhiên **yêu cầu RAM hoặc vùng địa chỉ** có thể tăng và khiến một thiết bị có ít RAM không thể chạy.

**Cách phân tích:** xem linker map hoặc thông tin memory usage, kích thước vùng RAM thực tế dành cho dữ liệu và stack/heap, không chỉ kích thước file.

### Tình huống C: vùng .text không thay đổi nhưng CPU chạy mã mới

Một engine có JIT tạo mã máy dựa trên bytecode hoặc biểu diễn trung gian. Mã mới có thể nằm trong vùng được **cấp phát động khi chạy**. Không thể kết luận toàn bộ mã CPU thực thi đều có trong .text ban đầu của ứng dụng.

**Cách phân tích:** tìm vùng executable mapping, metadata của engine, sự kiện biên dịch và các cơ chế bảo vệ bộ nhớ.

### Tình huống D: đọc “biến chưa khởi tạo” cho ra 0 ở một máy nhưng giá trị khác ở máy khác

Cần xác định **biến thuộc loại lưu trữ nào**. Nếu đó là vùng tĩnh được nền tảng bảo đảm zero-initialize, giá trị khác 0 trước khi mã hợp lệ thay đổi là dấu hiệu đáng điều tra. Nếu đó là vùng cấp phát động hoặc biến cục bộ chưa có giá trị khởi tạo hợp lệ, không được dựa vào hành vi tình cờ của một lần chạy để suy rằng mọi lần sẽ bằng 0.

**Cách phân tích:** tra quy tắc của nền tảng và hợp đồng API cấp phát; xem đường đi khởi tạo, chứ không áp dụng tên “BSS” cho mọi vùng chưa được gán giá trị.

### Tình huống E: thấy dữ liệu trong .data nhưng kết quả ban đầu sai sau khởi động

Có thể lỗi xuất hiện khi **sao chép từ ROM sang RAM**, xử lý relocation, chạy khởi tạo động hoặc ghi đè dữ liệu. Section trong file mô tả thông tin cần có, còn dữ liệu trong bộ nhớ chịu các bước khởi tạo cụ thể.

**Cách phân tích:** kiểm tra nguồn dữ liệu khởi tạo, địa chỉ nạp, loader/startup code, relocation và các thao tác xảy ra trước điểm quan sát.

## 12. Những ngộ nhận thường gặp

| Nhận định | Cách hiểu chính xác |
| --- | --- |
| “Mọi runtime đều phải có .text/.data/.bss.” | Đây là tên vùng thường thấy ở một số tạo tác native; runtime thông dịch, VM, firmware hoặc định dạng khác có tổ chức riêng. |
| “.bss chứa dữ liệu rác vì tên là uninitialized.” | Với zero-fill theo quy tắc của nền tảng, nội dung phải được chuẩn bị, thường bằng 0, trước khi sử dụng. |
| “Dữ liệu khởi tạo luôn nằm trong .data.” | Hằng có thể ở vùng chỉ đọc; giá trị 0 có thể ở BSS; giá trị động có thể được tạo khi chạy; công cụ có thể tối ưu hóa. |
| “.bss không chiếm RAM.” | Nó thường không cần byte payload tương ứng trong file nhưng vẫn đòi hỏi vùng địa chỉ và có thể dùng RAM khi truy cập. |
| “Kích thước .text + .data + .bss là RAM của tiến trình.” | RAM thực tế còn gồm stack, heap, ánh xạ, cache, thư viện, các trang được chia sẻ và cơ chế runtime. |
| “Một section luôn tương ứng một vùng được loader nạp.” | Section là đơn vị tổ chức; segment hoặc thông tin nạp mới quyết định nhiều hành vi ánh xạ thực tế. |
| “Mã máy phải nằm trong .text của file gốc.” | JIT, runtime engine, thư viện động và những vùng mã khác có thể tham gia khi chạy. |
| “Đã có giá trị trong tạo tác thì không cần khởi tạo.” | Loader có thể còn phải thiết lập địa chỉ, chép từ ROM, giải nén, relocation hoặc chạy khởi tạo động. |
| “Đọc biến cục bộ chưa gán thì chắc sẽ được 0 vì BSS.” | Biến cục bộ không đồng nhất với vùng zero-fill tĩnh; cần tuân thủ quy tắc khởi tạo của môi trường. |
| “Địa chỉ của các section luôn có thứ tự cố định.” | Bố trí phụ thuộc định dạng, linker, loader, ASLR, ánh xạ và kiến trúc; không có thứ tự phổ quát. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Một ứng dụng cần bộ đệm tĩnh 8 MiB, nội dung ban đầu được quy định là 0. Tệp chương trình có chắc phải tăng thêm 8 MiB không?

**Gợi ý trả lời:** Không. Nếu định dạng và quy tắc nạp hỗ trợ zero-fill/BSS, tạo tác có thể lưu mô tả kích thước thay vì đủ 8 MiB byte 0. Tuy nhiên vùng địa chỉ và mức dùng RAM khi truy cập vẫn phải được xét.

**Câu 2.** Có thể dùng mỗi tên section **.text** để liệt kê chính xác mọi lệnh CPU sẽ chạy trong suốt vòng đời ứng dụng không?

**Gợi ý trả lời:** Không. Hệ thống có thể nạp thư viện, dùng runtime engine hoặc sinh mã JIT; mã thực thi không nhất thiết nằm hết trong section của tạo tác ban đầu.

**Câu 3.** Vì sao một biến tĩnh được khởi tạo bằng 0 có thể không nằm trong **.data**?

**Gợi ý trả lời:** Nếu công cụ và quy tắc nạp cho phép mô tả giá trị 0 bằng zero-fill, biến có thể được đặt ở vùng giống BSS nhằm tránh lưu byte 0 trong tạo tác.

**Câu 4.** Tại sao dữ liệu trong file và dữ liệu nhìn thấy ở địa chỉ bộ nhớ khi chạy có thể khác nhau trước khi logic ứng dụng bắt đầu?

**Gợi ý trả lời:** Loader hoặc startup code có thể chép dữ liệu, áp dụng relocation, zero-fill, giải nén; các đoạn khởi tạo động cũng có thể sửa dữ liệu.

**Câu 5.** Chương trình có file nhỏ nhưng dùng nhiều RAM. Cần xem thêm ít nhất ba nguồn nào ngoài .data và .bss?

**Gợi ý trả lời:** Heap/allocator, stack và dữ liệu từng luồng, ánh xạ thư viện, bộ nhớ do VM/runtime quản lý, mapping tệp, cache hoặc mã JIT nếu có.

**Câu 6.** Một biến cục bộ chưa có giá trị hợp lệ được đọc và cho ra 0 trong lần thử nghiệm. Điều này chứng minh nó thuộc BSS và luôn được zero-initialize không?

**Gợi ý trả lời:** Không. Cần xem quy tắc lưu trữ và khởi tạo của nền tảng. Kết quả một lần chạy không biến một giá trị chưa được bảo đảm thành một hợp đồng luôn đúng.

**Câu 7.** Trong tệp ELF, muốn tìm các vùng thực sự được nạp và quyền của chúng, nên xem section header hay program header trước?

**Gợi ý trả lời:** **Program header** là nguồn quan trọng để hiểu các loadable segment; section header hữu ích để hiểu cách bố trí nội dung và ký hiệu. Cần liên hệ cả hai cùng bản đồ bộ nhớ khi chạy.

## 14. Ghi nhớ

**Vùng mã** chứa biểu diễn thao tác cần thực thi; **dữ liệu khởi tạo** là trạng thái ban đầu được cung cấp hoặc tạo từ thông tin của chương trình; **dữ liệu chưa khởi tạo trong tệp** thường là vùng cần có khi chạy nhưng không cần lưu nguyên khối byte ban đầu trong tạo tác. Ở một số định dạng native, **.text**, **.data** và **.bss** lần lượt là những tên quen thuộc cho các vai trò ấy; **.rodata** thường dành cho dữ liệu chỉ đọc. Chúng là quy ước triển khai, **không phải các thành phần bắt buộc của mọi runtime**.

Khi phân tích chương trình, luôn tách **nội dung trên thiết bị lưu trữ**, **vùng địa chỉ được thiết lập** và **bộ nhớ thực sự được sử dụng trong lúc chạy**. Sau khi nạp, stack, heap, thư viện, ánh xạ động và mã do engine tạo ra có thể làm trạng thái runtime khác rất xa hình ảnh tĩnh của tệp ban đầu.
