# Từ lỗi mã nguồn đến lỗi khi chạy: vai trò của ký hiệu gỡ lỗi và stack trace

Một chương trình có thể được viết đúng cú pháp, biên dịch thành công, liên kết thành công nhưng vẫn thất bại khi thực thi. Khi đó, thông báo lỗi thường chỉ ra một ngoại lệ, một địa chỉ bộ nhớ hoặc một dòng trong stack trace. Để tìm nguyên nhân, người lập trình cần nối được ba thứ: mã nguồn mà mình đọc, mã máy hoặc bytecode mà máy thực thi, và chuỗi lời gọi hàm đang hoạt động tại thời điểm lỗi.

Ký hiệu gỡ lỗi (*debug symbols*) và stack trace giúp tạo mối nối này. Ký hiệu gỡ lỗi cung cấp thông tin để ánh xạ địa chỉ và trạng thái thực thi về tên hàm, biến, kiểu dữ liệu, tệp và dòng mã nguồn. Stack trace cho biết chương trình đã đi qua những lời gọi hàm nào để đến vị trí phát sinh lỗi. Hai nguồn thông tin bổ sung cho nhau: stack trace cho biết đường đi, còn ký hiệu gỡ lỗi giúp diễn giải từng vị trí trên đường đi đó.

## 1. Xác định lỗi xuất hiện ở giai đoạn nào

Một chương trình thường đi qua nhiều giai đoạn trước khi tạo ra kết quả. Tên và thứ tự chi tiết phụ thuộc ngôn ngữ, trình biên dịch và nền tảng, nhưng có thể hình dung luồng tổng quát như sau:

```mermaid
flowchart LR
    A[Ma nguon] --> B[Phan tich va bien dich]
    B --> C[Ma doi tuong hoac bytecode]
    C --> D[Lien ket hoac dong goi]
    D --> E[Chuong trinh / goi chay]
    E --> F[Nap va thuc thi]
    F --> G[Ket qua]
    B --> H[Loi bien dich]
    D --> I[Loi lien ket]
    F --> J[Loi khi chay]
```

Không phải mọi ngôn ngữ đều tạo tệp mã đối tượng riêng. Một số môi trường biên dịch sang bytecode rồi để máy ảo thực thi hoặc biên dịch tiếp bằng JIT. Dù vậy, việc phân loại lỗi theo giai đoạn vẫn hữu ích:

| Giai đoạn | Ví dụ lỗi | Thông tin chẩn đoán thường gặp |
|---|---|---|
| Phân tích và biên dịch | Thiếu dấu `;`, sai kiểu, dùng tên chưa khai báo | Tệp nguồn, dòng, cột, thông báo từ compiler |
| Liên kết | Không tìm thấy định nghĩa hàm hoặc thư viện cần thiết | Tên symbol chưa được giải quyết, thư viện thiếu hoặc không tương thích |
| Nạp chương trình | Không tìm thấy thư viện động, sai định dạng tệp thực thi, thiếu quyền | Tên module/thư viện, mã lỗi của loader hoặc hệ điều hành |
| Thực thi | Chia cho 0, truy cập vùng nhớ không hợp lệ, ngoại lệ, lỗi I/O | Ngoại lệ, tín hiệu, stack trace, log và trạng thái tiến trình |
| Kiểm tra kết quả | Chương trình chạy hết nhưng cho kết quả sai | Dữ liệu đầu vào, trạng thái chương trình, log, điểm kiểm tra và kiểm thử |

Thông báo compiler và stack trace trả lời những câu hỏi khác nhau. Compiler thường phát hiện vấn đề khi phân tích mã nguồn, trước khi chương trình chạy. Stack trace thường xuất hiện khi một ngoại lệ được ném ra hoặc khi công cụ gỡ lỗi thu thập ngăn xếp lời gọi trong lúc chương trình đang chạy hay sau khi nó dừng bất thường.

Lỗi liên kết cũng cần được phân biệt với lỗi chạy. Ví dụ, nếu chương trình gọi `docTep()` nhưng không có thư viện hay tệp đối tượng nào cung cấp định nghĩa của hàm đó, linker có thể báo *undefined reference*. Chương trình chưa được tạo hoàn chỉnh để chạy theo cách dự định. Ngược lại, nếu linker tìm được hàm nhưng hàm đó nhận dữ liệu không hợp lệ khi thực thi, lỗi có thể chỉ xuất hiện ở runtime.

## 2. Ngăn xếp lời gọi và stack trace

Khi một hàm gọi hàm khác, chương trình cần lưu thông tin để có thể tiếp tục công việc của hàm gọi sau khi hàm được gọi kết thúc. Trên nhiều kiến trúc và quy ước gọi hàm, thông tin này được tổ chức thành các *stack frame* (khung ngăn xếp) trong ngăn xếp của luồng (*thread stack*). Một khung có thể liên quan đến địa chỉ quay về, thanh ghi được lưu, tham số, biến cục bộ và dữ liệu quản lý khác. Cách bố trí cụ thể phụ thuộc kiến trúc, ABI, compiler và mức tối ưu hóa.

Ví dụ, `main()` gọi `tinhTong()`, rồi `tinhTong()` gọi `chia()`:

```mermaid
flowchart TB
    A[main] --> B[tinhTong]
    B --> C[chia]
    C --> D[Phat sinh loi]
```

Tại thời điểm `chia()` gặp lỗi, chuỗi lời gọi đang hoạt động có thể được biểu diễn từ vị trí hiện tại quay ngược về các hàm gọi nó: `chia()` → `tinhTong()` → `main()`. Đây là nội dung cốt lõi của stack trace.

**Ngăn xếp lời gọi** là trạng thái thực thi mà chương trình và runtime quản lý. **Stack trace** là bản mô tả chuỗi khung lời gọi được thu thập tại một thời điểm. Stack trace thường hiển thị tên hàm, tên lớp hoặc module, tệp và số dòng; một số định dạng còn có địa chỉ, tên luồng hoặc thông tin về ngoại lệ. Nó không nhất thiết chứa mọi biến, mọi sự kiện trước đó hay toàn bộ trạng thái của tiến trình.

Mỗi luồng thường có ngăn xếp riêng. Vì vậy, stack trace của một luồng không tự động mô tả công việc đang diễn ra ở các luồng khác. Khi điều tra deadlock hoặc lỗi đồng bộ, cần xem stack trace của nhiều luồng và đối chiếu trạng thái khóa, hàng đợi hoặc tài nguyên dùng chung.

## 3. Đọc một stack trace

Ví dụ Java sau cố ý chia một số nguyên cho 0:

```java
class Demo {
    static int chia(int a, int b) {
        return a / b;
    }

    static int tinhTong(int x) {
        return chia(x, 0) + x;
    }

    public static void main(String[] args) {
        System.out.println(tinhTong(10));
    }
}
```

Một stack trace điển hình có dạng:

```text
Exception in thread "main" java.lang.ArithmeticException: / by zero
    at Demo.chia(Demo.java:3)
    at Demo.tinhTong(Demo.java:7)
    at Demo.main(Demo.java:11)
```

Hãy đọc từ trên xuống:

1. `ArithmeticException: / by zero` cho biết loại ngoại lệ và thông điệp tại thời điểm lỗi.
2. `Demo.chia(Demo.java:3)` là frame ở vị trí phát sinh ngoại lệ: phương thức `chia`, tệp `Demo.java`, dòng 3.
3. `Demo.tinhTong(Demo.java:7)` cho biết `chia` được gọi từ `tinhTong`.
4. `Demo.main(Demo.java:11)` cho biết lời gọi tiếp theo bắt nguồn từ `main`.

Do đó, dòng đầu tiên trong danh sách frame thường là nơi lỗi được phát hiện hoặc nơi ngoại lệ được ghi nhận; các dòng sau cho biết đường gọi dẫn đến đó. Với ngoại lệ được bắt rồi ném lại, được bọc trong một ngoại lệ khác, hoặc được truyền qua mã bất đồng bộ, cần đọc cả phần `Caused by`, các frame bị lược và thông tin tác vụ để hiểu đầy đủ nguyên nhân.

Số dòng trong ví dụ đến từ metadata của tệp class Java. JVM có thể dùng thông tin dòng trong class file để hiển thị vị trí nguồn. Nếu thông tin này bị loại bỏ hoặc không khớp với mã nguồn đang mở, stack trace có thể chỉ hiện tên phương thức, dòng không xác định hoặc một vị trí gây nhầm lẫn.

Stack trace cũng không phải lúc nào cũng chỉ ra lỗi gốc. Ví dụ, một hàm có thể phát hiện dữ liệu sai do hàm khác tạo ra trước đó. Dòng phát sinh ngoại lệ cho biết nơi chương trình không thể tiếp tục theo điều kiện hiện tại; nguyên nhân sâu xa có thể nằm ở đầu vào, cấu hình, trạng thái dùng chung hoặc một lời gọi trước đó. Vì thế, hãy lần theo các frame và kiểm tra dữ liệu đi qua từng ranh giới hàm.

## 4. Ký hiệu gỡ lỗi kết nối mã máy với mã nguồn

Sau khi biên dịch, CPU thực thi lệnh máy tại các địa chỉ bộ nhớ. Địa chỉ như `0x0000000000401234` không tự nói lên rằng nó tương ứng với dòng nào trong `main.c`, hàm nào hay biến nào. Compiler có thể tạo thêm thông tin gỡ lỗi để công cụ như GDB hoặc LLDB diễn giải địa chỉ đó ở mức mã nguồn.

Thông tin gỡ lỗi có thể mô tả:

- Ánh xạ giữa địa chỉ lệnh và tệp, dòng mã nguồn.
- Tên hàm, phạm vi hàm và ranh giới các khối mã.
- Tên, kiểu và phạm vi sống của biến; vị trí lưu biến nếu thông tin còn xác định được.
- Kiểu dữ liệu, cấu trúc, lớp và quan hệ giữa các thành phần.
- Thông tin về hàm được inline hoặc các đặc điểm cần thiết để tái dựng ngữ cảnh nguồn.

Trên hệ sinh thái Unix/Linux, thông tin gỡ lỗi native thường được biểu diễn bằng DWARF, có thể nằm trong các section như `.debug_info` và `.debug_line`. Trên Windows, định dạng PDB thường được dùng với các công cụ gỡ lỗi của Microsoft. Ngôn ngữ chạy trên máy ảo có thể dùng metadata trong bytecode hoặc dữ liệu do runtime quản lý; chẳng hạn Java dùng thông tin trong class file để liên hệ phương thức và vị trí bytecode với dòng nguồn.

Cần phân biệt ba khái niệm thường bị gọi chung là “symbol”:

| Thành phần | Mục đích |
|---|---|
| Symbol phục vụ liên kết | Giúp linker tìm và kết nối hàm, biến toàn cục hoặc thành phần được định danh giữa các tệp và thư viện |
| Debug information | Giúp debugger ánh xạ địa chỉ và trạng thái máy về tệp nguồn, dòng, hàm, kiểu và biến |
| Stack trace | Ghi lại chuỗi frame lời gọi tại thời điểm lỗi hoặc thời điểm lấy mẫu |

Một tệp thực thi có thể chạy bình thường dù không chứa đầy đủ debug information. Thông tin này phục vụ chẩn đoán, không phải thành phần bắt buộc để CPU hiểu và thực thi từng lệnh. Trong quy trình phát hành, nhóm phát triển có thể tách debug symbols thành tệp riêng hoặc lưu chúng trong kho lưu trữ theo phiên bản để giảm kích thước gói phân phối mà vẫn có thể phân tích bản dựng đã phát hành.

Muốn ánh xạ chính xác, debugger cần đúng thông tin của đúng bản dựng. Nếu dùng binary của phiên bản A nhưng ghép với debug symbols của phiên bản B, địa chỉ có thể được diễn giải thành dòng hoặc tên hàm sai. Vì vậy, cần lưu định danh bản dựng, mã build ID hoặc thông tin tương đương, cùng debug symbols tương ứng và mã nguồn đúng phiên bản.

## 5. Quan sát lỗi native bằng debugger

Với chương trình C hoặc C++, có thể yêu cầu compiler sinh thông tin gỡ lỗi. Ví dụ trên GCC hoặc Clang:

```bash
gcc -g -Og -fno-omit-frame-pointer -Wall -Wextra app.c -o app
```

Trong đó:

- `-g` yêu cầu sinh thông tin gỡ lỗi.
- `-Og` bật mức tối ưu hóa có cân nhắc khả năng gỡ lỗi; khi cần hành vi đơn giản nhất để học hoặc cô lập lỗi, có thể thử `-O0`.
- `-fno-omit-frame-pointer` giữ frame pointer trên những nền tảng và cấu hình compiler hỗ trợ, có thể giúp một số công cụ lần theo stack dễ hơn.
- `-Wall -Wextra` bật thêm cảnh báo biên dịch để phát hiện một số vấn đề trước khi chạy.

Sau đó mở chương trình bằng GDB:

```text
gdb ./app
(gdb) run
(gdb) bt
(gdb) frame 0
(gdb) info args
(gdb) info locals
```

`run` bắt đầu chương trình; `bt` (backtrace) in chuỗi frame; `frame 0` chọn frame hiện tại ở đầu stack trace; `info args` và `info locals` yêu cầu debugger hiển thị tham số và biến cục bộ mà nó có thể xác định. Các lệnh này chỉ có ý nghĩa khi chương trình dừng tại một điểm mà debugger có thể quan sát, chẳng hạn breakpoint, ngoại lệ được cấu hình để dừng hoặc tín hiệu gây crash.

Nếu chỉ có một địa chỉ lệnh từ log hoặc core dump, công cụ `addr2line` có thể giúp ánh xạ địa chỉ về vị trí nguồn khi có binary và debug information tương ứng:

```bash
addr2line -e ./app -f -C 0x401234
```

`-e` chỉ định tệp thực thi, `-f` yêu cầu in tên hàm và `-C` giải mã tên C++ đã được mã hóa. Địa chỉ trong ví dụ chỉ mang tính minh họa. Với chương trình dùng PIE, thư viện dùng chung hoặc ASLR, cần xác định đúng địa chỉ tương đối của module theo cách công cụ và hệ điều hành yêu cầu; không thể luôn lấy nguyên địa chỉ tuyệt đối trong log rồi truyền trực tiếp cho `addr2line`.

## 6. Tối ưu hóa làm thay đổi điều debugger nhìn thấy

Debug information không thể làm cho mã máy giữ nguyên hình dạng của mã nguồn. Khi tối ưu hóa, compiler có thể:

- Inline một hàm, khiến lời gọi hàm không còn tương ứng với một frame vật lý riêng.
- Loại bỏ biến không còn cần thiết hoặc giữ giá trị trong thanh ghi thay vì một ô nhớ cố định.
- Gộp, tách hoặc sắp xếp lại lệnh; một dòng nguồn có thể tương ứng với nhiều đoạn lệnh, hoặc nhiều dòng nguồn cùng liên hệ với một vùng lệnh.
- Loại bỏ nhánh không thể xảy ra theo giả định tối ưu hóa, hoặc biến đổi biểu thức theo quy tắc của ngôn ngữ.
- Thực hiện tail-call optimization, làm một số frame của hàm gọi không còn xuất hiện như dự kiến.

Vì vậy, debugger có thể báo biến là `<optimized out>`, nhảy đến dòng nguồn có vẻ chưa được thực thi, hoặc hiển thị stack trace thiếu một số hàm. Đây không nhất thiết là lỗi của debugger; trạng thái máy sau tối ưu hóa có thể không còn biểu diễn một-một trạng thái nguồn ban đầu.

Khi tái hiện lỗi, nên bắt đầu với bản dựng có debug information và mức tối ưu hóa phù hợp để dễ quan sát. Tuy nhiên, nếu lỗi chỉ xuất hiện trong bản phát hành tối ưu hóa, cần giữ lại đúng binary phát hành và debug symbols của nó rồi phân tích chính bản dựng đó. Biên dịch lại với `-O0` có thể làm thay đổi thời điểm, bố trí bộ nhớ hoặc lịch thực thi, khiến lỗi khó tái hiện hoặc biến mất.

## 7. Quy trình điều tra từ thông báo lỗi đến nguyên nhân

Một quy trình thực tế có thể thực hiện theo các bước sau:

1. **Ghi nhận bối cảnh.** Lưu toàn bộ thông báo lỗi, stack trace, đầu vào, cấu hình, phiên bản chương trình, hệ điều hành và thời điểm xảy ra. Với chương trình nhiều luồng, ghi nhận cả tên luồng và stack trace liên quan nếu có.
2. **Phân loại giai đoạn.** Xác định lỗi đến từ compiler, linker, loader hay runtime. Đừng tìm stack trace của chương trình nếu compiler chưa tạo ra chương trình có thể chạy.
3. **Xác định bản dựng.** Đối chiếu binary, thư viện, debug symbols và mã nguồn theo cùng phiên bản hoặc build ID. Kiểm tra xem symbols có bị strip hoặc tách sang tệp riêng không.
4. **Tìm frame đầu tiên có ý nghĩa.** Với ngoại lệ, xem nơi ngoại lệ được tạo và các phần `Caused by`. Với crash native, lấy backtrace trong debugger hoặc từ core dump. Đọc các frame gọi phía sau để hiểu đường đi.
5. **Kiểm tra trạng thái.** Xem tham số, biến cục bộ, giá trị trả về, địa chỉ bộ nhớ và dữ liệu đầu vào quanh frame liên quan. Nếu biến đã bị tối ưu hóa, dùng log, breakpoint ở điểm sớm hơn hoặc bản dựng có mức tối ưu hóa khác để bổ sung bằng chứng.
6. **Lần ngược dữ liệu.** Xác định hàm nào tạo ra giá trị không hợp lệ, điều kiện nào chưa được kiểm tra hoặc trạng thái dùng chung nào bị thay đổi ngoài dự kiến.
7. **Kiểm chứng giả thuyết.** Tạo trường hợp tái hiện nhỏ, thêm kiểm tra hoặc breakpoint có mục tiêu, sửa nguyên nhân và chạy lại kiểm thử liên quan. Một stack trace phù hợp với giả thuyết chưa đủ để chứng minh giả thuyết đó đúng.

Ví dụ, nếu stack trace chỉ ra lỗi xảy ra trong `chia()`, việc thay phép chia bằng một biểu thức khác có thể chỉ che triệu chứng. Cần kiểm tra vì sao tham số mẫu số bằng 0: dữ liệu đầu vào sai, phép tính trước đó trả về 0, hay hàm gọi đã dùng sai quy ước. Sửa ở nơi dữ liệu trở nên không hợp lệ thường giúp ngăn lỗi xuất hiện ở nhiều vị trí khác.

## 8. Những giới hạn cần nhớ

- Stack trace là ảnh chụp một đường thực thi tại một thời điểm. Nó không tự giải thích vì sao dữ liệu có giá trị hiện tại và không thay thế log hoặc lịch sử sự kiện.
- Stack trace của ngoại lệ có thể bị cắt, được bọc hoặc được tạo lại khi ngoại lệ được ném lại. Hãy đọc cả nguyên nhân gốc và ngữ cảnh xử lý.
- Mã bất đồng bộ có thể chuyển công việc giữa các luồng hoặc tác vụ. Stack trace đồng bộ thông thường có thể không thể hiện đầy đủ quan hệ nhân quả giữa tác vụ gọi và tác vụ tiếp tục.
- Thiếu debug information thường làm mất tên biến, kiểu hoặc số dòng chi tiết; chương trình vẫn có thể chạy. Ngược lại, có debug symbols cũng không bảo đảm mọi biến và frame đều khôi phục được.
- Stack trace có thể chứa đường dẫn máy phát triển, tên module, tên hàm và chi tiết nội bộ. Khi chia sẻ log ra ngoài, cần xem xét thông tin nào được phép công bố.
- Lỗi logic có thể không tạo ngoại lệ hay crash. Khi chương trình chạy hết nhưng kết quả sai, breakpoint, log có cấu trúc, kiểm thử và quan sát trạng thái vẫn cần thiết.

## 9. Tự kiểm tra

**Tình huống 1:** Compiler báo `undefined reference to ...` khi liên kết một chương trình C. Đây có phải stack trace runtime không?

Không. Đây là lỗi liên kết: linker không tìm thấy định nghĩa symbol cần thiết. Cần kiểm tra tệp đối tượng, thư viện, thứ tự liên kết và cấu hình build.

**Tình huống 2:** Stack trace Java có ba frame `chia`, `tinhTong`, `main`. Nên đọc theo hướng nào?

Đọc từ frame đầu tiên là nơi ngoại lệ được ghi nhận, sau đó lần theo các frame tiếp theo để biết hàm nào gọi hàm đó. Có thể diễn giải đường đi từ `main` đến `tinhTong` rồi `chia`, nhưng nguyên nhân dữ liệu sai vẫn cần được kiểm tra.

**Tình huống 3:** GDB hiển thị một biến là `<optimized out>`. Điều đó có chứng minh biến không tồn tại trong mã nguồn không?

Không. Compiler có thể đã loại bỏ biến, thay thế nó bằng biểu thức khác hoặc giữ giá trị trong vị trí mà debugger không thể khôi phục tại thời điểm dừng. Hãy thử breakpoint sớm hơn, xem thanh ghi và mã máy khi cần, hoặc tạo bản dựng phục vụ gỡ lỗi.

**Tình huống 4:** Một crash chỉ xuất hiện trong bản phát hành `-O2`, nhưng biến mất khi biên dịch `-O0`. Có thể kết luận lỗi đã được sửa không?

Không. Mức tối ưu hóa có thể thay đổi bố trí bộ nhớ, thứ tự lệnh và thời điểm thực thi. Cần giữ binary phát hành, symbols tương ứng và dữ liệu tái hiện để điều tra trong điều kiện gần với môi trường lỗi.

## Kết luận

Thông báo biên dịch giúp phát hiện lỗi trước khi chương trình chạy; stack trace giúp lần theo chuỗi lời gọi khi chương trình đang thực thi hoặc dừng bất thường. Debug symbols bổ sung ánh xạ từ địa chỉ và trạng thái máy về mã nguồn để debugger hiển thị hàm, dòng và biến có thể khôi phục. Khi kết hợp đúng stack trace, symbols, binary và mã nguồn cùng bản dựng, người lập trình có thể chuyển từ một thông báo lỗi rời rạc sang việc kiểm tra có hệ thống đường đi và trạng thái đã dẫn đến lỗi.
