# Đọc hợp ngữ đơn giản từ mã nguồn và kết quả giải mã lệnh

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối cách máy tính biểu diễn dữ liệu, thực thi lệnh trên CPU, quản lý bộ nhớ và chạy chương trình qua các lớp phần mềm. Bài này thuộc chương **Tập lệnh và hợp ngữ**: mục tiêu là lần theo một đoạn mã nguồn đơn giản để hiểu trình biên dịch biến nó thành hợp ngữ như thế nào, rồi đọc kết quả giải mã các byte máy để nhận ra lệnh CPU thực sự thực hiện.

## 1. Ba cách nhìn vào cùng một chương trình

Một chương trình có thể được quan sát ở ba mức gần nhau:

1. **Mã nguồn** mô tả ý định của người lập trình bằng ngôn ngữ như C. Tên biến, biểu thức `if`, vòng lặp và lời gọi hàm giúp con người diễn đạt vấn đề.
2. **Hợp ngữ (assembly)** biểu diễn các thao tác ở mức tập lệnh của một kiến trúc CPU. Nó cho thấy các thanh ghi, phép tính, truy cập bộ nhớ và lệnh rẽ nhánh mà CPU có thể thực hiện.
3. **Mã máy (machine code)** là chuỗi byte mã hóa các lệnh. Trình giải mã (disassembler) đọc byte trong tệp thực thi hoặc tệp đối tượng và hiển thị lại chúng dưới dạng hợp ngữ.

Ví dụ, phép cộng `a + b` trong mã C có thể trở thành một lệnh `add` sau khi trình biên dịch chọn thanh ghi phù hợp. Lệnh `add` lại được mã hóa thành một dãy byte theo quy tắc của kiến trúc CPU. Vì vậy, hợp ngữ và kết quả disassembly là hai cách biểu diễn dễ đọc hơn của những lệnh máy, còn mã nguồn thể hiện ý nghĩa ở mức trừu tượng cao hơn.

Quá trình thường gặp với chương trình C gồm tiền xử lý, biên dịch, hợp dịch và liên kết. Trình biên dịch chuyển mã nguồn thành hợp ngữ hoặc một biểu diễn trung gian rồi chọn lệnh máy; assembler mã hóa hợp ngữ thành mã máy trong tệp đối tượng; linker kết hợp các phần cần thiết để tạo chương trình có thể nạp và chạy. Disassembler đi theo chiều quan sát ngược: lấy byte mã máy và diễn giải chúng thành các lệnh hợp ngữ. Kết quả giải mã không khôi phục chính xác mã nguồn ban đầu, vì tên biến, chú thích và nhiều cấu trúc cấp cao có thể đã biến mất.

## 2. Đọc một dòng hợp ngữ

Một lệnh hợp ngữ thường có dạng:

```asm
mnemonic operand_1, operand_2
```

`mnemonic` là tên thao tác, chẳng hạn `mov`, `add`, `sub`, `cmp`, `test`, `jmp` hoặc `ret`. Các toán hạng có thể là thanh ghi, hằng số, địa chỉ bộ nhớ hoặc nhãn. Trong cú pháp Intel dùng ở các ví dụ dưới đây, toán hạng đích thường đứng trước toán hạng nguồn:

```asm
mov eax, 5                 ; ghi giá trị tức thời 5 vào EAX
mov eax, DWORD PTR [rbx+8] ; đọc 4 byte từ địa chỉ RBX + 8 vào EAX
add eax, esi               ; cộng ESI vào EAX, kết quả nằm trong EAX
```

Một số thành phần cần nhận diện:

| Thành phần | Cách đọc | Ví dụ |
|---|---|---|
| Thanh ghi | Vùng lưu trữ nhỏ, tốc độ cao bên trong CPU | `eax`, `rdi`, `rsp` |
| Hằng số tức thời (immediate) | Giá trị được mã hóa ngay trong lệnh | `5`, `0x20` |
| Toán hạng bộ nhớ | Giá trị được đọc hoặc ghi tại địa chỉ trong ngoặc vuông | `[rbx+8]` |
| Nhãn (label) | Tên một vị trí trong đoạn mã, thường là đích rẽ nhánh | `.Lloop`, `.Ldone` |
| Mnemonic | Tên thao tác mà lệnh yêu cầu CPU thực hiện | `mov`, `add`, `jle` |

Tên thanh ghi thường gợi ý độ rộng dữ liệu trên x86-64: `rax` là 64 bit, `eax` là 32 bit, `ax` là 16 bit và `al` là 8 bit thấp. Ghi vào một thanh ghi 32 bit như `eax` trên x86-64 cũng đặt 32 bit cao của `rax` về 0. Các chỉ định `BYTE PTR`, `WORD PTR`, `DWORD PTR` và `QWORD PTR` lần lượt cho biết toán hạng bộ nhớ có độ rộng 1, 2, 4 và 8 byte.

Không phải lệnh nào có toán hạng trông giống địa chỉ cũng đọc bộ nhớ. Chẳng hạn, `lea eax, [rdi+4]` tính biểu thức địa chỉ `rdi + 4` rồi ghi kết quả vào `eax`; bản thân `lea` không tải dữ liệu tại địa chỉ đó. Ngược lại, `mov eax, DWORD PTR [rdi+4]` đọc 4 byte từ bộ nhớ.

## 3. Ví dụ: lần từ mã C sang hợp ngữ

Xét hàm C sau:

```c
int sum_positive(int a, int b) {
    int sum = a + b;
    if (sum <= 0) {
        return 0;
    }
    return sum;
}
```

Hàm tính tổng hai số nguyên. Nếu tổng không dương thì trả về 0; nếu tổng dương thì trả về tổng. Giả sử phép cộng không gây tràn số nguyên có dấu, và chương trình được biên dịch cho x86-64 theo System V ABI thường dùng trên Linux. Với quy ước gọi hàm này, hai tham số nguyên đầu tiên được truyền trong `edi` và `esi`, còn giá trị nguyên trả về nằm trong `eax`.

Một dạng hợp ngữ minh họa có thể là:

```asm
sum_positive:
    mov eax, edi        ; EAX = a
    add eax, esi        ; EAX = a + b
    test eax, eax       ; kiểm tra tổng có bằng 0 hay không
    jle .Lzero          ; nếu tổng <= 0 thì chuyển đến .Lzero
    ret                 ; trả về giá trị đang có trong EAX
.Lzero:
    xor eax, eax        ; đặt EAX = 0
    ret                 ; trả về 0
```

Có thể đọc từng phần theo thứ tự thực thi:

- `mov eax, edi` sao chép giá trị tham số `a` từ `edi` sang `eax`. Biến `sum` trong mã nguồn chưa chắc có một ô nhớ riêng; trình biên dịch có thể giữ giá trị của nó trong thanh ghi.
- `add eax, esi` cộng tham số `b` vào `eax`. Sau lệnh này, `eax` chứa tổng.
- `test eax, eax` thực hiện phép AND giữa `eax` với chính nó chỉ để cập nhật các cờ trạng thái của CPU. Nó không lưu kết quả AND vào một toán hạng. Với cách dùng này, cờ ZF cho biết tổng có bằng 0 hay không.
- `jle .Lzero` là lệnh nhảy có điều kiện. `jle` kiểm tra điều kiện nhỏ hơn hoặc bằng theo so sánh số có dấu; nếu điều kiện đúng, CPU chuyển tới nhãn `.Lzero`. Cờ trạng thái được thiết lập bởi lệnh `test` ngay trước đó.
- Nếu điều kiện sai, CPU đi tiếp tới `ret`. Lệnh này kết thúc hàm và trả về giá trị trong thanh ghi trả về.
- Nếu điều kiện đúng, luồng thực thi tới `.Lzero`. `xor eax, eax` XOR thanh ghi với chính nó để tạo giá trị 0, sau đó `ret` trả về 0.

Ví dụ này cho thấy một cấu trúc `if` trong C có thể trở thành phép kiểm tra cờ và một lệnh nhảy. Một trình biên dịch khác hoặc một mức tối ưu hóa khác có thể tạo ra chuỗi lệnh khác nhưng vẫn giữ nguyên hành vi quan sát được của chương trình.

## 4. Đọc kết quả disassembly

Khi giải mã mã máy, công cụ thường hiển thị địa chỉ hoặc độ lệch, các byte mã hóa và lệnh hợp ngữ tương ứng. Với ví dụ trên, một đoạn disassembly minh họa có thể trông như sau:

```text
độ lệch   byte mã máy   lệnh
0000      89 f8         mov eax, edi
0002      01 f0         add eax, esi
0004      85 c0         test eax, eax
0006      7e 01         jle 0009
0008      c3            ret
0009      31 c0         xor eax, eax
000b      c3            ret
```

Mỗi dòng ghép ba thông tin khác nhau:

- **Độ lệch** cho biết vị trí của byte đầu tiên của lệnh trong vùng mã đang hiển thị. Địa chỉ thực tế có thể khác tùy cách nạp chương trình và công cụ.
- **Byte mã máy** là cách mã hóa lệnh theo kiến trúc. Ví dụ `89 f8` được giải mã thành `mov eax, edi` trong ngữ cảnh x86-64 này.
- **Lệnh hợp ngữ** là cách công cụ trình bày ý nghĩa của các byte đó. Nhãn có thể được công cụ hiển thị bằng địa chỉ đích thay vì tên `.Lzero` ban đầu.

Ở dòng `jle`, byte `7e` mã hóa dạng nhảy có điều kiện ngắn `jle`, còn byte `01` là độ dịch tương đối. Với lệnh nhảy tương đối này, CPU cộng độ dịch vào địa chỉ của lệnh kế tiếp: lệnh bắt đầu ở độ lệch `0006`, dài 2 byte, nên địa chỉ kế tiếp là `0008`; cộng thêm `1` sẽ tới `0009`, đúng vị trí lệnh `xor eax, eax`. Đây là lý do đích nhảy trong disassembly có thể được hiển thị dưới dạng địa chỉ hoặc nhãn được suy ra.

Địa chỉ, cách đặt nhãn, cách viết byte và định dạng cột phụ thuộc công cụ cùng tệp đầu vào. Điều quan trọng là đọc chúng theo quan hệ: CPU bắt đầu tại địa chỉ nào, byte nào tạo thành một lệnh, lệnh đó thao tác trên toán hạng nào và luồng thực thi tiếp tục ở đâu.

## 5. Nhận diện phép tính, điều kiện và vòng lặp

Một số mẫu lệnh thường gặp giúp liên hệ hợp ngữ với cấu trúc trong mã nguồn:

| Ý định trong mã nguồn | Lệnh thường gặp | Ý nghĩa khi đọc |
|---|---|---|
| Gán hoặc sao chép giá trị | `mov` | Chuyển dữ liệu giữa thanh ghi, hằng số và bộ nhớ |
| Cộng hoặc trừ | `add`, `sub`, `inc`, `dec` | Tính toán số học; một số lệnh đồng thời cập nhật cờ |
| So sánh | `cmp` | Cập nhật cờ như phép trừ nhưng không giữ lại kết quả phép trừ |
| Kiểm tra bit hoặc giá trị 0 | `test` | Cập nhật cờ theo phép AND mà không lưu kết quả |
| Nhảy vô điều kiện | `jmp` | Chuyển luồng thực thi tới địa chỉ hoặc nhãn đích |
| Nhảy có điều kiện | `je`, `jne`, `jl`, `jle`, `jg`, `jge` | Chuyển luồng tùy theo các cờ trạng thái |
| Gọi hàm và trở về | `call`, `ret` | Chuyển sang hàm khác và quay lại vị trí sau lời gọi |

Ví dụ, cấu trúc `if (x == 0)` thường được triển khai bằng `cmp` hoặc `test`, tiếp theo là một nhánh như `je` hoặc `jne`. Vòng lặp thường có nhãn đánh dấu đầu hoặc cuối vòng, lệnh so sánh điều kiện và một lệnh nhảy quay lại. Khi đọc vòng lặp, hãy tìm cả nhánh thoát lẫn nhánh quay lại; chỉ nhìn một lệnh `jmp` riêng lẻ thường chưa đủ để hiểu cấu trúc.

Các hậu tố của lệnh nhảy có điều kiện cần được đọc đúng theo kiểu so sánh. `jl` và `jle` dùng cho so sánh số có dấu; `jb` và `jbe` thường dùng cho so sánh không dấu. Hai nhóm này không thể thay thế tùy ý vì cùng một mẫu bit có thể biểu diễn một số âm theo cách có dấu nhưng lại là một giá trị lớn theo cách không dấu.

## 6. Nhận diện truy cập bộ nhớ

Xét hàm đọc một phần tử trong mảng số nguyên:

```c
int get_element(const int *items, int index) {
    return items[index];
}
```

Trên x86-64 theo System V ABI, một dạng hợp ngữ minh họa là:

```asm
get_element:
    movsxd rsi, esi
    mov eax, DWORD PTR [rdi + rsi*4]
    ret
```

`rdi` chứa địa chỉ đầu mảng và `esi` chứa chỉ số nguyên 32 bit. `movsxd` mở rộng chỉ số có dấu lên 64 bit để dùng trong phép tính địa chỉ. Toán hạng `[rdi + rsi*4]` thể hiện địa chỉ phần tử: địa chỉ đầu mảng cộng chỉ số nhân với 4, vì mỗi phần tử `int` trong ví dụ có kích thước 4 byte. `DWORD PTR` cho biết CPU đọc 4 byte từ địa chỉ đó; kết quả được đặt vào `eax` và trả về.

Khi thấy toán hạng dạng `[base + index*scale + displacement]`, có thể tách nó thành bốn phần: địa chỉ nền (`base`), chỉ số (`index`), hệ số nhân (`scale`, thường là 1, 2, 4 hoặc 8 trên x86) và độ lệch cố định (`displacement`). Cách viết này giúp nhận ra truy cập mảng, trường của cấu trúc và biến cục bộ nằm trên stack. Cần nhớ rằng một địa chỉ được tính ra không tự chứng minh dữ liệu đã được đọc; hãy xem lệnh là `lea` hay một lệnh tải/lưu như `mov`.

## 7. Thanh ghi, stack và lời gọi hàm

Thanh ghi giữ các giá trị CPU đang cần xử lý. Trình biên dịch có thể đặt tham số, kết quả trung gian, bộ đếm vòng lặp hoặc địa chỉ vào thanh ghi. Khi không đủ thanh ghi hoặc khi quy ước gọi hàm yêu cầu, một số giá trị có thể được lưu tạm trên stack.

Trên x86-64, `rsp` thường trỏ tới đỉnh stack. Các lệnh `push` và `pop` thay đổi stack; `call` lưu địa chỉ trở về rồi chuyển tới hàm được gọi; `ret` lấy địa chỉ trở về để tiếp tục thực thi. Một số hàm tạo khung stack bằng cách điều chỉnh `rsp` hoặc lưu `rbp`, nhưng trình biên dịch tối ưu có thể bỏ khung stack riêng. Vì thế, không phải hàm nào cũng có mẫu mở đầu `push rbp; mov rbp, rsp`.

Quy ước gọi hàm (calling convention) xác định cách truyền tham số, nhận kết quả và bảo toàn thanh ghi. Ví dụ ở trên dùng System V ABI: các tham số số nguyên hoặc con trỏ đầu tiên thường đi qua `rdi`, `rsi`, `rdx`, `rcx`, `r8`, `r9`; giá trị nguyên trả về thường nằm trong `eax` hoặc `rax`. Windows x64 dùng nhóm thanh ghi tham số đầu tiên khác (`rcx`, `rdx`, `r8`, `r9`). Vì vậy, trước khi kết luận một thanh ghi đại diện cho tham số nào, cần biết kiến trúc và ABI của chương trình.

## 8. Vì sao hợp ngữ không giống từng dòng mã nguồn?

Không nên kỳ vọng mỗi dòng C tương ứng với đúng một dòng hợp ngữ. Trình biên dịch có thể:

- Giữ biến trong thanh ghi và loại bỏ hoàn toàn tên biến ở mức mã máy.
- Gộp nhiều biểu thức thành một lệnh, hoặc tách một biểu thức thành nhiều lệnh.
- Loại bỏ phép tính không ảnh hưởng kết quả, truyền hằng số trực tiếp hoặc thay phép toán bằng dạng tương đương.
- Thay cấu trúc điều kiện bằng nhánh khác, lệnh chọn có điều kiện hoặc cách bố trí khối mã khác.
- Mở cuộn vòng lặp, sắp xếp lại lệnh hoặc dùng lệnh vector khi bật tối ưu hóa.

Do đó, cùng một mã nguồn có thể tạo ra hợp ngữ khác nhau theo kiến trúc CPU, trình biên dịch, phiên bản trình biên dịch, tùy chọn tối ưu hóa, ABI và ngữ cảnh liên kết. Khi đối chiếu, hãy tập trung vào hành vi và luồng dữ liệu thay vì yêu cầu văn bản hợp ngữ phải giống hệt ví dụ.

## 9. Tạo và xem hợp ngữ, mã máy

Nếu có GCC và công cụ binutils trên môi trường x86, có thể thử quy trình sau với tệp `example.c`:

```bash
# Sinh hợp ngữ Intel syntax, chưa tạo tệp thực thi
gcc -S -O0 -masm=intel example.c -o example.s

# Sinh tệp đối tượng có thông tin gỡ lỗi
gcc -g -O0 -c example.c -o example.o

# Giải mã các lệnh trong tệp đối tượng
objdump -d -Mintel example.o

# Thử hiển thị mã nguồn xen kẽ với hợp ngữ khi có debug information
objdump -d -S -Mintel example.o
```

`-S` yêu cầu GCC dừng ở bước sinh hợp ngữ; `-c` tạo tệp đối tượng mà chưa liên kết thành chương trình hoàn chỉnh; `-g` thêm thông tin phục vụ gỡ lỗi; `objdump -d` giải mã các vùng mã lệnh; `-Mintel` chọn cách trình bày toán hạng theo cú pháp Intel. Có thể đổi `-O0` thành `-O2` để quan sát sự khác biệt do tối ưu hóa. Kết quả thực tế tùy phiên bản công cụ và môi trường đích.

Disassembler phải biết kiến trúc và chế độ giải mã phù hợp. Nếu chọn sai kiến trúc hoặc bắt đầu giải mã từ sai vị trí, các byte có thể bị diễn giải thành những lệnh vô nghĩa. Ngoài ra, tệp đối tượng có thể chứa vùng dữ liệu, ký hiệu chưa liên kết hoặc địa chỉ cần linker/loader hiệu chỉnh; không phải mọi byte trong tệp đều là lệnh CPU sẽ thực thi.

## 10. Quy trình đọc một đoạn disassembly

Khi gặp một đoạn hợp ngữ hoặc disassembly chưa quen, hãy đọc theo trình tự sau:

1. **Xác định môi trường:** kiến trúc CPU, chế độ 32/64 bit, cú pháp Intel hay AT&T, ABI và công cụ đã sinh kết quả.
2. **Tìm ranh giới hàm:** nhận diện nhãn hoặc symbol, điểm bắt đầu, các lệnh `call` và `ret`.
3. **Nhận diện dữ liệu:** xác định tham số có thể nằm ở thanh ghi nào, giá trị trả về nằm ở đâu, thanh ghi nào được dùng làm địa chỉ hoặc bộ đếm.
4. **Theo dõi từng lệnh:** ghi lại thanh ghi nào được đọc, thanh ghi/bộ nhớ nào được ghi và cờ trạng thái nào có thể thay đổi.
5. **Lần theo luồng điều khiển:** theo nhánh có điều kiện, nhánh vô điều kiện và các nhãn đích để dựng lại `if`, `else` hoặc vòng lặp.
6. **Đối chiếu bộ nhớ:** phân tích toán hạng trong ngoặc vuông, kích thước dữ liệu và cách tính địa chỉ.
7. **Kiểm tra kết quả:** dùng mã nguồn, thông tin debug hoặc thử chạy với đầu vào nhỏ để xem cách diễn giải có phù hợp hành vi chương trình không.

Một bảng theo dõi ngắn thường giúp tránh nhầm lẫn:

| Vị trí | Lệnh | Giá trị trước lệnh | Tác động sau lệnh |
|---|---|---|---|
| 0000 | `mov eax, edi` | `edi = a` | `eax = a` |
| 0002 | `add eax, esi` | `eax = a`, `esi = b` | `eax = a + b` |
| 0004 | `test eax, eax` | `eax = a + b` | Cập nhật cờ để kiểm tra tổng |
| 0006 | `jle 0009` | Các cờ từ `test` | Nhảy tới 0009 nếu tổng không dương |

## 11. Những nhầm lẫn thường gặp

- **Cho rằng tên biến C vẫn tồn tại trong mã máy:** tên biến thường chỉ còn trong thông tin debug; mã máy thao tác trên thanh ghi và địa chỉ.
- **Cho rằng `mov` luôn là phép gán biến:** `mov` chỉ chuyển dữ liệu giữa các toán hạng; ý nghĩa ở mức chương trình phụ thuộc dữ liệu đang đại diện cho điều gì.
- **Cho rằng `cmp` lưu kết quả trừ:** `cmp` cập nhật cờ trạng thái để lệnh nhảy tiếp theo kiểm tra, không ghi hiệu vào toán hạng.
- **Nhầm so sánh có dấu và không dấu:** `jl`/`jle` khác `jb`/`jbe`; cần xét kiểu dữ liệu và cách diễn giải giá trị.
- **Cho rằng `lea` đọc bộ nhớ:** `lea` tính địa chỉ hiệu dụng, không tải nội dung tại địa chỉ đó.
- **Cho rằng byte hiển thị là một số nguyên duy nhất:** chúng là mã hóa của các lệnh có ranh giới và độ dài phụ thuộc kiến trúc. Trên x86, lệnh có độ dài thay đổi.
- **Cho rằng disassembly khôi phục chính xác mã nguồn:** nhiều thông tin cấp cao đã mất và tối ưu hóa có thể làm thay đổi cấu trúc.

## 12. Tự kiểm tra cách đọc

Cho đoạn lệnh sau:

```asm
mov eax, edi
cmp eax, 10
jle .Lsmall
mov eax, 10
.Lsmall:
ret
```

Hãy tự trả lời:

1. Sau `mov eax, edi`, giá trị nào được sao chép và nó nằm ở đâu?
2. `cmp eax, 10` có ghi giá trị `eax - 10` vào `eax` không?
3. Khi điều kiện `jle` đúng, CPU có thực hiện lệnh `mov eax, 10` hay bỏ qua nó?
4. Với đầu vào 7 và 15, hàm trả về giá trị nào?

**Gợi ý:** `cmp` chỉ cập nhật cờ; `jle` nhảy khi giá trị được so sánh nhỏ hơn hoặc bằng theo cách có dấu. Với đầu vào 7, nhánh tới `.Lsmall` được thực hiện và giữ nguyên 7. Với đầu vào 15, CPU đi qua `mov eax, 10`, vì vậy giá trị trả về là 10.

Khi đã đọc được thanh ghi, toán hạng bộ nhớ, cờ và nhánh, người học có thể giải thích một đoạn mã máy đơn giản đang lấy dữ liệu ở đâu, biến đổi dữ liệu như thế nào và quyết định bước thực thi tiếp theo ra sao. Đây là nền tảng để liên hệ hoạt động của CPU với mã nguồn, trình biên dịch và các lớp còn lại của hệ thống máy tính.
