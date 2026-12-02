# Chu trình lấy lệnh, giải mã, thực hiện và cập nhật trạng thái

Một chương trình C có thể viết một biểu thức đơn giản như cộng hai số, đọc một phần tử mảng hoặc gọi một hàm. CPU không thực thi trực tiếp cú pháp C. Compiler chuyển chương trình thành các lệnh thuộc kiến trúc tập lệnh (Instruction Set Architecture – ISA), rồi CPU lấy từng lệnh từ bộ nhớ, giải mã ý nghĩa, thực hiện thao tác và cập nhật trạng thái để chương trình tiến triển.

Mô hình cơ bản thường được trình bày qua các giai đoạn **Fetch – Decode – Execute – Memory – Writeback**: lấy lệnh, giải mã, thực hiện, truy cập bộ nhớ và ghi kết quả. Mô hình này giúp hiểu một lệnh cần những gì để hoàn tất. CPU hiện đại có thể chồng lấp nhiều lệnh trong pipeline, chia một lệnh thành nhiều micro-operation, thực thi các lệnh độc lập ngoài thứ tự và dự đoán nhánh. Vì vậy, ở một thời điểm, nhiều lệnh có thể đang ở những giai đoạn khác nhau.

Điều quan trọng là phân biệt **trạng thái kiến trúc** mà chương trình được phép quan sát với **trạng thái vi kiến trúc** dùng để tăng tốc. Thanh ghi tổng quát, bộ đếm lệnh, flags và bộ nhớ tạo nên trạng thái kiến trúc. Pipeline, cache, branch predictor, reorder buffer và các hàng đợi thực thi là những thành phần vi kiến trúc. CPU phải bảo đảm rằng dù bên trong thực hiện phức tạp đến đâu, hành vi quan sát được vẫn tuân theo ISA và các quy tắc bộ nhớ của nền tảng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa chương trình máy, ISA, vi kiến trúc và chu trình thực thi lệnh.
2. Mô tả vai trò của program counter/instruction pointer, register file, control unit, ALU và các đường dữ liệu.
3. Trình bày các bước fetch, decode, execute, memory access và writeback.
4. Theo dõi cách lệnh số học, lệnh load/store và lệnh branch thay đổi trạng thái CPU.
5. Phân biệt cập nhật kết quả trong pipeline đơn giản với retirement/commit trên CPU thực thi ngoài thứ tự.
6. Giải thích pipeline, throughput, latency và các loại hazard.
7. Mô tả forwarding, stall, flush và branch prediction ở mức khái niệm.
8. Phân biệt exception đồng bộ với interrupt bất đồng bộ.
9. Giải thích vì sao CPU cần bảo toàn trạng thái chính xác khi có lỗi hoặc ngắt.
10. Dùng mã C, assembly và disassembly để quan sát các lệnh được thực thi.

## 1. Từ chương trình đến lệnh máy

### 1.1. CPU thực thi ISA

**ISA (Instruction Set Architecture)** định nghĩa giao diện mà phần mềm dùng để điều khiển CPU. ISA quy định:

- Các lệnh mà CPU hỗ trợ và semantics của chúng.
- Các thanh ghi kiến trúc và cách chúng được sử dụng.
- Kiểu dữ liệu, kích thước toán hạng và cách biểu diễn số.
- Các chế độ địa chỉ và cách tính địa chỉ bộ nhớ.
- Quy tắc truy cập bộ nhớ và thứ tự quan sát theo kiến trúc.
- Cơ chế exception, trap và quyền thực thi ở mức kiến trúc.

Ví dụ, lệnh ADD có thể cộng hai toán hạng và ghi kết quả vào thanh ghi đích. Lệnh LOAD đọc dữ liệu từ bộ nhớ vào thanh ghi. Lệnh STORE ghi dữ liệu từ thanh ghi ra bộ nhớ. Lệnh branch có thể thay đổi địa chỉ lệnh tiếp theo nếu điều kiện đúng.

ISA không bắt buộc CPU phải dùng một cấu trúc mạch cụ thể. Hai CPU cùng thực thi một ISA có thể có pipeline, cache, số đơn vị thực thi và khả năng song song khác nhau.

### 1.2. ISA và vi kiến trúc

**Vi kiến trúc (microarchitecture)** là cách một CPU cụ thể hiện thực ISA. Nó mô tả những thành phần và cơ chế nội bộ như:

- Pipeline và độ sâu pipeline.
- Số cổng decode/issue mỗi chu kỳ.
- ALU, FPU và vector execution units.
- Cache L1, L2, L3 và TLB.
- Branch predictor.
- Register renaming, reorder buffer và reservation stations.
- Cơ chế thực thi tuần tự hoặc ngoài thứ tự.

~~~text
Chương trình C
     │
     ▼
Compiler / assembler
     │
     ▼
Mã máy thuộc ISA
     │
     ▼
CPU microarchitecture
     │
     ├── Fetch / Decode
     ├── Execute units
     ├── Cache / TLB / Memory interface
     └── Writeback / Retire
     │
     ▼
Trạng thái kiến trúc mới
~~~

Cùng một chương trình máy có thể chạy trên nhiều vi kiến trúc tương thích ISA. CPU mới có thể thực hiện cùng lệnh nhanh hơn nhờ pipeline rộng hơn, cache lớn hơn hoặc dự đoán nhánh tốt hơn mà không thay đổi semantics của lệnh.

### 1.3. Lệnh máy không nhất thiết tương ứng một dòng C

Một câu lệnh C có thể được compiler chuyển thành một hoặc nhiều lệnh máy. Ngược lại, compiler có thể tối ưu nhiều biểu thức C thành ít lệnh hơn hoặc loại bỏ hoàn toàn công việc nếu kết quả không được quan sát.

Ví dụ:

~~~c
int add_one(int x) {
    return x + 1;
}
~~~

Một cách biểu diễn assembly x86-64 có thể là:

~~~asm
lea eax, [rdi + 1]
ret
~~~

Hoặc compiler có thể dùng ADD. Kết quả phụ thuộc ISA, ABI, compiler, tùy chọn tối ưu và ngữ cảnh gọi hàm. Không nên giả định một câu lệnh C luôn tạo đúng một lệnh máy.

## 2. Trạng thái kiến trúc của CPU

### 2.1. Program counter / instruction pointer

**Program counter (PC)** hoặc **instruction pointer (IP)** biểu diễn vị trí trong luồng lệnh. Trên x86-64, thanh ghi kiến trúc tương ứng thường được gọi là RIP; trên AArch64 và RISC-V, tên PC thường xuất hiện trong tài liệu kiến trúc.

Trong luồng tuần tự, CPU tiếp tục lấy lệnh kế tiếp theo quy tắc ISA. Với branch hoặc jump, địa chỉ tiếp theo được chuyển sang đích nhánh. Với call/return, luồng điều khiển chuyển giữa caller và callee theo quy ước kiến trúc và ABI.

Trên CPU pipeline, cần phân biệt PC của luồng lệnh đang được fetch với trạng thái PC kiến trúc đã được commit. Front-end có thể đi trước bằng cách dự đoán nhánh; nếu dự đoán sai, CPU phải loại bỏ công việc trên đường sai và khôi phục đường thực thi đúng.

### 2.2. Register file

**Register file** là tập các thanh ghi kiến trúc mà lệnh có thể đọc hoặc ghi. Thanh ghi thường có độ trễ thấp hơn truy cập RAM và được dùng để giữ toán hạng, địa chỉ, kết quả trung gian và trạng thái.

Một số nhóm thanh ghi:

- General-purpose registers: số nguyên, địa chỉ và dữ liệu tổng quát.
- Floating-point/vector registers: số thực và dữ liệu SIMD.
- Status/condition flags: kết quả điều kiện như zero, carry, sign hoặc overflow trên ISA có flags.
- Control/system registers: trạng thái điều khiển, đặc quyền và quản lý bộ nhớ.

Số lượng, tên gọi và semantics thanh ghi phụ thuộc ISA. Một số kiến trúc có register file số nguyên và vector tách biệt; một số lệnh có thể dùng thanh ghi đặc biệt theo quy ước ABI.

### 2.3. ALU và các đơn vị thực thi

**ALU (Arithmetic Logic Unit)** thực hiện các phép toán số nguyên và logic như cộng, trừ, AND, OR, XOR, dịch bit và so sánh. CPU còn có thể có:

- FPU cho phép toán dấu phẩy động.
- Vector/SIMD unit cho nhiều phần tử dữ liệu.
- Address Generation Unit (AGU) để tính địa chỉ load/store.
- Branch unit để đánh giá điều kiện và đích nhánh.
- Các đơn vị chuyên dụng khác tùy CPU.

Một lệnh không nhất thiết đi qua mọi đơn vị. Lệnh cộng số nguyên có thể dùng ALU; lệnh load cần AGU và đường truy cập cache/bộ nhớ; lệnh vector dùng vector unit.

### 2.4. Control unit và datapath

**Datapath** là đường đi dữ liệu giữa thanh ghi, ALU, bộ nhớ và các đơn vị thực thi. **Control unit** giải mã lệnh và điều khiển datapath thực hiện thao tác phù hợp.

~~~text
                 ┌──────────────────────┐
                 │     Control Unit     │
                 │ decode / điều khiển  │
                 └──────────┬───────────┘
                            │ control signals
                            ▼
┌────────────┐   operands   ┌────────────┐   result   ┌────────────┐
│ Register   │ ───────────> │ ALU / FPU  │ ─────────> │ Register   │
│ File       │              │ / Vector   │            │ File       │
└─────┬──────┘              └────────────┘            └────────────┘
      │
      │ address / store data
      ▼
┌────────────┐
│ Cache /    │
│ Memory     │
└────────────┘
~~~

Sơ đồ giản lược đường dữ liệu. CPU hiện đại có nhiều cổng đọc/ghi, nhiều execution unit, queue và đường truyền song song hơn nhiều.

### 2.5. Trạng thái kiến trúc và trạng thái vi kiến trúc

Phần mềm quan sát trạng thái kiến trúc: giá trị thanh ghi theo ISA, bộ nhớ, kết quả lệnh và trạng thái exception. Cache line, nội dung branch predictor, vị trí lệnh trong pipeline hoặc dữ liệu trong reorder buffer là trạng thái vi kiến trúc.

CPU có thể thay đổi trạng thái vi kiến trúc trong khi vẫn phải bảo toàn hành vi kiến trúc. Ví dụ, một lệnh được thực thi suy đoán nhưng sau đó bị loại bỏ sẽ không được commit như thể nó đã thực thi chính thức. Các tác động vi kiến trúc như cache timing có thể tạo ra kênh bên và là chủ đề bảo mật riêng, nhưng không thay đổi định nghĩa trạng thái kiến trúc mà ISA công bố.

## 3. Giai đoạn 1: Fetch – lấy lệnh

### 3.1. CPU lấy byte lệnh từ địa chỉ hiện tại

Ở mức khái niệm, fetch gồm:

1. Xác định địa chỉ lệnh cần lấy từ luồng lệnh.
2. Dịch địa chỉ ảo sang địa chỉ vật lý nếu cần.
3. Truy cập instruction cache hoặc tầng bộ nhớ phù hợp.
4. Đưa byte lệnh vào hàng đợi để giải mã.

~~~text
PC / địa chỉ fetch
       │
       ▼
Instruction TLB
       │
       ▼
Instruction cache (I-cache)
       │
       ▼
Fetch buffer / instruction queue
       │
       ▼
Decode
~~~

CPU thường lấy một nhóm byte hoặc một khối cache line, không chỉ đúng một lệnh tại một thời điểm. Front-end có thể chuẩn bị nhiều lệnh liên tiếp để giữ các giai đoạn sau luôn có việc.

### 3.2. Instruction cache

I-cache lưu các cache line chứa mã lệnh gần đây. Nếu lệnh cần lấy đã có trong I-cache, CPU tránh phải truy cập các tầng bộ nhớ chậm hơn. Nếu miss, dữ liệu có thể phải được lấy từ cache cấp thấp hơn hoặc RAM.

Mã chạy lặp lại thường có locality tốt. Một chương trình có code footprint lớn, nhiều nhánh nhảy xa hoặc instruction working set vượt cache có thể gây I-cache miss và làm front-end thiếu lệnh.

### 3.3. TLB và dịch địa chỉ

CPU thường dùng **Instruction TLB (I-TLB)** để cache kết quả dịch địa chỉ ảo của trang chứa mã. Nếu translation có sẵn, CPU có thể tiếp tục truy cập I-cache. Nếu TLB miss, phần cứng hoặc kernel có thể thực hiện page-table walk tùy kiến trúc.

TLB miss không đồng nghĩa chắc chắn có page fault. Nếu page table có mapping hợp lệ nhưng translation chưa nằm trong TLB, hệ thống có thể nạp translation rồi tiếp tục. Page fault xảy ra khi truy cập cần xử lý theo cơ chế exception, ví dụ trang chưa resident, quyền truy cập không hợp lệ hoặc mapping không tồn tại.

### 3.4. Độ dài lệnh và bước sang lệnh tiếp theo

Không phải ISA nào cũng có độ dài lệnh giống nhau:

- x86/x86-64 dùng lệnh có độ dài biến đổi.
- AArch64 dùng lệnh 32 bit cố định.
- RISC-V cơ sở thường dùng lệnh 32 bit; extension compressed cho phép lệnh 16 bit.

Vì vậy, không thể luôn giả định PC tăng 4 byte sau mỗi lệnh. CPU/decoder phải xác định ranh giới lệnh theo ISA. Với nhánh, địa chỉ fetch tiếp theo phụ thuộc đích nhánh thay vì chỉ đi tiếp theo thứ tự byte.

### 3.5. Fetch và branch prediction

Nếu lệnh tiếp theo phụ thuộc một branch chưa được giải quyết, front-end có thể dự đoán hướng nhánh và đích nhánh để tiếp tục fetch. Đây là speculative fetch. Khi dự đoán đúng, CPU tiết kiệm thời gian chờ; khi sai, các lệnh sai đường sẽ bị loại bỏ khỏi pipeline trước khi commit.

## 4. Giai đoạn 2: Decode – giải mã lệnh

### 4.1. Decoder xác định lệnh yêu cầu điều gì

Sau khi lấy byte lệnh, decoder xác định:

- Opcode: loại thao tác.
- Toán hạng nguồn và đích.
- Thanh ghi cần đọc/ghi.
- Kiểu dữ liệu và độ rộng thao tác.
- Chế độ địa chỉ.
- Điều kiện nhánh hoặc cách cập nhật trạng thái.
- Quyền truy cập và các điều kiện đặc biệt theo ISA.

Ví dụ lệnh x86:

~~~asm
add eax, ebx
~~~

Decoder hiểu đây là phép cộng hai thanh ghi 32 bit và ghi kết quả vào EAX. Trên x86, ADD cũng cập nhật một số condition flags theo semantics của lệnh.

Ví dụ RISC-V:

~~~asm
add a0, a1, a2
~~~

Lệnh cộng hai thanh ghi a1 và a2, ghi kết quả vào a0. RISC-V không dùng condition flags chung cho lệnh ADD theo cách x86 thường làm.

### 4.2. Đọc toán hạng

Lệnh có thể lấy toán hạng từ:

- Thanh ghi.
- Immediate value được mã hóa trong lệnh.
- Bộ nhớ thông qua địa chỉ hiệu dụng.
- Một nguồn đặc biệt theo ISA.

Một lệnh như ADD register-register thường đọc hai giá trị từ register file. Lệnh load cần tính địa chỉ và đọc bộ nhớ. Lệnh store cần đọc dữ liệu nguồn và tính địa chỉ đích.

### 4.3. Addressing modes

Một số chế độ địa chỉ phổ biến:

- Register: toán hạng nằm trong thanh ghi.
- Immediate: giá trị được mã hóa trực tiếp trong lệnh.
- Direct/absolute hoặc PC-relative: địa chỉ/độ lệch được mã hóa trong lệnh.
- Base plus offset: địa chỉ = thanh ghi cơ sở + độ lệch.
- Indexed: địa chỉ kết hợp base, index và có thể scale.
- Indirect: thanh ghi hoặc vùng nhớ chứa địa chỉ cần truy cập.

Ví dụ x86-64:

~~~asm
mov eax, DWORD PTR [rdi + rsi*4 + 8]
~~~

Địa chỉ hiệu dụng được tính từ RDI + RSI × 4 + 8; CPU đọc 4 byte tại địa chỉ đó vào EAX. Cú pháp Intel trong ví dụ là của x86; ISA khác có quy tắc mã hóa và addressing mode khác.

### 4.4. Decode thành micro-operations

Một số CPU hiện đại chuyển lệnh ISA thành một hoặc nhiều **micro-operation (µop)** nội bộ. Một lệnh phức tạp có thể được tách thành các thao tác nhỏ hơn để lập lịch trên execution unit.

Một số lệnh đơn giản có thể decode thành một µop; một số lệnh phức tạp cần nhiều µop. Chi tiết phụ thuộc vi kiến trúc và không phải phần mềm nào cũng nhìn thấy. Có CPU hỗ trợ macro-fusion, kết hợp một số mẫu lệnh liên tiếp thành một đơn vị nội bộ để giảm chi phí front-end.

Không nên đồng nhất micro-operation với instruction ISA. ISA định nghĩa hành vi kiến trúc; µop là chi tiết triển khai.

### 4.5. Kiểm tra điều kiện đặc biệt

Trong decode, CPU hoặc các giai đoạn tiếp theo có thể phát hiện điều kiện cần xử lý đặc biệt: opcode không hợp lệ, quyền truy cập không phù hợp, thao tác chia cho zero hoặc các điều kiện exception khác. Thời điểm phát hiện và cách xử lý phụ thuộc lệnh và kiến trúc.

## 5. Giai đoạn 3: Execute – thực hiện thao tác

### 5.1. Phép toán số học và logic

Với lệnh ADD, SUB, AND, OR hoặc XOR, execution unit nhận toán hạng và tính kết quả. Ví dụ:

~~~asm
mov eax, 7
mov ebx, 5
add eax, ebx
~~~

Sau lệnh ADD, EAX chứa 12. Trên x86, các flags liên quan cũng được cập nhật theo kết quả và quy tắc của lệnh. Trên ISA khác, lệnh cộng có thể không cập nhật flags nếu không phải dạng lệnh chuyên biệt.

### 5.2. So sánh và flags

Một lệnh compare thường xác định quan hệ giữa hai giá trị. Trên x86, CMP cập nhật flags mà không ghi kết quả trừ vào thanh ghi đích. Lệnh nhảy có điều kiện sau đó đọc các flags để quyết định đường điều khiển.

Các flags thường gặp trên x86:

- ZF: kết quả zero.
- CF: carry/borrow theo quy tắc phép toán không dấu.
- SF: bit dấu của kết quả.
- OF: overflow theo phép toán có dấu.

Không phải mọi ISA đều có một thanh ghi condition flags chung. Ví dụ RISC-V thường mã hóa phép so sánh trực tiếp trong lệnh branch như BEQ, BLT hoặc BGE.

### 5.3. Tính địa chỉ bộ nhớ

Với load/store, CPU cần tính địa chỉ hiệu dụng. AGU có thể tính địa chỉ từ base register, index, scale và displacement. Sau đó, địa chỉ ảo được dịch qua TLB/page table và yêu cầu truy cập được gửi đến cache/bộ nhớ.

Ví dụ RISC-V:

~~~asm
lw t0, 8(a0)
~~~

CPU đọc một word 32 bit tại địa chỉ a0 + 8 vào thanh ghi t0, theo semantics của lệnh và chế độ địa chỉ của RISC-V.

### 5.4. Tính đích nhánh

Lệnh branch cần đánh giá điều kiện và xác định địa chỉ đích. Đích có thể được tính từ PC cộng offset hoặc theo quy tắc ISA khác. Nếu điều kiện đúng, luồng lệnh kiến trúc chuyển sang đích; nếu sai, CPU tiếp tục theo đường tuần tự.

Trong CPU pipeline, branch có thể được dự đoán trước khi kết quả điều kiện thực sự sẵn sàng. Khi kết quả thực tế khác dự đoán, front-end phải khôi phục đường lệnh đúng.

### 5.5. Phép toán dấu phẩy động và vector

Lệnh floating-point có thể được chuyển đến FPU; lệnh SIMD/vector đến vector execution unit. Các đơn vị này có pipeline riêng và latency/throughput khác ALU số nguyên.

Một phép toán vector có thể xử lý nhiều lane dữ liệu trong một lệnh ISA. Tuy nhiên, việc đọc dữ liệu từ cache, phụ thuộc giữa lệnh và độ rộng thực thi vẫn quyết định hiệu năng tổng thể.

## 6. Giai đoạn 4: Memory access – truy cập bộ nhớ

### 6.1. Không phải lệnh nào cũng truy cập data memory

Trong mô hình năm giai đoạn cổ điển, giai đoạn MEM thường được mô tả là truy cập data memory cho lệnh load/store. Lệnh số học register-register có thể đi qua vị trí pipeline tương ứng mà không cần đọc/ghi RAM.

Cần phân biệt:

- Fetch đọc byte lệnh từ instruction side.
- Load đọc dữ liệu từ data side.
- Store ghi dữ liệu ra data side.
- Một số lệnh có thể truy cập bộ nhớ theo cách phức tạp hơn tùy ISA.

### 6.2. Load

Ví dụ:

~~~asm
mov eax, DWORD PTR [rbx + 4]
~~~

CPU cần:

1. Tính địa chỉ hiệu dụng RBX + 4.
2. Dịch địa chỉ ảo và kiểm tra quyền truy cập.
3. Tìm dữ liệu trong D-cache.
4. Nếu cache miss, yêu cầu dữ liệu từ tầng cache hoặc RAM.
5. Khi dữ liệu sẵn sàng, chuyển kết quả đến thanh ghi đích theo pipeline.

Load có thể hoàn tất nhanh nếu cache hit, nhưng có thể phải chờ lâu khi cache miss hoặc page fault cần I/O.

### 6.3. Store

Ví dụ:

~~~asm
mov DWORD PTR [rbx + 4], eax
~~~

CPU tính địa chỉ, kiểm tra quyền và đưa dữ liệu vào đường store. Nhiều CPU dùng store buffer để tạm giữ store trước khi dữ liệu được ghi/quan sát ở các tầng bộ nhớ theo quy tắc kiến trúc.

Một lệnh store được retire không có nghĩa dữ liệu đã được ghi ngay xuống DRAM. Nó có thể đã được chấp nhận vào store buffer hoặc cache hierarchy; việc trở nên quan sát được bởi các CPU khác tuân theo memory model và cơ chế coherence/order của kiến trúc.

### 6.4. Cache hierarchy

Truy cập dữ liệu thường đi qua nhiều tầng:

~~~text
CPU execution unit
       │
       ▼
L1 Data cache
       │ miss
       ▼
L2 cache
       │ miss
       ▼
L3 / Last-level cache
       │ miss
       ▼
RAM
       │
       ▼
Storage (nếu page fault cần đọc file/swap)
~~~

Cache hit giúp giảm latency so với truy cập RAM. Cache miss có thể làm lệnh phụ thuộc dữ liệu phải chờ. Out-of-order CPU có thể thực hiện lệnh độc lập khác trong lúc chờ, nhưng nếu phụ thuộc kéo dài thì pipeline vẫn có thể thiếu việc.

### 6.5. TLB và page fault ở giai đoạn data access

Data TLB cache các translation địa chỉ ảo cho truy cập dữ liệu. TLB miss có thể được xử lý bằng page-table walk. Nếu mapping không hợp lệ, quyền truy cập bị vi phạm hoặc trang cần được nạp, CPU phát exception để kernel xử lý.

Page fault có thể được xử lý nhanh, ví dụ demand-zero hoặc copy-on-write, hoặc cần I/O để nạp trang từ file/swap. Nếu lỗi không thể xử lý hợp lệ, tiến trình có thể nhận signal/exception hoặc bị kết thúc theo hệ điều hành.

### 6.6. Memory-mapped I/O

Một số thiết bị được điều khiển thông qua vùng địa chỉ memory-mapped I/O. Load/store tới vùng đó có thể kích hoạt thao tác thiết bị thay vì truy cập RAM thông thường. Những vùng này có quy tắc cacheability, ordering và quyền truy cập riêng; phần mềm driver phải tuân thủ hướng dẫn của nền tảng.

## 7. Giai đoạn 5: Writeback – ghi kết quả

### 7.1. Ghi kết quả vào thanh ghi đích

Với lệnh số học hoặc load, kết quả thường được ghi vào thanh ghi đích khi đến giai đoạn writeback trong mô hình pipeline cổ điển.

Ví dụ:

~~~asm
add eax, ebx
~~~

Sau khi kết quả được tính, giá trị mới được ghi vào EAX. Các flags liên quan cũng được cập nhật theo ISA.

Trong mô hình pipeline đơn giản, writeback thường là giai đoạn cuối. CPU hiện đại có thể ghi kết quả vào physical register trước khi lệnh được commit về trạng thái kiến trúc; cách triển khai cụ thể tùy vi kiến trúc.

### 7.2. Store không giống ghi thanh ghi

Lệnh store thường không có thanh ghi đích để ghi ở giai đoạn WB như lệnh số học. Nó cập nhật trạng thái bộ nhớ thông qua store queue/buffer và cache hierarchy theo quy tắc kiến trúc.

Do đó, sơ đồ năm giai đoạn là mô hình sư phạm. Không phải mọi lệnh đều dùng đủ năm giai đoạn theo cùng một cách.

### 7.3. Cập nhật flags và PC

Một lệnh có thể cập nhật nhiều thành phần trạng thái:

- Thanh ghi đích.
- Condition flags.
- Bộ nhớ.
- PC/luồng điều khiển.
- Trạng thái đặc biệt theo ISA.

Ví dụ, ADD trên x86 có thể cập nhật thanh ghi đích và flags. Branch thay đổi PC nếu điều kiện đúng. Load cập nhật thanh ghi đích. Store thay đổi bộ nhớ theo semantics của lệnh.

### 7.4. Kết quả được phép quan sát khi nào?

Trong CPU tuần tự đơn giản, có thể hình dung kết quả được ghi khi lệnh đến giai đoạn cuối. Với CPU thực thi ngoài thứ tự, cần phân biệt hoàn tất thực thi nội bộ với **retirement/commit**. Lệnh có thể tính xong nhưng chưa được commit vì lệnh trước đó chưa hoàn tất hoặc còn khả năng exception.

CPU giữ thứ tự commit phù hợp để phần mềm quan sát trạng thái kiến trúc chính xác. Điều này giúp xử lý exception và interrupt mà không để lại một trạng thái nửa hoàn tất khó khôi phục.

## 8. Theo dõi một lệnh qua các giai đoạn

### 8.1. Ví dụ cộng hai thanh ghi

Giả sử CPU thực thi lệnh x86-64:

~~~asm
add eax, ebx
~~~

Mô tả khái quát:

| Giai đoạn | Công việc |
| --- | --- |
| Fetch | Lấy byte mã hóa ADD từ địa chỉ lệnh |
| Decode | Nhận diện opcode, EAX là đích và EBX là nguồn |
| Read operands | Đọc giá trị hiện tại của EAX và EBX |
| Execute | ALU tính tổng |
| Memory | Không cần truy cập data memory cho phép cộng register-register |
| Writeback | Ghi kết quả vào EAX và cập nhật flags theo ISA |
| Retire/commit | Trên CPU OoO, xác nhận lệnh hoàn tất theo thứ tự kiến trúc |

Ví dụ EAX = 7 và EBX = 5 thì kết quả EAX = 12. Nếu kết quả bằng zero, ZF được bật; nếu có carry hoặc signed overflow, các flags tương ứng được cập nhật theo độ rộng toán hạng và quy tắc x86.

### 8.2. Ví dụ load rồi cộng

Mã assembly minh họa:

~~~asm
mov eax, DWORD PTR [rdi]
add eax, esi
~~~

Lệnh đầu đọc 4 byte từ địa chỉ trong RDI vào EAX. Lệnh thứ hai cộng ESI vào EAX. Lệnh ADD phụ thuộc kết quả MOV, nên không thể tính tổng cuối cùng trước khi dữ liệu load sẵn sàng.

Nếu load hit L1 cache, kết quả có thể sẵn sàng nhanh. Nếu load miss, lệnh ADD phải chờ toán hạng, nhưng CPU có thể thực hiện các lệnh độc lập khác trong lúc chờ.

### 8.3. Ví dụ branch

~~~asm
cmp eax, 0
jle .Ldone
add ebx, 1
.Ldone:
~~~

CMP cập nhật flags. JLE kiểm tra điều kiện nhỏ hơn hoặc bằng theo signed comparison. Nếu điều kiện đúng, CPU chuyển luồng đến Ldone; nếu sai, CPU thực hiện ADD trước khi tiếp tục.

Branch predictor có thể dự đoán hướng đi từ trước. Kết quả thực tế của CMP/JLE xác nhận dự đoán hay yêu cầu flush đường sai.

## 9. Pipeline: chồng lấp nhiều lệnh

### 9.1. Từ xử lý tuần tự đến pipeline

Nếu mỗi lệnh phải hoàn tất toàn bộ fetch, decode, execute, memory và writeback trước khi lệnh tiếp theo bắt đầu, nhiều phần cứng có thể rảnh trong từng giai đoạn. Pipeline chia công việc thành các giai đoạn và cho phép lệnh khác bắt đầu khi giai đoạn trước đã chuyển sang bước tiếp theo.

~~~text
Chu kỳ:  1      2       3       4       5       6       7
I1:     IF     ID      EX      MEM     WB
I2:            IF      ID      EX      MEM     WB
I3:                    IF      ID      EX      MEM     WB
I4:                            IF      ID      EX      MEM
~~~

IF = Fetch, ID = Decode, EX = Execute, MEM = Memory, WB = Writeback. Đây là mô hình pipeline năm giai đoạn giản lược; CPU thực tế có thể có nhiều giai đoạn hơn, nhiều lệnh mỗi chu kỳ và các đường xử lý khác nhau.

### 9.2. Latency và throughput

- **Latency:** thời gian một lệnh đi từ lúc bắt đầu đến lúc hoàn tất.
- **Throughput:** số lệnh có thể hoàn tất trong một đơn vị thời gian.

Pipeline không nhất thiết làm latency của một lệnh giảm. Lợi ích chính là tăng throughput nhờ chồng lấp các giai đoạn của nhiều lệnh.

Trong pipeline lý tưởng năm giai đoạn, sau khi pipeline đầy, có thể hoàn tất một lệnh mỗi chu kỳ. Thực tế, hazard, cache miss, branch, độ rộng phát hành và giới hạn execution unit làm throughput thấp hơn.

### 9.3. Pipeline không phải lúc nào cũng có năm giai đoạn

IF/ID/EX/MEM/WB là mô hình giảng dạy phổ biến. CPU thật có thể có nhiều stage fetch, decode, rename, dispatch, issue, execute, writeback và retire. Lệnh load có thể mất nhiều chu kỳ ở memory hierarchy; phép chia có latency dài hơn phép cộng; vector unit có pipeline riêng.

Do đó, không nên dùng sơ đồ năm stage để suy ra chính xác số chu kỳ của một CPU cụ thể.

## 10. Pipeline hazards và cách xử lý

### 10.1. Structural hazard

Structural hazard xảy ra khi hai thao tác đồng thời cần cùng một tài nguyên phần cứng nhưng tài nguyên đó không đủ cổng hoặc không thể phục vụ cả hai.

Ví dụ, nếu một thiết kế dùng cùng một cổng bộ nhớ cho fetch và load/store, hai yêu cầu có thể xung đột. CPU có thể tách I-cache và D-cache, thêm port hoặc stall để giải quyết.

### 10.2. Data hazard

Data hazard xảy ra khi một lệnh cần kết quả của lệnh trước chưa sẵn sàng.

~~~asm
add eax, ebx
sub ecx, eax
~~~

SUB cần EAX vừa được ADD cập nhật. Đây là phụ thuộc RAW (Read After Write).

Các cách xử lý:

- **Forwarding/bypassing:** chuyển kết quả từ pipeline stage hoặc execution unit trực tiếp tới lệnh phụ thuộc mà không chờ ghi rồi đọc lại register file.
- **Stall:** tạm dừng lệnh phụ thuộc cho đến khi dữ liệu sẵn sàng.
- **Scheduling:** compiler hoặc CPU sắp xếp lệnh độc lập vào giữa nếu semantics cho phép.

### 10.3. Control hazard

Control hazard xuất hiện khi CPU chưa biết chắc luồng điều khiển tiếp theo do branch hoặc jump. Nếu chờ branch hoàn tất mới fetch, pipeline có thể bị rỗng.

Branch prediction dự đoán hướng và đích nhánh. Nếu dự đoán sai, CPU flush các lệnh trên đường sai và fetch lại đường đúng. Chi phí phụ thuộc độ sâu pipeline và thời điểm branch được giải quyết.

### 10.4. Forwarding không giải quyết mọi dependency

Forwarding có thể giải quyết nhiều phụ thuộc giữa lệnh số học liên tiếp, nhưng không thể cung cấp dữ liệu load trước khi dữ liệu thực sự về. Một load miss có thể tạo stall dài. Một chuỗi dependency nối tiếp cũng hạn chế khả năng thực thi song song dù CPU có nhiều execution unit.

## 11. CPU hiện đại: thực thi ngoài thứ tự

### 11.1. Vì sao cần out-of-order execution?

Nếu một lệnh đang chờ dữ liệu từ RAM, CPU không muốn để các execution unit khác rảnh nếu có lệnh độc lập có thể chạy. **Out-of-order execution (OoO)** cho phép CPU thực thi lệnh sẵn sàng trước, dù lệnh đó đứng sau trong thứ tự chương trình.

Ví dụ:

~~~asm
load r1, [address_a]   ; cache miss, phải chờ
add  r2, r3, r4        ; độc lập
mul  r5, r6, r7        ; độc lập
add  r8, r1, r9        ; phụ thuộc load
~~~

Trong lúc load chờ, CPU có thể thực hiện ADD và MUL. Lệnh cuối phải đợi r1. Kết quả vẫn phải được commit theo thứ tự kiến trúc thích hợp.

### 11.2. Register renaming

CPU OoO thường dùng **register renaming** để ánh xạ thanh ghi kiến trúc sang physical registers. Điều này loại bỏ một số phụ thuộc tên giả như WAR và WAW, giúp nhiều lệnh độc lập tiến triển song song.

Phụ thuộc RAW thực vẫn tồn tại vì lệnh sau cần giá trị do lệnh trước tạo ra.

### 11.3. Reorder buffer và retirement

Một mô hình khái quát của CPU OoO:

~~~text
Fetch
  │
  ▼
Decode / µop generation
  │
  ▼
Register rename
  │
  ▼
Dispatch / issue queues
  │
  ▼
Out-of-order execution
  │
  ▼
Reorder buffer
  │
  ▼
Retire / commit in program order
~~~

Reorder buffer (ROB) theo dõi trạng thái các lệnh đang bay trong CPU. Lệnh có thể hoàn tất thực thi theo thứ tự khác nhau, nhưng retirement thường diễn ra theo thứ tự chương trình để duy trì trạng thái kiến trúc chính xác.

Chi tiết cấu trúc và tên gọi thay đổi theo vi kiến trúc; sơ đồ chỉ mô tả một mô hình phổ biến.

### 11.4. Precise state

**Precise state** nghĩa là tại điểm xử lý exception, trạng thái kiến trúc có thể được xem như mọi lệnh trước điểm đó đã hoàn tất và chưa có lệnh sau điểm đó được commit.

Điều này rất quan trọng khi một lệnh gây page fault hoặc exception. CPU phải bảo đảm phần mềm/OS có thể xử lý lỗi rồi tiếp tục hoặc kết thúc tiến trình mà không thấy một trạng thái kiến trúc bị trộn lẫn từ các lệnh ở tương lai.

## 12. Speculation và branch prediction

### 12.1. Thực thi suy đoán

CPU có thể dự đoán nhánh, fetch và thực thi các lệnh trên đường dự đoán trước khi biết chắc điều kiện. Đây là **speculative execution**.

Nếu dự đoán đúng, kết quả có thể tiếp tục tới retirement. Nếu sai, CPU loại bỏ các lệnh sai đường chưa commit và khôi phục trạng thái front-end phù hợp.

### 12.2. Misprediction

Ví dụ:

~~~c
if (data[i] > threshold) {
    total += data[i];
}
~~~

Nếu điều kiện có mẫu dễ đoán, predictor thường dự đoán tốt. Nếu dữ liệu khiến hướng nhánh thay đổi khó dự đoán, misprediction có thể tăng. Khi đó CPU mất chu kỳ để loại bỏ công việc sai đường và nạp đường đúng.

### 12.3. Speculation và trạng thái kiến trúc

Một lệnh speculative có thể sử dụng execution unit và ảnh hưởng trạng thái vi kiến trúc như cache. Nhưng kết quả kiến trúc của lệnh chưa được commit nếu đường dự đoán sau đó bị hủy.

Sự khác biệt giữa trạng thái kiến trúc và vi kiến trúc là nền tảng để hiểu cả tính đúng đắn của CPU lẫn một số kênh bên bảo mật. Các lệnh sai đường không được phép để lại cập nhật kiến trúc như thể chúng đã hoàn tất chính thức.

## 13. Exception, trap và interrupt

### 13.1. Exception đồng bộ

Exception thường gắn với một lệnh cụ thể đang thực thi. Ví dụ:

- Chia cho zero theo kiến trúc.
- Opcode không hợp lệ.
- Truy cập bộ nhớ vi phạm quyền.
- Page fault.
- Một điều kiện debug hoặc breakpoint.

Exception là đồng bộ vì nó phát sinh từ việc thực thi lệnh hoặc truy cập do lệnh gây ra. CPU chuyển điều khiển đến handler phù hợp theo kiến trúc.

### 13.2. Interrupt bất đồng bộ

Interrupt thường đến từ sự kiện bên ngoài luồng lệnh hiện tại, ví dụ:

- Thiết bị mạng báo có dữ liệu.
- Timer phát tín hiệu.
- Bộ điều khiển lưu trữ báo hoàn tất I/O.
- Thiết bị ngoại vi cần CPU xử lý.

Interrupt là bất đồng bộ so với luồng lệnh ứng dụng. CPU có thể tiếp nhận ở một ranh giới kiến trúc phù hợp, lưu trạng thái cần thiết và chuyển đến interrupt handler.

### 13.3. So sánh exception và interrupt

| Đặc điểm | Exception | Interrupt |
| --- | --- | --- |
| Nguồn | Lệnh hiện tại hoặc thao tác do lệnh gây ra | Sự kiện bất đồng bộ từ thiết bị/timer hoặc nguồn bên ngoài |
| Thời điểm | Gắn với một vị trí thực thi cụ thể | Có thể xảy ra độc lập với lệnh đang chạy |
| Ví dụ | Page fault, invalid opcode, divide error | Timer, network device, I/O completion |
| Xử lý | Trap/exception handler theo kiến trúc và OS | Interrupt handler hoặc cơ chế deferred work |
| Khả năng tiếp tục | Có thể retry, bỏ qua hoặc kết thúc tùy loại | Thường xử lý sự kiện rồi tiếp tục luồng bị ngắt |

Thuật ngữ trap, fault, abort và interrupt có semantics chi tiết khác nhau theo ISA. Không nên coi mọi exception đều có cùng cách lưu PC hoặc cùng khả năng retry.

### 13.4. Chuyển sang kernel

Khi exception hoặc interrupt được chấp nhận, CPU chuyển tới handler theo cơ chế kiến trúc:

1. Xác định vector/địa chỉ handler.
2. Chuyển sang chế độ đặc quyền nếu cần.
3. Lưu trạng thái kiến trúc tối thiểu theo ISA.
4. Chạy mã kernel/handler.
5. Xử lý sự kiện, cập nhật trạng thái hoặc khôi phục điều kiện.
6. Trả về luồng thực thi phù hợp.

Kernel có thể lưu thêm nhiều thanh ghi vào stack hoặc cấu trúc dữ liệu của tiến trình. Cách lưu và khôi phục khác nhau giữa x86-64, AArch64, RISC-V và các hệ điều hành.

### 13.5. Interrupt không nhất thiết tạo context switch

Một interrupt có thể được xử lý rồi CPU quay lại cùng luồng đã bị ngắt. Nếu kernel quyết định một luồng khác nên chạy, scheduler mới thực hiện context switch. Vì vậy, interrupt, trap vào kernel và context switch là các khái niệm liên quan nhưng khác nhau.

## 14. Một ví dụ C xuyên suốt chu trình

### 14.1. Chương trình

~~~c
int update_value(const int *values, int index, int limit) {
    int value = values[index];

    if (value < limit) {
        return value + 1;
    }

    return value - 1;
}
~~~

Chương trình thực hiện:

1. Tính địa chỉ phần tử values[index].
2. Load giá trị từ bộ nhớ.
3. So sánh value với limit.
4. Chọn một trong hai phép cộng/trừ.
5. Trả kết quả cho caller theo ABI.

### 14.2. Assembly minh họa x86-64

Một compiler có thể tạo mã tương tự:

~~~asm
; giả sử RDI = values, ESI = index, EDX = limit
movsxd rsi, esi
mov    eax, DWORD PTR [rdi + rsi*4]
cmp    eax, edx
jge    .Lelse
add    eax, 1
ret
.Lelse:
sub    eax, 1
ret
~~~

Đây chỉ là minh họa một cách sinh mã. Compiler thực tế có thể chọn thanh ghi, lệnh hoặc bố trí nhánh khác.

### 14.3. Theo dõi trạng thái

| Bước | Thành phần hoạt động | Điều xảy ra |
| --- | --- | --- |
| Fetch | PC, I-cache, I-TLB | Lấy byte của lệnh MOVSXD |
| Decode | Decoder, register file | Xác định nguồn ESI và đích RSI |
| Execute | ALU | Mở rộng dấu index 32 bit thành 64 bit |
| Fetch/decode tiếp | Front-end | Chuẩn bị lệnh load tiếp theo |
| Execute/address | AGU | Tính RDI + RSI × 4 |
| Memory | D-TLB, D-cache | Đọc phần tử values[index] |
| Writeback | Register file | Đưa giá trị load vào EAX |
| Decode/execute | CMP/ALU | So sánh EAX với EDX và cập nhật flags |
| Branch | Branch unit | JGE chọn nhánh theo flags |
| Execute | ALU | Cộng hoặc trừ 1 |
| Writeback/retire | Register/ROB | Ghi kết quả theo semantics và hoàn tất lệnh |
| Return | PC/control flow | Trở về caller |

Trên CPU pipeline/OoO, những bước này không diễn ra tuần tự tách biệt cho từng lệnh. Nhiều lệnh được fetch/decode/execute chồng lấp; bảng chỉ giúp lần theo trách nhiệm của các thành phần.

## 15. Quan sát mã máy bằng compiler và disassembler

### 15.1. Biên dịch thành assembly

Lưu chương trình thành cpu_cycle.c rồi dùng GCC trên máy x86-64:

~~~sh
gcc -O0 -S -masm=intel cpu_cycle.c -o cpu_cycle_O0.s
gcc -O2 -S -masm=intel cpu_cycle.c -o cpu_cycle_O2.s
~~~

- -O0 giúp quan sát mã ít tối ưu, thường có nhiều thao tác stack hơn.
- -O2 cho phép compiler tối ưu register allocation, nhánh và phép tính.
- -S yêu cầu compiler xuất assembly thay vì tạo executable cuối.
- -masm=intel chọn cú pháp Intel cho assembly x86 của GCC.

### 15.2. Disassemble object file

~~~sh
gcc -O2 -c cpu_cycle.c -o cpu_cycle.o
objdump -drwC -Mintel cpu_cycle.o
~~~

objdump hiển thị lệnh máy đã hợp dịch, có thể kèm thông tin relocation. Mã trong object file có thể còn relocation cho lời gọi hoặc địa chỉ chưa được linker giải quyết.

### 15.3. Quan sát khi chạy

Trên Linux, gdb có thể đặt breakpoint và xem thanh ghi:

~~~sh
gdb ./program
~~~

Một số lệnh GDB hữu ích:

~~~text
break update_value
run
disassemble /m update_value
info registers
stepi
nexti
x/i $rip
~~~

Tên thanh ghi như RIP áp dụng cho x86-64. Trên kiến trúc khác, tên instruction pointer và cú pháp lệnh thay đổi. Khi dùng GDB, cần có executable và symbol phù hợp; tối ưu hóa có thể làm source line không ánh xạ một-một với lệnh.

### 15.4. Vì sao assembly thay đổi?

Assembly phụ thuộc:

- Phiên bản compiler.
- Tùy chọn tối ưu.
- ISA đích và các extension được bật.
- ABI và hệ điều hành.
- Kiểu dữ liệu và quy tắc ngôn ngữ.
- Ngữ cảnh gọi hàm và khả năng inline.
- Profile và dữ liệu huấn luyện PGO.

Học cách nhận diện semantics của lệnh quan trọng hơn ghi nhớ một chuỗi assembly cố định.

## 16. Những yếu tố ảnh hưởng thời gian thực thi

### 16.1. Instruction throughput

CPU có thể phát hành hoặc hoàn tất nhiều lệnh mỗi chu kỳ tùy độ rộng front-end, số execution unit và khả năng tìm lệnh độc lập. Một chuỗi lệnh phụ thuộc nối tiếp thường không tận dụng hết khả năng song song nội bộ.

### 16.2. Cache hit/miss

Cache hit thường nhanh hơn truy cập RAM. Cache miss làm lệnh load chờ dữ liệu, có thể kéo theo các lệnh phụ thuộc. Locality theo thời gian và không gian giúp tăng tỷ lệ hit.

### 16.3. Branch prediction

Misprediction làm mất công việc đã thực hiện trên đường suy đoán. Vòng lặp có nhánh dễ dự đoán thường hiệu quả hơn workload có nhánh khó đoán, dù kết quả phụ thuộc vi kiến trúc và dữ liệu.

### 16.4. Dependency chain

Nếu lệnh B cần kết quả của A, B phải đợi A. Một chuỗi phép toán nối tiếp có thể giới hạn throughput ngay cả khi CPU có nhiều ALU. Tạo nhiều accumulator độc lập hoặc vectorization có thể tăng ILP nếu semantics cho phép.

### 16.5. Pipeline stall và resource contention

Pipeline có thể stall do load miss, branch chưa giải quyết, execution unit bận, queue đầy hoặc đồng bộ tài nguyên. Khi nhiều luồng cùng chạy, chúng còn tranh cache, băng thông bộ nhớ và các tài nguyên dùng chung.

### 16.6. Clock frequency không phải toàn bộ hiệu năng

Một CPU có xung nhịp cao hơn chưa chắc hoàn thành chương trình nhanh hơn. IPC, cache, predictor, vector unit, memory bandwidth và workload đều ảnh hưởng. Hiệu năng cần được đo bằng workload thực tế, không chỉ nhìn GHz.

## 17. Các lỗi thường gặp khi học chu trình lệnh

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| CPU xử lý trọn một lệnh rồi mới bắt đầu lệnh kế tiếp | Pipeline cho phép nhiều lệnh ở các giai đoạn khác nhau cùng lúc |
| Mọi lệnh đều cần truy cập RAM | Nhiều lệnh chỉ dùng thanh ghi và execution unit |
| PC luôn tăng 4 byte | Độ dài lệnh phụ thuộc ISA; x86 có lệnh biến độ dài, RISC-V có thể có compressed instruction |
| Fetch luôn đọc đúng một lệnh | Front-end thường lấy một nhóm byte hoặc cache line |
| Decode chỉ đọc opcode | Cần xác định toán hạng, thanh ghi, addressing mode và điều khiển |
| Execute luôn là ALU | Load/store, branch, FPU và vector dùng các đơn vị/đường dữ liệu khác nhau |
| Writeback đồng nghĩa dữ liệu đã xuống DRAM | Store có thể đi qua store buffer và cache hierarchy |
| CPU OoO làm chương trình quan sát kết quả sai thứ tự | CPU bảo toàn quy tắc kiến trúc, thường qua retirement/commit có thứ tự |
| Mọi page fault đều là lỗi nghiêm trọng | Nhiều page fault là cơ chế bình thường; loại và cách xử lý mới quyết định tác động |
| Interrupt luôn tạo context switch | Handler có thể chạy xong rồi quay lại cùng luồng |
| Branch prediction thay đổi semantics chương trình | Dự đoán chỉ là cơ chế vi kiến trúc; kết quả sai đường không được commit |
| Mô hình IF/ID/EX/MEM/WB mô tả chính xác mọi CPU | Đây là mô hình giảng dạy; CPU thật có pipeline và execution engine phức tạp hơn |

## 18. Bài tập tự kiểm tra

### Bài 1: ISA và microarchitecture

Hai CPU thực thi cùng một ISA nhưng có pipeline và cache khác nhau. Chúng có bắt buộc chạy mỗi lệnh theo cùng số chu kỳ không?

**Gợi ý:** Không. ISA định nghĩa hành vi kiến trúc; vi kiến trúc quyết định cách hiện thực và hiệu năng.

### Bài 2: Vai trò PC

Khi một branch có điều kiện được thực hiện, thành phần trạng thái nào quyết định địa chỉ lệnh tiếp theo?

**Gợi ý:** PC/IP được cập nhật theo đích nhánh nếu điều kiện đúng; nếu sai, luồng tiếp tục theo đường tuần tự của ISA.

### Bài 3: Fetch và TLB

I-TLB miss có luôn là page fault không?

**Gợi ý:** Không. Translation có thể hợp lệ trong page table nhưng chưa được cache trong TLB; phần cứng có thể page-table walk rồi tiếp tục.

### Bài 4: Decode

Với lệnh x86 MOV EAX, [RDI + RSI*4 + 8], decoder cần xác định những thành phần nào?

**Gợi ý:** Opcode load, thanh ghi đích EAX, base RDI, index RSI, scale 4, displacement 8, độ rộng dữ liệu và quyền truy cập.

### Bài 5: Execute và memory

Lệnh ADD EAX, EBX có nhất thiết cần truy cập data memory không?

**Gợi ý:** Không. Hai toán hạng ở thanh ghi; ALU tính tổng và kết quả được ghi vào thanh ghi đích.

### Bài 6: Store buffer

Một store đã retire có nghĩa dữ liệu đã được ghi trực tiếp xuống DRAM chưa?

**Gợi ý:** Không. Store có thể nằm trong store buffer/cache hierarchy; việc quan sát và ghi xuống tầng bộ nhớ tuân theo kiến trúc và memory model.

### Bài 7: Data hazard

Hai lệnh ADD EAX, EBX và SUB ECX, EAX có quan hệ phụ thuộc nào?

**Gợi ý:** SUB đọc EAX mà ADD ghi, tạo RAW dependency. Forwarding có thể chuyển kết quả trực tiếp nếu sẵn sàng.

### Bài 8: Branch misprediction

CPU dự đoán nhánh sai. Những lệnh trên đường sai có được commit như trạng thái kiến trúc chính thức không?

**Gợi ý:** Không. CPU loại bỏ các lệnh sai đường chưa commit và khôi phục luồng thực thi đúng.

### Bài 9: Exception và interrupt

Page fault do một lệnh load gây ra là interrupt bất đồng bộ hay exception đồng bộ?

**Gợi ý:** Exception đồng bộ vì nó gắn với thao tác truy cập bộ nhớ của lệnh load cụ thể.

### Bài 10: Pipeline throughput

Pipeline năm giai đoạn lý tưởng đã đầy có thể hoàn tất bao nhiêu lệnh mỗi chu kỳ trong mô hình một lệnh phát hành mỗi chu kỳ?

**Gợi ý:** Một lệnh mỗi chu kỳ sau giai đoạn khởi động, dù latency một lệnh vẫn trải qua nhiều giai đoạn.

## 19. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **ISA** | Kiến trúc tập lệnh và trạng thái kiến trúc mà phần mềm quan sát |
| **Microarchitecture** | Cách CPU cụ thể hiện thực ISA |
| **Program counter / instruction pointer** | Trạng thái chỉ vị trí lệnh trong luồng thực thi |
| **Register file** | Tập thanh ghi kiến trúc dùng giữ toán hạng và kết quả |
| **ALU** | Đơn vị số học và logic |
| **FPU** | Đơn vị xử lý dấu phẩy động |
| **AGU** | Đơn vị tính địa chỉ cho truy cập bộ nhớ |
| **Control unit** | Bộ giải mã và điều khiển thao tác datapath |
| **Datapath** | Đường đi dữ liệu giữa thanh ghi, execution unit và bộ nhớ |
| **Fetch** | Lấy byte lệnh từ luồng lệnh |
| **Decode** | Giải mã opcode, toán hạng và yêu cầu thực thi |
| **Execute** | Thực hiện phép toán hoặc tính địa chỉ/điều kiện |
| **Memory access** | Truy cập dữ liệu qua cache và bộ nhớ |
| **Writeback** | Ghi kết quả vào thanh ghi đích trong mô hình pipeline |
| **Retirement / commit** | Xác nhận kết quả lệnh vào trạng thái kiến trúc theo thứ tự phù hợp |
| **I-cache / D-cache** | Cache lệnh / cache dữ liệu |
| **TLB** | Cache kết quả dịch địa chỉ ảo sang vật lý |
| **Pipeline** | Chia thực thi thành giai đoạn để chồng lấp nhiều lệnh |
| **Latency / throughput** | Thời gian hoàn tất một lệnh / số lệnh hoàn tất trong đơn vị thời gian |
| **Hazard** | Tình huống ngăn pipeline tiến triển như mong muốn |
| **Forwarding** | Chuyển kết quả trực tiếp giữa các giai đoạn để giảm stall |
| **Branch prediction** | Dự đoán hướng và/hoặc đích nhánh |
| **Misprediction** | Dự đoán sai khiến công việc sai đường bị loại bỏ |
| **Out-of-order execution** | Thực thi lệnh sẵn sàng ngoài thứ tự chương trình |
| **Register renaming** | Ánh xạ thanh ghi kiến trúc sang thanh ghi vật lý |
| **Reorder buffer** | Cấu trúc theo dõi lệnh đang bay để hỗ trợ retirement có thứ tự |
| **Precise state** | Trạng thái kiến trúc nhất quán tại ranh giới exception |
| **Exception** | Sự kiện đồng bộ phát sinh từ lệnh hoặc thao tác của lệnh |
| **Interrupt** | Sự kiện bất đồng bộ thường đến từ thiết bị hoặc timer |
| **Speculative execution** | Thực thi trên đường dự đoán trước khi biết chắc kết quả nhánh |

Chu trình lấy lệnh, giải mã, thực hiện và cập nhật trạng thái là nền tảng để hiểu cách phần mềm trở thành hoạt động của CPU. Fetch đưa byte lệnh vào front-end; decode xác định thao tác và toán hạng; execute tính kết quả, địa chỉ hoặc điều kiện; memory access xử lý load/store; writeback và retirement làm kết quả trở thành trạng thái kiến trúc có thể quan sát. CPU hiện đại chồng lấp, dự đoán và thực thi ngoài thứ tự để tăng throughput, nhưng phải bảo toàn semantics của ISA và trạng thái chính xác khi có branch, exception hoặc interrupt. Khi đọc một lệnh, hãy lần theo **địa chỉ lệnh, toán hạng, đơn vị thực thi, đường dữ liệu và điểm cập nhật trạng thái**; đó là cách nối assembly với phần cứng một cách có hệ thống.
