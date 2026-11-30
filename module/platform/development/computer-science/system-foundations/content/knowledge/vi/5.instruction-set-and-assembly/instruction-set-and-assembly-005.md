# Rẽ nhánh, vòng lặp và ánh xạ luồng điều khiển xuống lệnh máy

Một chương trình không chỉ tính toán rồi đi từ lệnh đầu đến lệnh cuối theo một đường thẳng. Nó thường phải lựa chọn giữa nhiều hành động, lặp lại một công việc cho đến khi điều kiện thay đổi, bỏ qua một lượt lặp hoặc thoát khỏi vòng lặp sớm. Trong ngôn ngữ cấp cao, ta viết những cấu trúc quen thuộc như if, else, while, for, do-while, break, continue và switch. CPU không thực thi trực tiếp các từ khóa đó; compiler chuyển chúng thành các lệnh máy như so sánh, kiểm tra bit, cập nhật bộ đếm, rẽ nhánh có điều kiện và rẽ nhánh vô điều kiện.

Hiểu cách ánh xạ này giúp ta đọc assembly, giải thích vì sao một nhánh có thể làm pipeline bị dừng, nhận ra vòng lặp có thể được tối ưu như thế nào và hiểu giới hạn của việc dự đoán nhánh. Bài học sử dụng C và assembly x86-64 kiểu Intel làm ví dụ, đồng thời nhấn mạnh rằng tên lệnh, thanh ghi, cờ và quy ước gọi hàm phụ thuộc kiến trúc tập lệnh (ISA), compiler và ABI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của program counter/instruction pointer trong việc điều khiển luồng thực thi.
2. Phân biệt lệnh rẽ nhánh có điều kiện, rẽ nhánh vô điều kiện, call và return.
3. Mô tả cách phép so sánh cập nhật flags và cách lệnh conditional jump sử dụng các flags đó.
4. Ánh xạ cấu trúc if/else, if lồng nhau và toán tử điều kiện xuống nhánh máy.
5. Ánh xạ while, for, do-while, break và continue thành nhãn, phép kiểm tra và lệnh nhảy.
6. Giải thích short-circuit evaluation của toán tử logic AND/OR.
7. Mô tả cách switch có thể được triển khai bằng chuỗi so sánh, cây quyết định hoặc jump table.
8. Nhận diện các tối ưu vòng lặp như strength reduction, loop-invariant code motion, unrolling và vectorization.
9. Giải thích branch prediction, misprediction và tác động đến pipeline.
10. Dùng GCC, objdump và các tùy chọn compiler để quan sát ánh xạ từ C sang assembly.

## 1. Luồng điều khiển và bộ đếm chương trình

### 1.1. CPU biết lệnh tiếp theo bằng cách nào?

CPU cần biết địa chỉ của lệnh tiếp theo sẽ được lấy và thực thi. Trên nhiều kiến trúc, trạng thái này được giữ trong một thanh ghi kiến trúc gọi là **program counter (PC)** hoặc **instruction pointer (IP)**. Tên cụ thể tùy ISA; trên x86-64 thường gọi là RIP.

Trong trường hợp tuần tự, CPU chuyển sang lệnh kế tiếp theo quy tắc của kiến trúc. Nhưng với một lệnh nhảy, giá trị PC được cập nhật thành địa chỉ đích thay vì tiếp tục theo vị trí kế tiếp thông thường.

~~~text
Luồng tuần tự:

PC ──> Lệnh 1 ──> Lệnh 2 ──> Lệnh 3 ──> Lệnh 4

Luồng có nhánh:

                  ┌── điều kiện đúng ──> Nhãn A
PC ──> kiểm tra ──┤
                  └── điều kiện sai ──> Nhãn B
~~~

Một chương trình có thể được xem như đồ thị điều khiển (control-flow graph – CFG). Mỗi basic block là một đoạn lệnh có một điểm vào và luồng đi ra được xác định ở cuối block. Các cạnh của CFG biểu diễn những khả năng chuyển từ block này sang block khác.

### 1.2. Basic block và control-flow graph

Ví dụ C:

~~~c
if (x > 0) {
    y = x + 1;
} else {
    y = x - 1;
}
z = y * 2;
~~~

Có thể chia thành các block:

- Entry: kiểm tra điều kiện x > 0.
- Then: tính y = x + 1.
- Else: tính y = x - 1.
- Merge: tiếp tục tính z = y * 2.

~~~mermaid
flowchart TD
    A["Entry: kiểm tra x > 0"] --> B{"x > 0?"}
    B -->|Đúng| C["Then: y = x + 1"]
    B -->|Sai| D["Else: y = x - 1"]
    C --> E["Merge: z = y * 2"]
    D --> E
    E --> F["Exit"]
~~~

CFG là công cụ quan trọng trong compiler. Nó hỗ trợ phân tích đường đi, kiểm tra tính khả đạt, tối ưu nhánh, loại mã không thể chạy và sắp xếp lệnh.

### 1.3. Nhãn trong assembly

Assembly thường dùng nhãn để đặt tên cho địa chỉ đích:

~~~asm
    cmp eax, 0
    jle .Lelse
    ; nhánh then
    mov ebx, 1
    jmp .Lend
.Lelse:
    ; nhánh else
    mov ebx, 2
.Lend:
    ; tiếp tục
~~~

Các nhãn như .Lelse và .Lend là tên do assembler/compiler dùng để biểu diễn vị trí. Sau khi hợp dịch và liên kết, nhãn được giải quyết thành địa chỉ hoặc độ lệch phù hợp.

## 2. Phép so sánh, flags và conditional jump

### 2.1. So sánh thường không lưu kết quả Boolean vào thanh ghi

Trong C, biểu thức x < y có giá trị logic đúng hoặc sai. Trong assembly x86, lệnh CMP thường thực hiện phép trừ nội bộ để cập nhật các cờ trạng thái, nhưng không lưu kết quả phép trừ vào toán hạng đích.

Ví dụ:

~~~asm
cmp eax, ebx
jl  .Lless
~~~

CMP cập nhật các flags trong RFLAGS dựa trên kết quả so sánh eax với ebx. JL kiểm tra các cờ để nhảy nếu eax nhỏ hơn ebx theo cách diễn giải số nguyên có dấu.

Một số flags quan trọng trên x86:

- **ZF (Zero Flag):** bật khi kết quả phép toán bằng 0.
- **CF (Carry Flag):** phản ánh carry/borrow theo quy tắc phép toán không dấu.
- **SF (Sign Flag):** phản ánh bit dấu của kết quả.
- **OF (Overflow Flag):** phản ánh tràn số có dấu theo quy tắc kiến trúc.
- **PF (Parity Flag):** phản ánh parity của byte thấp trong một số phép toán.

Không phải mọi lệnh đều cập nhật toàn bộ flags. Cần xem mô tả ISA của lệnh cụ thể.

### 2.2. Có dấu và không dấu khác nhau

Đây là điểm rất quan trọng khi đọc lệnh nhảy. Cùng một mẫu bit có thể được diễn giải như số nguyên có dấu hoặc không dấu. Điều kiện nhỏ hơn/lớn hơn vì thế cần dùng nhóm lệnh phù hợp.

| Ý nghĩa | So sánh có dấu | So sánh không dấu |
| --- | --- | --- |
| Nhỏ hơn | JL | JB |
| Nhỏ hơn hoặc bằng | JLE | JBE |
| Lớn hơn | JG | JA |
| Lớn hơn hoặc bằng | JGE | JAE |
| Bằng | JE / JZ | JE / JZ |
| Khác | JNE / JNZ | JNE / JNZ |

Ví dụ với giá trị 0xFFFFFFFF trong thanh ghi 32 bit:

- Diễn giải có dấu: -1.
- Diễn giải không dấu: 4.294.967.295.

Do đó, điều kiện giá trị nhỏ hơn 1 có kết quả khác nhau tùy kiểu dữ liệu và phép so sánh. Compiler phải chọn nhánh đúng với semantics của C.

### 2.3. Lệnh conditional jump phổ biến

Một số lệnh x86 thường gặp:

| Lệnh | Điều kiện nhảy |
| --- | --- |
| JE / JZ | Bằng / kết quả zero |
| JNE / JNZ | Khác / kết quả khác zero |
| JL / JNGE | Nhỏ hơn có dấu |
| JLE / JNG | Nhỏ hơn hoặc bằng có dấu |
| JG / JNLE | Lớn hơn có dấu |
| JGE / JNL | Lớn hơn hoặc bằng có dấu |
| JB / JC | Nhỏ hơn không dấu / carry |
| JBE | Nhỏ hơn hoặc bằng không dấu |
| JA | Lớn hơn không dấu |
| JAE | Lớn hơn hoặc bằng không dấu |
| JO / JNO | Overflow / không overflow |
| JS / JNS | Sign / không sign |

Tên và semantics ở bảng là của x86. ARM64, RISC-V và các ISA khác có cách biểu diễn điều kiện khác; ví dụ RISC-V thường kết hợp phép so sánh với các lệnh branch như BEQ, BNE, BLT và BGE thay vì dùng một thanh ghi flags chung theo kiểu x86.

### 2.4. So sánh với TEST

Lệnh TEST trên x86 thực hiện AND theo bit để cập nhật flags nhưng không ghi kết quả. Nó thường dùng để kiểm tra một giá trị có bằng zero hay một bit mask có được bật không.

~~~asm
test eax, eax
jz   .Lzero
~~~

Nếu eax bằng 0, phép AND eax với chính nó cho kết quả zero và ZF được bật. Nếu eax khác 0, ZF bị xóa.

Kiểm tra một bit:

~~~asm
test eax, 4
jnz  .Lbit_set
~~~

Nếu bit tương ứng với mask 4 được bật, kết quả AND khác zero và nhánh được thực hiện.

## 3. Rẽ nhánh vô điều kiện và call/return

### 3.1. JMP

JMP chuyển PC đến địa chỉ đích mà không kiểm tra điều kiện:

~~~asm
jmp .Lnext
~~~

Nó thường được dùng để:

- Bỏ qua một nhánh else sau khi nhánh then đã chạy.
- Quay lại đầu vòng lặp.
- Nhảy đến điểm kết thúc chung.
- Triển khai break hoặc continue.
- Chuyển tới một block khác trong CFG.

### 3.2. CALL và RET

CALL chuyển điều khiển tới hàm và lưu thông tin cần thiết để quay lại. Trên x86, lệnh call thường đẩy địa chỉ lệnh tiếp theo lên stack rồi nhảy đến hàm. RET lấy địa chỉ trả về để tiếp tục caller.

~~~asm
call calculate
; tiếp tục tại đây sau khi calculate trả về
~~~

Một lời gọi hàm không giống một nhánh if thông thường: nó tạo một quan hệ gọi/return và thường liên quan đến quy ước truyền tham số, lưu thanh ghi, stack frame và ABI.

Compiler có thể inline hàm, tối ưu tail call hoặc biến đổi cấu trúc gọi hàm; do đó không phải mọi lời gọi hàm trong C đều còn một lệnh CALL trong assembly cuối cùng.

## 4. Ánh xạ if và if-else

### 4.1. If đơn giản

Mã C:

~~~c
if (x == 0) {
    result = 10;
}
use(result);
~~~

Một cách ánh xạ assembly x86-64 minh họa:

~~~asm
    test edi, edi
    jne  .Lafter_if
    mov  DWORD PTR [rbp-4], 10
.Lafter_if:
    ; gọi use hoặc tiếp tục
~~~

Nếu x khác 0, JNE nhảy qua phần thân. Nếu x bằng 0, CPU thực hiện lệnh gán rồi tiếp tục.

Compiler có thể dùng cách khác, chẳng hạn conditional move hoặc tối ưu hóa toàn bộ phép tính, nếu kết quả tương đương.

### 4.2. If-else

Mã C:

~~~c
if (x >= 0) {
    y = x + 1;
} else {
    y = x - 1;
}
~~~

Assembly minh họa:

~~~asm
    test edi, edi
    js   .Lnegative
    lea  eax, [rdi+1]
    jmp  .Ldone
.Lnegative:
    lea  eax, [rdi-1]
.Ldone:
~~~

Giải thích:

1. TEST cập nhật flags theo x.
2. JS nhảy đến nhánh âm nếu SF được bật.
3. Nếu x không âm, tính x + 1.
4. JMP bỏ qua phần nhánh âm.
5. Nhãn Ldone là điểm hợp nhất hai đường điều khiển.

Đây là một ví dụ khái niệm. Compiler có thể chọn CMP/JGE, dùng thanh ghi khác, thay đổi thứ tự nhánh hoặc dùng lệnh không rẽ nhánh.

### 4.3. If lồng nhau

Mã C:

~~~c
if (account_ok) {
    if (balance >= amount) {
        transfer();
    } else {
        report_insufficient();
    }
} else {
    report_invalid_account();
}
~~~

Các điều kiện được kiểm tra theo thứ tự. Nếu account_ok sai, chương trình có thể bỏ qua hoàn toàn việc kiểm tra balance. Nếu đúng, mới kiểm tra điều kiện thứ hai.

~~~mermaid
flowchart TD
    A["Kiểm tra account_ok"] --> B{"Hợp lệ?"}
    B -->|Không| C["report_invalid_account"]
    B -->|Có| D["Kiểm tra balance >= amount"]
    D --> E{"Đủ tiền?"}
    E -->|Có| F["transfer"]
    E -->|Không| G["report_insufficient"]
    C --> H["Tiếp tục"]
    F --> H
    G --> H
~~~

Compiler có thể tạo nhiều nhánh nối tiếp hoặc biến đổi cấu trúc để giảm số nhánh. Việc lựa chọn phụ thuộc xác suất nhánh, kích thước mã, khả năng dự đoán và các tối ưu khác.

### 4.4. Conditional move và code không nhánh

Một biểu thức chọn giá trị:

~~~c
max_value = (a > b) ? a : b;
~~~

Có thể được triển khai bằng nhánh:

~~~asm
    cmp eax, ebx
    jge .La
    mov eax, ebx
.La:
~~~

Hoặc bằng lệnh conditional move như CMOVG/CMOVL trên x86 nếu điều kiện phù hợp. Conditional move tránh thay đổi luồng điều khiển, nhưng vẫn có phụ thuộc dữ liệu và không phải lúc nào cũng nhanh hơn branch prediction tốt.

Compiler quyết định dựa trên target CPU và tối ưu hóa. Không nên viết assembly thủ công chỉ để loại bỏ mọi nhánh; một nhánh dễ dự đoán có thể rẻ hơn một chuỗi lệnh chọn dữ liệu.

## 5. Short-circuit evaluation của AND và OR

### 5.1. AND logic

Trong C, biểu thức a && b chỉ đánh giá b nếu a khác 0. Nếu a bằng 0, kết quả đã chắc chắn false nên b không cần chạy.

~~~c
if (ptr != NULL && ptr->value > 0) {
    process(ptr);
}
~~~

Điều kiện ptr != NULL được kiểm tra trước. Nếu sai, phép dereference ptr->value không được thực hiện.

Luồng điều khiển có thể là:

~~~text
Kiểm tra ptr != NULL
       │
   ┌───┴────┐
   │        │
  Sai      Đúng
   │        │
   ▼        ▼
Bỏ qua   Đọc ptr->value
b          │
           ▼
      Kiểm tra > 0
~~~

Compiler thường triển khai bằng nhánh để bảo toàn việc không đánh giá toán hạng thứ hai khi toán hạng đầu đã quyết định kết quả.

### 5.2. OR logic

Với a || b, nếu a khác 0 thì kết quả đã true và b không được đánh giá. Chỉ khi a bằng 0 mới cần đánh giá b.

~~~c
if (cache_hit() || fetch_from_disk()) {
    use_data();
}
~~~

Nếu cache_hit trả true, fetch_from_disk không được gọi. Đây không chỉ là tối ưu hiệu năng; nó là semantics của ngôn ngữ vì các hàm có thể tạo side effect.

### 5.3. Short-circuit và phép toán bitwise

Cần phân biệt:

- && và ||: toán tử logic có short-circuit, kết quả là 0 hoặc 1 trong C.
- & và |: toán tử bitwise, đánh giá cả hai toán hạng và thao tác trên từng bit.

Thay && bằng & có thể làm chương trình dereference con trỏ null hoặc gọi hàm phụ không mong muốn. Không thay thế chỉ vì muốn “ít nhánh hơn” nếu không chứng minh được tính tương đương.

## 6. Ánh xạ vòng lặp while

### 6.1. while kiểm tra điều kiện trước

Mã C:

~~~c
int i = 0;
while (i < n) {
    sum += a[i];
    i++;
}
~~~

Luồng điều khiển:

~~~mermaid
flowchart TD
    A["Khởi tạo i = 0"] --> B{"i < n?"}
    B -->|Đúng| C["sum += a[i]"]
    C --> D["i++"]
    D --> B
    B -->|Sai| E["Thoát vòng lặp"]
~~~

Một cách triển khai assembly khái quát:

~~~asm
    xor  ecx, ecx
.Lwhile_test:
    cmp  ecx, esi
    jge  .Lwhile_end
    ; đọc a[i], cộng vào sum
    inc  ecx
    jmp  .Lwhile_test
.Lwhile_end:
~~~

Điều kiện được kiểm tra trước mỗi lượt. Nếu n <= 0 trong ví dụ kiểu số nguyên có dấu, thân vòng lặp không chạy.

### 6.2. Vòng lặp có thể không chạy lần nào

Khác với do-while, while có thể không thực hiện thân vòng lặp nếu điều kiện ban đầu sai. Điều này quan trọng khi ánh xạ sang assembly: nhánh đầu tiên có thể đi thẳng đến nhãn kết thúc.

### 6.3. Loop back-edge

Cạnh điều khiển từ cuối thân vòng lặp quay về phần kiểm tra hoặc đầu vòng lặp gọi là back-edge. Compiler và CPU quan tâm back-edge vì vòng lặp thường được thực hiện nhiều lần, và branch predictor có thể học mẫu nhánh lặp lại.

## 7. Ánh xạ for

### 7.1. Cấu trúc for

Trong C:

~~~c
for (init; condition; update) {
    body;
}
~~~

Thứ tự logic:

1. init chạy một lần trước vòng lặp.
2. condition được kiểm tra trước mỗi lượt.
3. Nếu condition đúng, body chạy.
4. update chạy sau body.
5. Quay lại condition.

Ví dụ:

~~~c
for (int i = 0; i < 5; ++i) {
    print_value(i);
}
~~~

Tương đương về luồng điều khiển với:

~~~c
int i = 0;
while (i < 5) {
    print_value(i);
    ++i;
}
~~~

Sự tương đương này giả định phần init, condition và update giữ đúng thứ tự đánh giá; với các biểu thức có side effect, cần bảo toàn semantics.

### 7.2. Ánh xạ assembly

~~~asm
    mov  ecx, 0
.Lfor_test:
    cmp  ecx, 5
    jge  .Lfor_end
    ; body: print_value(i)
    inc  ecx
    jmp  .Lfor_test
.Lfor_end:
~~~

Lệnh INC cập nhật bộ đếm. CMP kiểm tra điều kiện. JGE nhảy đến điểm kết thúc khi i >= 5 theo so sánh có dấu. Trong mã thực tế, compiler có thể dùng thanh ghi khác hoặc loại bỏ biến đếm nếu không cần lưu.

### 7.3. for với nhiều biểu thức

C cho phép nhiều biểu thức trong phần init và update, phân tách bằng dấu phẩy. Các biểu thức được đánh giá theo thứ tự quy định. Compiler có thể phân tách chúng thành nhiều lệnh hoặc tối ưu nếu có thể.

Vòng lặp for không nhất thiết là vòng đếm; nó có thể lặp đến khi một điều kiện thay đổi, giống while.

## 8. do-while: kiểm tra điều kiện sau thân

### 8.1. Cấu trúc và luồng điều khiển

Mã C:

~~~c
do {
    read_input();
    process_input();
} while (more_data());
~~~

Thân vòng lặp chạy ít nhất một lần vì điều kiện chỉ được kiểm tra sau thân.

~~~mermaid
flowchart TD
    A["Vào thân vòng lặp"] --> B["read_input / process_input"]
    B --> C{"more_data()?"}
    C -->|Có| A
    C -->|Không| D["Thoát"]
~~~

### 8.2. Assembly khái quát

~~~asm
.Ldo_body:
    ; thân vòng lặp
    call read_input
    call process_input
    call more_data
    test eax, eax
    jne .Ldo_body
~~~

Điểm khác biệt so với while là không có nhánh kiểm tra trước thân. Do đó, kể cả điều kiện ban đầu có thể sai, thân vẫn được thực hiện một lần trước khi kiểm tra.

## 9. break và continue

### 9.1. break thoát khỏi vòng lặp

break chuyển điều khiển tới điểm ngay sau vòng lặp gần nhất đang chứa nó.

~~~c
for (int i = 0; i < n; ++i) {
    if (a[i] == target) {
        found = 1;
        break;
    }
    inspect(a[i]);
}
~~~

Compiler có thể triển khai break bằng nhánh vô điều kiện tới nhãn kết thúc vòng lặp:

~~~asm
    ; kiểm tra a[i] == target
    jne .Lnot_found
    mov found, 1
    jmp .Lloop_end
.Lnot_found:
    ; inspect(a[i])
    ; update và back-edge
.Lloop_end:
~~~

### 9.2. continue bỏ qua phần còn lại của lượt hiện tại

continue chuyển tới điểm bắt đầu lượt tiếp theo. Vị trí đích phụ thuộc loại vòng lặp:

- Với while: quay về kiểm tra condition.
- Với do-while: đi đến phần kiểm tra condition ở cuối.
- Với for: đi đến biểu thức update, sau đó kiểm tra condition.

Ví dụ:

~~~c
for (int i = 0; i < n; ++i) {
    if (a[i] < 0) {
        continue;
    }
    sum += a[i];
}
~~~

continue trong for không được nhảy thẳng về đầu điều kiện nếu làm bỏ qua i++. Nó phải bảo toàn việc thực hiện biểu thức update trước lượt tiếp theo.

### 9.3. break và continue trong vòng lặp lồng nhau

break và continue tác động đến vòng lặp gần nhất bao quanh chúng, trừ khi dùng cơ chế khác như goto hoặc cờ điều khiển. Trong vòng lặp lồng nhau, break ở vòng trong không tự động thoát vòng ngoài.

~~~c
for (int row = 0; row < rows; ++row) {
    for (int col = 0; col < cols; ++col) {
        if (grid[row][col] == target) {
            break;  /* chỉ thoát vòng col */
        }
    }
}
~~~

Nếu cần thoát nhiều tầng, có thể dùng biến cờ, tách hàm hoặc cấu trúc điều khiển khác để mã rõ ràng.

## 10. switch và nhiều nhánh lựa chọn

### 10.1. Chuỗi so sánh

Mã C:

~~~c
switch (command) {
case 1:
    start();
    break;
case 2:
    stop();
    break;
case 3:
    pause_job();
    break;
default:
    invalid_command();
}
~~~

Với ít case hoặc giá trị thưa, compiler có thể tạo chuỗi so sánh và nhảy:

~~~asm
    cmp edi, 1
    je  .Lcase1
    cmp edi, 2
    je  .Lcase2
    cmp edi, 3
    je  .Lcase3
    jmp .Ldefault
~~~

### 10.2. Jump table

Nếu các giá trị case dày và nằm trong một khoảng nhỏ, compiler có thể tạo **jump table**: một bảng chứa địa chỉ hoặc độ lệch của các block đích. Chương trình kiểm tra chỉ số nằm trong phạm vi rồi dùng chỉ số để chọn địa chỉ nhảy.

~~~text
command
   │
   ▼
Kiểm tra min <= command <= max
   │
   ├── ngoài phạm vi ──> default
   │
   ▼
index = command - min
   │
   ▼
jump_table[index]
   │
   ├──> case 0
   ├──> case 1
   ├──> case 2
   └──> case 3
~~~

Jump table có thể giảm số phép so sánh khi có nhiều case liên tiếp, nhưng cần không gian lưu bảng và kiểm tra biên. Với giá trị thưa hoặc số case ít, chuỗi nhánh hoặc cây quyết định có thể tốt hơn.

### 10.3. Fall-through

Trong C, nếu không có break hoặc lệnh điều khiển khác, luồng thực thi có thể đi tiếp từ một case sang case kế tiếp. Đây gọi là fall-through.

~~~c
switch (mode) {
case 1:
case 2:
    handle_basic();
    break;
case 3:
    handle_advanced();
    break;
default:
    handle_default();
}
~~~

Ở đây case 1 và case 2 dùng chung phần thân. Fall-through có thể được dùng có chủ ý, nhưng dễ gây lỗi nếu quên break. Trong C hiện đại, có thể dùng chú thích hoặc thuộc tính phù hợp compiler để thể hiện fall-through có chủ ý; cú pháp phụ thuộc chuẩn/ngôn ngữ.

### 10.4. switch không phải lúc nào cũng là jump table

Compiler chọn cách triển khai dựa trên số lượng case, mật độ giá trị, kích thước mã, profile và kiến trúc đích. Đọc source code không đủ để kết luận chắc chắn assembly sẽ có jump table.

## 11. Short-circuit, điều kiện ghép và CFG

### 11.1. Điều kiện AND có thể tạo nhiều block

Ví dụ:

~~~c
if (user != NULL && user->enabled && quota > 0) {
    serve_request(user);
}
~~~

Compiler có thể tạo chuỗi kiểm tra:

1. Nếu user == NULL, nhảy đến block bỏ qua.
2. Nếu user->enabled sai, nhảy đến block bỏ qua.
3. Nếu quota <= 0, nhảy đến block bỏ qua.
4. Chỉ khi mọi điều kiện đúng mới gọi serve_request.

Cách này bảo đảm không truy cập user->enabled khi user null và giữ short-circuit semantics.

### 11.2. Điều kiện OR

Với:

~~~c
if (is_cached() || fetch_remote()) {
    use_result();
}
~~~

Nếu is_cached trả true, fetch_remote không được gọi. Compiler có thể nhảy thẳng tới phần thân. Nếu false, mới gọi fetch_remote và kiểm tra kết quả.

### 11.3. Phiên bản SSA và phi node

Compiler thường chuyển mã sang dạng trung gian như Static Single Assignment (SSA), trong đó mỗi biến được gán một lần. Khi hai nhánh gán các giá trị khác nhau rồi hợp nhất, compiler dùng phi node để chọn giá trị theo predecessor block.

Ví dụ:

~~~c
if (condition) {
    value = left;
} else {
    value = right;
}
use(value);
~~~

Trong IR có thể biểu diễn khái niệm:

~~~text
then_block:
    goto merge

else_block:
    goto merge

merge:
    value_merged = phi(left from then_block,
                       right from else_block)
    call use(value_merged)
~~~

Phi node là cấu trúc IR, không phải một lệnh CPU bắt buộc. Khi sinh mã máy, compiler có thể dùng thanh ghi, move, conditional move hoặc nhánh để thực hiện việc chọn giá trị.

## 12. Tối ưu vòng lặp

### 12.1. Loop-invariant code motion

Nếu một biểu thức không thay đổi trong các lượt lặp, compiler có thể đưa phép tính ra ngoài vòng lặp.

~~~c
for (int i = 0; i < n; ++i) {
    out[i] = in[i] * (width * scale);
}
~~~

Nếu width và scale không đổi trong vòng lặp, phép nhân width * scale có thể được tính một lần trước vòng lặp:

~~~c
int factor = width * scale;
for (int i = 0; i < n; ++i) {
    out[i] = in[i] * factor;
}
~~~

Biến đổi chỉ hợp lệ nếu không làm thay đổi semantics, bao gồm side effect, overflow theo ngôn ngữ, volatile và các quy tắc quan sát khác.

### 12.2. Strength reduction

Strength reduction thay một phép toán tương đối tốn kém bằng phép toán đơn giản hơn khi có thể. Ví dụ, thay tính địa chỉ i * 4 ở mỗi lượt bằng cách tăng con trỏ thêm 4 byte.

~~~c
for (int i = 0; i < n; ++i) {
    sum += a[i];
}
~~~

Compiler có thể dùng addressing mode có scale hoặc duy trì pointer tăng dần. Không nên mặc định phép nhân luôn chậm; CPU hiện đại có lệnh nhân nhanh và compiler chọn theo target.

### 12.3. Loop unrolling

Loop unrolling mở rộng thân vòng lặp để thực hiện nhiều iteration trong một lượt:

~~~c
for (int i = 0; i < n; i += 4) {
    sum += a[i];
    sum += a[i + 1];
    sum += a[i + 2];
    sum += a[i + 3];
}
~~~

Lợi ích có thể gồm giảm chi phí kiểm tra nhánh và tăng cơ hội ILP/vectorization. Chi phí có thể gồm tăng kích thước mã, register pressure và xử lý phần dư phức tạp hơn.

### 12.4. Vectorization và reduction

Một vòng lặp độc lập trên từng phần tử có thể được vector hóa. Vòng lặp tính tổng có reduction cần kết hợp tổng cục bộ của các lane hoặc các accumulator.

~~~c
long sum = 0;
for (int i = 0; i < n; ++i) {
    sum += values[i];
}
~~~

Compiler có thể dùng nhiều accumulator hoặc vector instruction rồi cộng ngang (horizontal reduction). Với số thực dấu phẩy động, việc thay đổi thứ tự cộng có thể làm kết quả khác do phép cộng floating-point không kết hợp tuyệt đối. Compiler cần tuân thủ các cờ và quy tắc floating-point được bật.

### 12.5. Loop interchange và locality

Với vòng lặp lồng nhau trên mảng hai chiều, thứ tự duyệt ảnh hưởng locality. Trong C, mảng hai chiều dạng row-major, phần tử cùng hàng nằm liên tiếp.

~~~c
for (int row = 0; row < rows; ++row) {
    for (int col = 0; col < cols; ++col) {
        sum += matrix[row][col];
    }
}
~~~

Duyệt theo hàng thường tận dụng locality tốt hơn so với duyệt theo cột trên layout row-major. Loop interchange đổi thứ tự vòng lặp có thể cải thiện cache behavior nếu không làm thay đổi semantics và dependency.

## 13. Branch prediction và chi phí nhánh

### 13.1. Vì sao CPU phải dự đoán?

Trong pipeline sâu, CPU muốn tiếp tục lấy và giải mã lệnh trước khi biết chắc nhánh có được thực hiện hay không. Branch predictor dự đoán hướng đi để giữ pipeline hoạt động.

Nếu dự đoán đúng, CPU có thể tiếp tục công việc đã suy đoán. Nếu sai, các lệnh trên đường sai bị loại bỏ và CPU phải nạp đường đúng. Việc này gây branch misprediction penalty.

### 13.2. Nhánh dễ và khó dự đoán

Ví dụ nhánh trong vòng lặp:

~~~c
for (int i = 0; i < n; ++i) {
    if (i < n - 1) {
        process(a[i]);
    }
}
~~~

Điều kiện gần như luôn đúng rồi sai ở lượt cuối, thường có mẫu dễ dự đoán.

Ngược lại:

~~~c
if (random_data[i] & 1) {
    sum_a += values[i];
} else {
    sum_b += values[i];
}
~~~

Nếu bit gần ngẫu nhiên, hướng nhánh khó dự đoán hơn. Tuy nhiên, compiler có thể chuyển một số dạng thành thao tác không nhánh hoặc vector mask; kết quả phụ thuộc workload và target.

### 13.3. Branchless không phải lúc nào cũng tốt

Có thể dùng phép toán mask hoặc conditional move để tránh branch. Nhưng branchless code có thể thực hiện nhiều phép tính hơn, tạo dependency dài hơn hoặc tăng áp lực thanh ghi. Một nhánh được dự đoán tốt có thể nhanh hơn.

Hãy benchmark trên dữ liệu đại diện và xem performance counter về branch instructions, branch misses và cycles nếu nền tảng hỗ trợ.

### 13.4. Branch hint và profile-guided optimization

Một số compiler hỗ trợ builtin hoặc thuộc tính để gợi ý nhánh thường đúng, nhưng hint sai có thể làm mã kém hiệu quả. Profile-guided optimization (PGO) dùng dữ liệu chạy thực tế để compiler tối ưu đường nóng, bố trí block và quyết định inline/vectorization.

PGO cần profile đại diện cho workload sản xuất; nếu dữ liệu huấn luyện khác xa dữ liệu thực tế, kết quả tối ưu có thể không tốt.

## 14. Quan sát compiler tạo ra lệnh gì

### 14.1. Ví dụ C tổng hợp

Lưu thành control_flow.c:

~~~c
#include <stddef.h>

int classify_and_sum(const int *values, size_t n, int limit) {
    int sum = 0;

    for (size_t i = 0; i < n; ++i) {
        int value = values[i];

        if (value < 0) {
            continue;
        }

        if (value > limit) {
            break;
        }

        sum += value;
    }

    return sum;
}
~~~

Hàm này có:

- Vòng for với điều kiện i < n.
- continue để bỏ qua số âm và đi tới bước tăng i.
- break để thoát khi giá trị vượt limit.
- Nhánh if để chọn đường điều khiển.
- Phép cộng tích lũy.

### 14.2. Tạo assembly và xem disassembly

Với GCC trên x86-64:

~~~sh
gcc -O0 -S -masm=intel control_flow.c -o control_flow_O0.s
gcc -O2 -S -masm=intel control_flow.c -o control_flow_O2.s

gcc -O2 -c control_flow.c -o control_flow.o
objdump -drwC -Mintel control_flow.o
~~~

- -O0 giảm tối ưu để dễ quan sát cấu trúc gần source hơn.
- -O2 bật nhiều tối ưu thông dụng.
- -S dừng ở assembly.
- -masm=intel chọn cú pháp Intel cho GCC trên x86.
- objdump -d/-r hiển thị lệnh và thông tin relocation.

Assembly -O0 thường có nhiều load/store qua stack và nhánh rõ ràng. Bản -O2 có thể dùng thanh ghi, đổi thứ tự kiểm tra, gộp nhánh hoặc thay vòng lặp bằng cấu trúc khác.

### 14.3. Xem báo cáo tối ưu hóa

GCC có thể phát báo cáo vectorization hoặc optimization tùy chọn:

~~~sh
gcc -O2 -fopt-info-optimized -c control_flow.c
gcc -O2 -fdump-tree-cfg -c control_flow.c
~~~

Tùy phiên bản GCC, tên file dump và chi tiết báo cáo có thể khác. Clang cũng có tùy chọn optimization remarks để xem loop vectorizer hoặc các phép biến đổi.

Không nên phụ thuộc vào một đoạn assembly cố định trong tài liệu học vì compiler version, flags, kiến trúc và ABI có thể làm kết quả thay đổi. Mục tiêu là nhận diện mẫu lệnh và hiểu semantics.

## 15. Khác biệt giữa các ISA

### 15.1. x86-64

x86 có các nhóm lệnh:

- CMP/TEST để cập nhật flags.
- Jcc để nhảy theo điều kiện.
- JMP để nhảy vô điều kiện.
- CALL/RET cho gọi và trả về.
- CMOVcc để chọn giá trị có điều kiện.

Ví dụ:

~~~asm
cmp eax, ebx
jl  .Lless
~~~

### 15.2. ARM64/AArch64

AArch64 có các lệnh so sánh và nhánh có điều kiện như CMP (alias của SUBS với kết quả bỏ đi), B.cond, CBZ/CBNZ và TBZ/TBNZ.

Ví dụ minh họa:

~~~asm
cmp w0, #0
b.lt .Lnegative
~~~

CBZ có thể nhảy nếu thanh ghi bằng zero; TBZ kiểm tra một bit cụ thể. AArch64 dùng condition flags cho một số nhánh, nhưng có thêm dạng branch kiểm tra trực tiếp thanh ghi/bit.

### 15.3. RISC-V

RISC-V không dùng một thanh ghi condition flags chung như x86. Các lệnh branch thường so sánh trực tiếp hai thanh ghi:

~~~asm
beq  a0, zero, .Lzero
blt  a0, a1, .Lless
bge  a0, a1, .Ldone
~~~

Điều này minh họa vì sao khái niệm cấp cao như if vẫn giữ nguyên, nhưng chuỗi lệnh máy phụ thuộc ISA.

## 16. Những lỗi thường gặp khi đọc assembly

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| CMP lưu kết quả trừ vào thanh ghi đích | CMP cập nhật flags; không ghi kết quả vào toán hạng |
| JL và JB giống nhau | JL dùng so sánh có dấu; JB dùng so sánh không dấu |
| Mỗi if luôn tạo đúng một conditional jump | Compiler có thể dùng nhiều nhánh, conditional move, mask hoặc loại bỏ nhánh |
| Mỗi vòng for có một lệnh JMP cố định | Compiler có thể biến đổi, unroll, vectorize hoặc loại bỏ vòng lặp |
| continue luôn nhảy về điều kiện | Với for, continue phải đi qua phần update trước khi kiểm tra lại |
| switch luôn dùng jump table | Có thể dùng chuỗi so sánh, cây quyết định hoặc jump table |
| Branchless luôn nhanh hơn | Hiệu năng phụ thuộc predictor, dependency và số lệnh thực hiện |
| Một lệnh C tương ứng một lệnh máy | Compiler có thể tạo nhiều lệnh hoặc tối ưu loại bỏ hoàn toàn |
| Interrupt và branch là cùng một việc | Interrupt là sự kiện bất đồng bộ; branch là lệnh điều khiển luồng |
| Assembly của một compiler là quy tắc của ISA | Assembly là kết quả của compiler; ISA quy định semantics lệnh |

## 17. Bài tập tự kiểm tra

### Bài 1: flags sau CMP

Trong x86, lệnh CMP eax, ebx được theo sau bởi JL. Điều kiện nào khiến nhánh được thực hiện?

**Gợi ý:** JL nhảy khi eax nhỏ hơn ebx theo diễn giải số nguyên có dấu, dựa trên quan hệ giữa SF và OF.

### Bài 2: signed và unsigned

Một thanh ghi 32 bit chứa 0xFFFFFFFF. Giá trị này được hiểu thế nào nếu so sánh có dấu và không dấu?

**Gợi ý:** Có dấu là -1; không dấu là 4.294.967.295. Vì vậy JL và JB có thể cho kết quả khác nhau.

### Bài 3: short-circuit

Với điều kiện ptr != NULL && ptr->value > 0, vì sao compiler phải giữ thứ tự kiểm tra phù hợp?

**Gợi ý:** Nếu ptr null, toán hạng bên phải không được đánh giá. Đổi thứ tự có thể dereference con trỏ không hợp lệ.

### Bài 4: while và do-while

Nếu điều kiện ban đầu sai, vòng while và do-while thực hiện thân bao nhiêu lần?

**Gợi ý:** while thực hiện 0 lần; do-while thực hiện ít nhất 1 lần rồi mới kiểm tra điều kiện.

### Bài 5: continue trong for

Trong for (i = 0; i < n; ++i), continue chuyển tới đâu?

**Gợi ý:** Tới phần update ++i, sau đó quay lại kiểm tra i < n.

### Bài 6: break trong vòng lặp lồng nhau

Một break nằm trong vòng for bên trong. Nó thoát bao nhiêu vòng?

**Gợi ý:** Chỉ thoát vòng lặp gần nhất bao quanh nó; vòng ngoài tiếp tục nếu luồng điều khiển còn ở trong vòng ngoài.

### Bài 7: switch và jump table

Một switch có 100 case liên tiếp từ 0 đến 99. Vì sao compiler có thể chọn jump table?

**Gợi ý:** Các giá trị dày và liên tiếp giúp ánh xạ chỉ số trực tiếp tới địa chỉ đích; cần kiểm tra biên và chấp nhận chi phí lưu bảng.

### Bài 8: branch prediction

Một vòng lặp chạy 10.000 lần và điều kiện chỉ sai ở lượt cuối. Vì sao predictor thường xử lý tốt hơn một nhánh có dữ liệu ngẫu nhiên?

**Gợi ý:** Mẫu nhánh gần như luôn đúng rồi sai một lần có tính lặp và dễ học; nhánh ngẫu nhiên khó dự đoán hơn.

### Bài 9: đọc assembly

Một đoạn x86 có CMP, JNE, phần thân và JMP quay lại nhãn kiểm tra. Cấu trúc cấp cao nào có thể tạo ra mẫu này?

**Gợi ý:** Một vòng lặp như while hoặc for, trong đó CMP kiểm tra điều kiện, JNE chọn đường tiếp tục và JMP tạo back-edge.

### Bài 10: tối ưu vòng lặp

Một phép nhân hằng số được thực hiện ở mọi lượt lặp dù toán hạng không đổi. Compiler có thể áp dụng tối ưu nào?

**Gợi ý:** Loop-invariant code motion có thể đưa phép tính ra ngoài vòng lặp; strength reduction cũng có thể thay một số phép tính bằng cập nhật đơn giản hơn nếu tương đương.

## 18. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Program counter / instruction pointer** | Trạng thái xác định địa chỉ lệnh tiếp theo |
| **Control-flow graph (CFG)** | Đồ thị biểu diễn các block và đường chuyển điều khiển |
| **Basic block** | Đoạn lệnh có một điểm vào và luồng ra được xác định |
| **CMP / TEST** | Lệnh x86 cập nhật flags để hỗ trợ kiểm tra điều kiện |
| **Condition flags** | Các cờ trạng thái như ZF, CF, SF, OF |
| **Conditional jump** | Nhảy nếu điều kiện flags/thanh ghi thỏa mãn |
| **Unconditional jump** | Nhảy không cần kiểm tra điều kiện |
| **CALL / RET** | Gọi hàm và quay về caller |
| **Short-circuit** | Dừng đánh giá toán hạng logic khi kết quả đã xác định |
| **Back-edge** | Cạnh CFG quay lại phần trước, thường tạo vòng lặp |
| **Loop invariant** | Biểu thức/giá trị không đổi qua các lượt lặp |
| **Loop unrolling** | Mở rộng thân vòng lặp để xử lý nhiều iteration mỗi lượt |
| **Strength reduction** | Thay phép toán bằng phép toán đơn giản hơn khi tương đương |
| **Jump table** | Bảng địa chỉ/độ lệch dùng để chọn nhánh đích |
| **Fall-through** | Tiếp tục chạy sang case kế tiếp trong switch |
| **Branch predictor** | Phần cứng dự đoán hướng nhánh |
| **Misprediction** | Dự đoán sai khiến CPU loại bỏ công việc trên đường suy đoán |
| **Conditional move** | Chọn giá trị theo điều kiện mà không đổi luồng điều khiển |
| **SSA / phi node** | Dạng IR mỗi biến được gán một lần / nút hợp nhất giá trị từ nhiều nhánh |

Rẽ nhánh và vòng lặp là cách chương trình biểu diễn lựa chọn và lặp lại công việc; ở mức máy, chúng trở thành thao tác cập nhật PC, kiểm tra flags hoặc thanh ghi, và chuyển đến nhãn khác. Compiler có thể thay đổi cấu trúc nhưng phải bảo toàn semantics, bao gồm thứ tự đánh giá, short-circuit và tác dụng của break/continue. Khi đọc assembly, hãy lần theo **điểm kiểm tra, điều kiện nhảy, nhãn đích và back-edge**; khi tối ưu, hãy đo branch miss, locality và chi phí lệnh thay vì mặc định ít nhánh hoặc ít dòng assembly hơn luôn nhanh hơn.
