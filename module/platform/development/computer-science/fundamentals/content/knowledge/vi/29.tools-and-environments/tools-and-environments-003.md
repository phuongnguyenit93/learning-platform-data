# Luồng vào ra chuẩn, chuyển hướng và kết nối lệnh qua pipe

## 1. Vì sao chương trình dòng lệnh có thể ghép với nhau?

Trong chương **Công cụ và môi trường** của nền tảng khoa học máy tính, một ý tưởng quan trọng là **tách xử lý dữ liệu khỏi nơi dữ liệu đến và nơi kết quả đi**. Một chương trình có thể đọc thông tin từ bàn phím, từ file hoặc từ một chương trình khác mà không cần viết ba thuật toán xử lý khác nhau. Tương tự, chương trình có thể in kết quả ra màn hình, lưu vào file hoặc chuyển kết quả cho chương trình kế tiếp.

Trên các hệ điều hành kiểu Unix, cơ chế này chủ yếu dựa trên **ba luồng chuẩn** và các thao tác **chuyển hướng (redirection)**, **đường ống (pipe)** của shell. Chẳng hạn, một lệnh tìm dòng chứa từ khóa có thể trở thành một bước trong chuỗi lọc, đếm và sắp xếp dữ liệu mà không cần sửa mã nguồn của lệnh đó.

Ba khái niệm cần phân biệt:

- **Luồng chuẩn:** kênh chương trình dùng để nhận dữ liệu, xuất kết quả và báo lỗi.
- **Chuyển hướng:** quy định một luồng sẽ lấy dữ liệu từ đâu hoặc ghi dữ liệu tới đâu.
- **Pipe:** nối đầu ra của một lệnh với đầu vào của lệnh khác để tạo luồng xử lý.

Bài học tập trung vào **Bash và các shell POSIX** trong Linux/macOS; ở cuối bài có phần đối chiếu với **PowerShell trên Windows**. Cú pháp của hai họ shell có những điểm khác biệt, cần xác định môi trường đang dùng trước khi sao chép lệnh.

## 2. Ba luồng chuẩn: stdin, stdout và stderr

Khi một tiến trình dòng lệnh thông thường được khởi tạo, nó có các kênh vào ra chuẩn:

| Luồng | Tên đầy đủ | Mã file descriptor thường dùng | Vai trò | Mặc định khi chạy trong terminal |
| --- | --- | ---: | --- | --- |
| **stdin** | Standard input | **0** | Nhận dữ liệu đầu vào | Bàn phím/terminal |
| **stdout** | Standard output | **1** | Xuất kết quả thông thường | Màn hình/terminal |
| **stderr** | Standard error | **2** | Xuất thông báo lỗi, chẩn đoán | Màn hình/terminal |

**File descriptor (FD)** là một số nguyên mà tiến trình dùng để tham chiếu tới một đầu mút I/O do hệ điều hành quản lý. Theo quy ước POSIX, ba descriptor ban đầu thường mang số **0, 1, 2**. Chúng không bắt buộc luôn gắn với terminal: shell có thể thay thế chúng bằng file, pipe hoặc những đầu mút khác **trước khi chạy lệnh**.

```text
                         TIẾN TRÌNH
  Bàn phím/file/pipe --> [ stdin  (FD 0) ]
                          | xử lý |
  Terminal/file/pipe <-- [ stdout (FD 1) ]
  Terminal/file/pipe <-- [ stderr (FD 2) ]
```

Điểm mấu chốt: **stdout và stderr là hai kênh riêng**, dù mặc định cả hai có thể cùng hiện trên màn hình. Điều này cho phép lưu kết quả để xử lý tiếp mà vẫn nhìn thấy thông báo lỗi.

### 2.1. Ví dụ Python: cùng một chương trình, nhiều cách nối luồng

Tạo file `phan_tich.py`:

```python
import sys

for dong in sys.stdin:
    gia_tri = dong.strip()
    if not gia_tri:
        continue
    try:
        so = int(gia_tri)
    except ValueError:
        print(f"Bo qua gia tri khong hop le: {gia_tri}", file=sys.stderr)
        continue
    print(so * so)
```

Chương trình đọc từng dòng từ `sys.stdin`. Một dòng chuyển được thành số nguyên thì bình phương được ghi ra `sys.stdout` (mặc định của `print`); dòng sai định dạng được báo qua `sys.stderr`.

Trong Bash, chạy:

```bash
printf '2\nabc\n4\n' | python3 phan_tich.py
```

Kết quả thông thường trên **stdout** gồm:

```text
4
16
```

Thông báo riêng trên **stderr**:

```text
Bo qua gia tri khong hop le: abc
```

Hai loại thông tin có thể cùng xuất hiện trên terminal, và thứ tự nhìn thấy trên màn hình **không nhất thiết phản ánh một thứ tự tuyệt đối** khi cơ chế đệm đầu ra khác nhau. Ví dụ cho thấy một chương trình có thể tiếp tục xử lý dữ liệu hợp lệ sau khi phát hiện một dòng đầu vào lỗi; đó là lựa chọn thiết kế của chương trình, không phải đặc tính bắt buộc của mọi công cụ.

### 2.2. Một chương trình có bắt buộc dùng đủ ba luồng không?

Không. Có chương trình không đọc stdin, có chương trình chỉ xuất ra file do nó tự mở, và có chương trình không in gì. Ba luồng chuẩn là **giao diện I/O mặc định**, không giới hạn chương trình chỉ được dùng ba file descriptor. Một server có thể mở socket, file, pipe và nhiều tài nguyên I/O khác.

Khái niệm này kết nối với hệ điều hành: shell tạo tiến trình, chuẩn bị các descriptor, rồi chương trình chạy với những kênh đầu vào/đầu ra đã được thiết lập. Vì vậy một công cụ chỉ cần biết cách đọc stdin và ghi stdout đã có thể phối hợp với rất nhiều công cụ khác.

## 3. Chuyển hướng đầu ra: `>` và `>>`

Trong Bash/POSIX shell, ký hiệu `>` thay đổi đích của **stdout**:

```bash
printf 'Xin chao\n' > ket_qua.txt
```

Thay vì hiện trên terminal, nội dung được ghi vào `ket_qua.txt`. Nếu file chưa có, shell thường tạo file; **nếu file đã có, `>` thường cắt ngắn (truncate) nội dung cũ trước khi lệnh chạy**. Đó là lý do cần kiểm tra tên file và đường dẫn trước khi chạy một lệnh có `>`.

Ký hiệu `>>` dùng để **ghi nối vào cuối file (append)**:

```bash
printf 'Lan 1\n' > nhat_ky.txt
printf 'Lan 2\n' >> nhat_ky.txt
```

File `nhat_ky.txt` sẽ có nội dung:

```text
Lan 1
Lan 2
```

### 3.1. Chọn khi nào ghi đè và khi nào ghi nối

| Cú pháp | Đối tượng mặc định | Hành vi thường gặp | Khi phù hợp |
| --- | --- | --- | --- |
| `lenh > file` | stdout | Tạo mới hoặc ghi đè nội dung file | Kết quả xuất mới cần thay thế bản cũ |
| `lenh >> file` | stdout | Tạo file hoặc nối thêm cuối file | Thu thập kết quả theo nhiều lần chạy |
| `lenh 1> file` | stdout (FD 1) | Tương đương `>` | Khi muốn ghi rõ descriptor |
| `lenh 1>> file` | stdout (FD 1) | Tương đương `>>` | Khi cần nhấn mạnh luồng đầu ra |

Chuyển hướng là thao tác do shell thiết lập, không yêu cầu chương trình hiểu ký hiệu `>`. Khi viết `printf 'OK\n' > kq.txt`, lệnh `printf` nhận đối số `OK`; shell chịu trách nhiệm nối stdout đến file `kq.txt`.

### 3.2. Đường dẫn, khoảng trắng và lỗi khó nhận ra

Nên đặt tên file có khoảng trắng trong dấu nháy:

```bash
printf 'du lieu\n' > "bao cao hom nay.txt"
```

Trong shell, dấu `>` là **toán tử cú pháp**, không phải phần của chuỗi nằm trong dấu nháy. Vì vậy:

```bash
printf '%s\n' "gia tri > 10"
```

sẽ in nguyên văn `gia tri > 10`, không chuyển hướng đầu ra.

Khi shell không có quyền ghi file hoặc thư mục đích không tồn tại, việc thiết lập chuyển hướng có thể thất bại **trước khi chương trình bắt đầu chạy**. Nếu người dùng thấy một thông báo kiểu “Permission denied”, hãy kiểm tra quyền, đường dẫn và môi trường thực thi trước khi đổ lỗi cho thuật toán của chương trình.

## 4. Chuyển hướng đầu vào: `<`

Ký hiệu `<` đưa nội dung file thành **stdin** của lệnh:

```bash
cat > so.txt <<'EOF'
2
3
4
EOF

python3 phan_tich.py < so.txt
```

Trong ví dụ trên, đoạn `<<'EOF'` là **here-document**: shell nhận nhiều dòng văn bản đến dấu `EOF` làm dữ liệu cung cấp cho lệnh `cat`, rồi `cat` ghi chúng ra file `so.txt`. Đây là một cách tạo file ví dụ bằng Bash/POSIX shell; nó khác với `<`, vốn đọc từ file đã có.

Lệnh `python3 phan_tich.py < so.txt` không cần biết tên file `so.txt` trong mã Python. Nó chỉ liên tục đọc từ stdin đến khi nhận tín hiệu **kết thúc luồng (EOF, end-of-file)**, lúc đó vòng lặp `for dong in sys.stdin` dừng.

Có thể thay lệnh trên bằng dữ liệu nhập từ bàn phím khi chạy `python3 phan_tich.py` trực tiếp. Trong terminal Unix, tổ hợp **Ctrl+D** trên dòng trống thường gửi điều kiện EOF cho đầu vào terminal; trên Windows console, cách nhập EOF khác tùy môi trường.

### 4.1. Khi nào chọn file đối số, khi nào chọn stdin?

Hai cách sau có thể tương đương **với công cụ hỗ trợ cả hai hình thức**:

```bash
sort so.txt
sort < so.txt
```

Cách thứ nhất truyền **đường dẫn file qua đối số**; cách thứ hai chuyển nội dung file qua **stdin**. Sự khác biệt quan trọng khi công cụ cần mở nhiều file, biết tên file, tìm kiếm ngẫu nhiên hoặc khi đầu vào đến từ một pipe không có đường dẫn. Không phải lệnh nào cũng nhận dữ liệu từ stdin; cần xem giao diện của chính công cụ đó.

### 4.2. Chuyển hướng cả đầu vào lẫn đầu ra

```bash
sort < so.txt > so_da_sap_xep.txt
```

Luồng dữ liệu:

```text
so.txt --(stdin)--> sort --(stdout)--> so_da_sap_xep.txt
```

Không dùng cùng một file làm cả đầu vào và đích ghi đè theo cách:

```bash
# Không chạy cách này nếu muốn giữ dữ liệu ban đầu:
sort < so.txt > so.txt
```

Vì shell có thể truncate `so.txt` khi chuẩn bị chuyển hướng, lệnh sẽ đọc dữ liệu đã bị xóa hoặc rỗng. Hãy ghi sang **file tạm khác tên**, xác minh kết quả rồi thay thế file cũ theo quy trình kiểm soát thích hợp.

## 5. Chuyển hướng lỗi: `2>`, `2>>` và `2>&1`

Vì **stderr** có FD 2, ta có thể chuyển thông báo lỗi sang file mà không đụng tới stdout:

```bash
python3 phan_tich.py < du_lieu.txt > thanh_cong.txt 2> loi.txt
```

Kết quả hợp lệ đi vào `thanh_cong.txt`, còn thông báo dòng không hợp lệ đi vào `loi.txt`. Với `2>> loi.txt`, lỗi mới được **nối thêm** vào file lỗi, tương tự `>>` cho stdout.

### 5.1. Khi cần gộp stdout và stderr

```bash
python3 phan_tich.py < du_lieu.txt > toan_bo.log 2>&1
```

Đọc cú pháp này theo thứ tự từ trái sang phải:

1. `> toan_bo.log`: đưa **stdout (FD 1)** vào `toan_bo.log`.
2. `2>&1`: đưa **stderr (FD 2)** tới **cùng đích hiện tại** mà FD 1 đang tham chiếu.

Vì vậy cả kết quả và thông báo lỗi được ghi vào `toan_bo.log`. Trong Bash, `&>` là một cú pháp rút gọn để chuyển cả stdout và stderr, nhưng `> file 2>&1` có tính quen thuộc/khả chuyển tốt hơn giữa nhiều shell POSIX.

**Thứ tự chuyển hướng có ý nghĩa:**

```bash
lenh > ket_qua.log 2>&1
lenh 2>&1 > ket_qua.log
```

Ở dòng đầu, cả hai luồng đều đi vào file. Ở dòng thứ hai, stderr được nối tới stdout **trước khi** stdout chuyển sang file: nếu stdout ban đầu là terminal, stderr tiếp tục hiện ở terminal, trong khi stdout đi vào file. `2>&1` là **sao chép đích descriptor ở thời điểm áp dụng**, không phải liên kết động với mọi lần thay đổi FD 1 sau này.

### 5.2. Phân biệt kết quả dữ liệu và thông báo chẩn đoán

Một chương trình có thể báo tiến độ như “đang tải…” trên stderr ngay cả khi không có lỗi. Vì vậy **stderr không đồng nghĩa mọi dòng trên đó đều là lỗi nghiêm trọng**; nó là kênh tách thông báo chẩn đoán khỏi kết quả dữ liệu. Ngược lại, một chương trình thiết kế chưa tốt có thể in lỗi ra stdout. Hãy dựa vào **giao ước của chương trình và mã thoát**, không suy diễn chỉ từ tên luồng.

Trong ứng dụng lớn, việc tách luồng giúp hệ thống thu thập log xử lý lỗi, đo số thông báo và giữ stdout ở định dạng ổn định để máy khác dễ tiêu thụ.

## 6. Pipe: biến nhiều lệnh nhỏ thành một quy trình

Ký hiệu **`|`** nối **stdout** của lệnh bên trái với **stdin** của lệnh bên phải:

```bash
printf 'cam\ntao\nchuoi\n' | sort
```

Kết quả:

```text
cam
chuoi
tao
```

Trong một pipeline, `printf` tạo văn bản, `sort` nhận văn bản và sắp xếp. Không cần file trung gian, và `sort` không phải biết dữ liệu đến từ `printf`.

```mermaid
flowchart LR
    A["Lệnh A<br/>stdout (FD 1)"] -->|"pipe"| B["stdin (FD 0)<br/>Lệnh B"]
    B -->|"stdout"| C["Terminal hoặc lệnh kế tiếp"]
    A -.->|"stderr độc lập"| D["Terminal hoặc file lỗi"]
```

**Đặc điểm quan trọng:** `|` thường chỉ nối **stdout**, còn **stderr của lệnh trái vẫn tách riêng**. Dòng lỗi không tự đi qua bộ lọc ở vế phải:

```bash
python3 phan_tich.py < du_lieu.txt | sort -n
```

Nếu `du_lieu.txt` chứa dữ liệu không hợp lệ, các số hợp lệ đã bình phương sẽ được `sort -n` sắp xếp, còn cảnh báo từ Python vẫn hiện ở terminal, trừ khi stderr được chuyển hướng riêng.

### 6.1. Ghép ba, bốn bước xử lý

Giả sử file `truy_cap.txt` lưu mỗi dòng một mã trạng thái đơn giản: `OK` hoặc `FAIL`. Ta muốn **đếm số lần xuất hiện của từng dòng trạng thái**:

```bash
cat > truy_cap.txt <<'EOF'
OK
FAIL
OK
OK
FAIL
EOF

sort truy_cap.txt | uniq -c | sort -nr
```

Kết quả điển hình:

```text
      3 OK
      2 FAIL
```

Giải thích từng bước:

1. `sort truy_cap.txt` gom các dòng giống nhau đứng cạnh nhau.
2. `uniq -c` đếm **các dòng giống nhau liên tiếp**; nếu không sắp xếp trước, những dòng `OK` nằm rải rác sẽ được tính thành nhiều nhóm.
3. `sort -nr` sắp xếp giảm dần theo số ở đầu dòng.

Ví dụ này minh họa **composition**: công cụ đơn giản, có giao diện văn bản thống nhất, có thể tổ hợp thành một phép xử lý phức tạp hơn. Đây là một ý tưởng nền tảng trong thiết kế phần mềm và tư duy thuật toán: mỗi bước có trách nhiệm nhỏ, dễ kiểm tra đầu vào/đầu ra, rồi ghép thành quy trình.

### 6.2. Ví dụ lọc, cắt cột và thống kê

Với dữ liệu có định dạng cố định:

```text
OK,lan
FAIL,mai
OK,linh
OK,lan
FAIL,lan
```

Lưu các dòng đó vào `ket_qua_giao_dich.txt`, sau đó chạy:

```bash
grep '^OK,' ket_qua_giao_dich.txt |
  cut -d',' -f2 |
  sort |
  uniq -c |
  sort -nr
```

Đầu ra điển hình:

```text
      2 lan
      1 linh
```

Các đoạn chạy cùng một pipeline: `grep` chọn dòng bắt đầu bằng `OK,`, `cut` lấy trường tên, `sort` gom tên giống nhau và `uniq -c` đếm. Đây chỉ là **dữ liệu phân tách đơn giản**: nếu trường chứa dấu phẩy nằm trong dấu nháy hoặc có xuống dòng, `cut -d','` không phải công cụ phân tích CSV đầy đủ; nên dùng thư viện CSV khi dữ liệu thực có quy tắc trích dẫn phức tạp.

Đặt dấu `|` ở cuối dòng cho phép tiếp tục lệnh trên dòng kế tiếp trong Bash. Nếu chuyển đoạn trên vào công cụ tạo script, cần giữ dấu pipe giữa các bước; dấu xuống dòng tùy tiện có thể làm shell hiểu thành lệnh riêng.

### 6.3. `tee`: vừa lưu vừa chuyển tiếp

```bash
sort truy_cap.txt | tee da_sap_xep.txt | uniq -c
```

`tee` **ghi một bản sao dữ liệu nhận từ stdin vào file** và đồng thời ghi dữ liệu đó ra stdout cho lệnh tiếp theo. Vì vậy ta vừa giữ bản trung gian `da_sap_xep.txt` để kiểm tra, vừa tiếp tục đếm với `uniq -c`. Mặc định `tee` có thể ghi đè file; `tee -a` nối thêm nội dung.

Nếu cần thấy kết quả trên màn hình đồng thời lưu file:

```bash
sort truy_cap.txt | uniq -c | tee bao_cao.txt
```

Kết quả vẫn được hiển thị qua stdout cuối pipeline và đồng thời được lưu trong `bao_cao.txt`.

## 7. Pipe hoạt động bên dưới hệ điều hành như thế nào?

Khi thực hiện `A | B` trong một shell Unix, shell thường tạo một **pipe do kernel quản lý**, khởi chạy các tiến trình cần thiết, nối stdout của A vào đầu ghi và stdin của B vào đầu đọc của pipe. Kernel chuyển các byte do A ghi sang B đọc.

Pipe là một luồng byte có **bộ đệm hữu hạn**:

- Nếu A ghi nhanh hơn B đọc và bộ đệm đầy, thao tác ghi của A thường phải chờ (với I/O chặn thông thường): đây là **backpressure**.
- Nếu B cần đọc nhưng chưa có dữ liệu, thao tác đọc có thể chờ cho tới khi có dữ liệu hoặc khi đầu ghi đóng.
- Khi mọi đầu ghi của pipe đã được đóng và dữ liệu còn trong bộ đệm đã được đọc hết, B nhận điều kiện **EOF**.
- Nếu không còn đầu đọc và A tiếp tục ghi, trên hệ Unix A có thể nhận tín hiệu **SIGPIPE** hoặc thao tác ghi gặp lỗi tương ứng; hành vi hiển thị tùy ngôn ngữ và tiến trình.

Khái niệm này có liên hệ với **hệ điều hành, lập lịch tiến trình và đồng bộ hóa**: A và B thường có thể chạy đồng thời, thay vì A luôn phải hoàn tất toàn bộ công việc rồi B mới bắt đầu. Tuy nhiên, một số chương trình như `sort` cần giữ nhiều dữ liệu trong bộ nhớ hoặc file tạm để có thể tạo đầu ra đã sắp xếp; do đó *có pipe* không đồng nghĩa mọi bước đều xử lý từng dòng ngay lập tức.

### 7.1. Dữ liệu có thể bị giữ lại trong bộ đệm

Chương trình có thể tự đệm stdout; khi stdout kết nối đến pipe thay vì terminal, chế độ đệm có thể khác. Kết quả là B chưa nhận dữ liệu ngay dù A đã xử lý xong một phần. Ví dụ, một chương trình dùng `print` nhưng không flush có thể khiến tiến trình kế chậm nhìn thấy đầu ra.

Các phương án khắc phục tùy ngôn ngữ và yêu cầu:

- Python có thể sử dụng `print(..., flush=True)` hoặc cách cấu hình stdout không đệm thích hợp.
- Công cụ tạo dữ liệu có thể chủ động flush sau các bản ghi cần xử lý tức thời.
- Với luồng thời gian thực, tránh các bước phải chờ hết toàn bộ dữ liệu nếu mục tiêu là phản hồi sớm.

**Không mặc định pipe là giao thức truyền bản ghi.** Một lần ghi có thể được chia thành nhiều lần đọc; newline là quy ước phân tách dòng của công cụ xử lý văn bản, không phải ranh giới bắt buộc của pipe. Khi truyền dữ liệu nhị phân hoặc giao thức tự thiết kế, phải định nghĩa rõ cách xác định độ dài và ranh giới thông điệp.

### 7.2. Pipe thường không cần lưu file trung gian

Một pipeline như:

```bash
cat du_lieu.txt | grep 'can_tim' | wc -l
```

sử dụng một hoặc nhiều pipe để chuyển dữ liệu giữa tiến trình. Nếu chỉ cần tìm trong một file, viết ngắn hơn:

```bash
grep 'can_tim' du_lieu.txt | wc -l
```

Lệnh `cat` đầu tiên không cần thiết trong ví dụ này vì `grep` tự đọc được file. Dù vậy, `cat` vẫn có ích khi ghép nhiều nguồn hoặc khi dữ liệu được tạo ở bước khác. Tối giản pipeline giúp giảm tiến trình và tăng tính dễ đọc, nhưng không cần tránh pipe khi nó mô tả một thao tác kết hợp rõ ràng.

## 8. Pipeline, mã thoát và phát hiện lỗi chính xác

Mỗi lệnh thường kết thúc với **mã thoát (exit status)**; trong shell Unix, **0** theo quy ước biểu thị thành công, giá trị **khác 0** thường báo lỗi hoặc tình trạng không đạt điều kiện cụ thể. Exit status là thông tin **khác** với stdout và stderr:

```bash
grep 'khong_ton_tai' truy_cap.txt
printf 'Ma thoat: %s\n' "$?"
```

Với `grep`, mã **1** thường có nghĩa không tìm thấy dòng khớp, còn mã **2** thường biểu thị lỗi truy cập hoặc cú pháp (có thể phụ thuộc phiên bản/công cụ). Cần đọc tài liệu của từng lệnh trước khi diễn giải mọi giá trị khác 0 là cùng một loại lỗi.

### 8.1. Mã thoát mặc định của pipeline

Trong Bash/POSIX shell, mã thoát của `A | B` **mặc định là mã thoát của lệnh cuối B** (nếu không dùng tùy chọn khác):

```bash
false | cat
printf 'pipeline status: %s\n' "$?"
```

Thông thường kết quả là `0`: lệnh `false` trả mã 1, nhưng `cat` đọc hết đầu vào rỗng và kết thúc thành công. Vì vậy nếu chỉ nhìn `$?` sau pipeline, ta có thể bỏ sót lỗi ở những bước đầu.

Trong **Bash**, có thể bật `pipefail`:

```bash
set -o pipefail
false | cat
printf 'pipeline status: %s\n' "$?"
```

Giờ kết quả là `1`. Với `pipefail`, trạng thái của pipeline là mã thoát khác 0 ở **bước thất bại bên phải nhất**, hoặc 0 nếu tất cả thành công. Đây là tính năng của Bash và một số shell khác, **không phải tùy chọn POSIX bắt buộc ở mọi shell `sh`**.

Bash còn cung cấp mảng `PIPESTATUS` chứa mã thoát từng thành phần. Cần đọc hoặc sao chép mảng đó **ngay sau pipeline**, vì chạy một lệnh khác có thể thay thế thông tin:

```bash
false | true
trang_thai=("${PIPESTATUS[@]}")
printf 'Buoc 1=%s, buoc 2=%s\n' "${trang_thai[0]}" "${trang_thai[1]}"
```

### 8.2. Khi `head` đóng pipe sớm

Nếu B chỉ cần vài dòng đầu:

```bash
lenh_tao_nhieu_du_lieu | head -n 5
```

`head` có thể đọc đủ 5 dòng rồi đóng đầu đọc; chương trình bên trái vẫn cố ghi có thể gặp **SIGPIPE**. Với `pipefail`, pipeline đôi khi bị đánh dấu thất bại do bước tạo dữ liệu gặp SIGPIPE dù mục đích *lấy 5 dòng đầu* đã đạt. Khi đó, phân tích theo ngữ cảnh của pipeline; không nên tắt mọi kiểm tra lỗi chỉ để báo thành công.

Một vấn đề khác là **pipeline có thể không làm thất bại toàn bộ chương trình nếu kết quả sai chỉ được in ra stdout**. Vì vậy kiểm thử cần xem nội dung kết quả, ranh giới dữ liệu, số lượng bản ghi và mã thoát, thay vì chỉ dựa vào một thông báo cuối.

## 9. Chuỗi lệnh, chuyển hướng và pipe khác nhau ra sao?

Những ký hiệu trông khá giống nhau nhưng mang ý nghĩa khác:

| Cú pháp Bash/POSIX | Ý nghĩa | Có nối dữ liệu stdout sang stdin không? |
| --- | --- | --- |
| `A ; B` | Chạy A rồi đến B, không phụ thuộc A thành công hay thất bại | **Không** |
| `A && B` | Chỉ chạy B khi A trả mã 0 | **Không** |
| `A || B` | Chỉ chạy B khi A trả mã khác 0 | **Không** |
| `A | B` | Kết nối stdout A với stdin B thành pipeline | **Có** |
| `A > file` | Chuyển stdout A tới file | **Không**, đích là file |
| `A < file` | Lấy stdin A từ file | **Không**, nguồn là file |
| `A 2> loi.log` | Chuyển stderr A tới file | **Không**, đích là file |

Ví dụ:

```bash
mkdir -p ket_qua && printf 'OK\n' > ket_qua/trang_thai.txt
```

Đây là **điều khiển thực thi theo mã thoát**: nếu tạo thư mục thành công, lệnh `printf` mới chạy. Không có dữ liệu nào được truyền qua pipe giữa `mkdir` và `printf`.

Nếu đang sử dụng **PowerShell 5.1**, toán tử `&&` và `||` **không có cùng cú pháp được hỗ trợ như Bash**; đừng sao chép ví dụ Bash vào mọi loại terminal. PowerShell 7 trở lên có bổ sung toán tử pipeline chain, nhưng cách diễn giải và hành vi native command vẫn cần kiểm tra theo phiên bản.

## 10. PowerShell và Unix shell: cùng ý tưởng, khác mô hình dữ liệu

Trên Windows, **PowerShell** cũng có pipeline `|`, chuyển hướng đầu ra và các luồng thông tin, nhưng PowerShell không chỉ truyền văn bản như pipeline POSIX thông thường. **Giữa các cmdlet PowerShell**, pipeline chủ yếu chuyển **đối tượng .NET**. Khi phối hợp với chương trình native như `python.exe` hoặc `sort.exe`, shell phải chuyển đổi giữa đối tượng/văn bản/byte theo quy tắc và phiên bản tương ứng.

Đây là ví dụ PowerShell dùng cmdlet:

```powershell
'OK', 'FAIL', 'OK', 'OK', 'FAIL' |
    Group-Object |
    Sort-Object Count -Descending |
    Select-Object Name, Count
```

Ở đây, `Group-Object` tạo **đối tượng nhóm** có thuộc tính `Name` và `Count`; `Sort-Object` sắp xếp theo thuộc tính `Count`. Cách tư duy khác với `sort | uniq -c | sort -nr` của các công cụ văn bản Unix.

### 10.1. Đọc và ghi file trong PowerShell

```powershell
Get-Content -LiteralPath 'truy_cap.txt' |
    Group-Object |
    Sort-Object Count -Descending |
    Select-Object Name, Count
```

Muốn lưu **dữ liệu văn bản** có thể dùng:

```powershell
'Dong thu nhat' | Set-Content -LiteralPath 'ghi_chu.txt'
'Dong thu hai' | Add-Content -LiteralPath 'ghi_chu.txt'
```

Tùy phiên bản PowerShell, lệnh `>` thường liên quan cơ chế ghi nội dung ra file, nhưng **encoding, newline, cách xử lý dữ liệu nhị phân và stream của lệnh native** có thể khác Bash. Với dữ liệu cần dùng giữa các môi trường, nên chọn encoding rõ ràng và kiểm tra kết quả. Trong PowerShell, `Tee-Object -FilePath 'ban_sao.txt'` có chức năng lưu dữ liệu và chuyển tiếp đối tượng trong pipeline.

### 10.2. Đọc stderr trong PowerShell

PowerShell có **nhiều loại stream** của riêng nó, trong đó stream thành công (success) và stream lỗi (error) thường được gọi tương ứng là **1** và **2** trong cú pháp chuyển hướng. Có thể gặp ký hiệu `2>`, `2>&1`, nhưng hành vi với **cmdlet** và với **tiến trình native** còn phụ thuộc phiên bản PowerShell. Không được mặc nhiên coi `stderr` của chương trình native là một đối tượng lỗi .NET có cùng ngữ nghĩa với lỗi do cmdlet phát sinh.

Nếu hướng dẫn được viết theo Bash, hãy chạy nó trong **Linux/macOS Bash, WSL hoặc môi trường Bash tương thích**. Nếu làm việc trong PowerShell, dùng các cmdlet PowerShell và kiểm tra tài liệu của phiên bản đang sử dụng. Cùng một ký hiệu `|` không bảo đảm hai shell truyền dữ liệu theo cùng một kiểu.

## 11. Những lưu ý khi xử lý dữ liệu thật

### 11.1. Encoding và ranh giới bản ghi

Văn bản trong pipe thường có quy ước **mỗi dòng là một bản ghi**, nhưng file thực có thể dùng UTF-8, BOM, CRLF hoặc nhiều encoding khác nhau. Nếu ký tự tiếng Việt hiển thị sai hoặc bộ lọc không tìm được dòng, cần kiểm tra encoding của nguồn và đích. Không nên giải quyết bằng cách tự ý xóa dấu hoặc thay đổi dữ liệu nghiệp vụ.

Tên file có thể chứa khoảng trắng, ký tự xuống dòng hoặc dấu gạch ngang đầu tên; vì vậy các script xử lý danh sách đường dẫn bằng cách tách dòng và khoảng trắng có thể thất bại. Công cụ Unix như `find -print0` và `xargs -0` có thể dùng quy ước **NUL delimiter** khi cần truyền tên file an toàn, nếu hệ thống hỗ trợ. Đây là minh họa rằng **cần thống nhất định dạng dữ liệu giữa các bước của pipeline**.

### 11.2. Lệnh trong pipeline có thể làm hỏng dữ liệu

Chuyển hướng `>` đến một file đã tồn tại có thể xóa nội dung cũ. Các lệnh biến đổi có tác dụng phụ, chẳng hạn tạo, xóa hoặc sửa file, cần được kiểm tra kỹ trước khi nối với danh sách đường dẫn. Nếu dữ liệu quan trọng, hãy thử trên file mẫu và ghi ra tên file mới trước khi thay thế dữ liệu gốc.

Không xem stdout là dữ liệu **đáng tin cậy tuyệt đối**. Đầu ra của chương trình khác có thể chứa ký tự đặc biệt, dòng trống, dữ liệu không hợp lệ hoặc nội dung do người dùng kiểm soát. Script nên phân tích dữ liệu theo định dạng rõ ràng và tránh ghép dữ liệu không tin cậy trực tiếp thành câu lệnh shell để thực thi.

### 11.3. Dữ liệu nhạy cảm và log

Chuyển hướng tiện cho thu thập log nhưng cũng dễ lưu thông tin không mong muốn. Không đưa mật khẩu, token truy cập, khóa API hoặc dữ liệu riêng tư vào pipeline lưu log nếu không cần thiết. Cần xem xét quyền đọc file, thời gian lưu và cách xóa dữ liệu thử. Việc gộp `2>&1` có thể làm log chứa cả các thông báo chẩn đoán nhạy cảm.

### 11.4. Hiệu năng và bộ nhớ

Pipe giúp các tiến trình truyền dữ liệu không cần file trung gian và thường cho phép xử lý dần, nhưng **không bảo đảm tiêu thụ bộ nhớ cố định**: `sort` có thể cần lưu nhiều dữ liệu; một bộ lọc viết kém có thể đọc toàn bộ stdin vào RAM. Với dữ liệu lớn, hãy xem công cụ có hỗ trợ xử lý dòng, phân trang, giới hạn bộ nhớ hoặc lưu dữ liệu tạm hay không. Vấn đề này kết nối trực tiếp với **cấu trúc dữ liệu, thuật toán và độ phức tạp**: một pipeline có thể ngắn về cú pháp nhưng vẫn tốn thời gian và tài nguyên đáng kể.

## 12. Quy trình phân tích lỗi của một pipeline

Khi chuỗi lệnh tạo ra kết quả sai hoặc rỗng, một quy trình gỡ lỗi hiệu quả là:

1. **Xác định shell và phiên bản công cụ.** Bash, POSIX `sh`, zsh, PowerShell hoặc CMD có cú pháp và xử lý stream khác nhau.
2. **Kiểm tra dữ liệu gốc.** File có tồn tại không, có dòng trống hay encoding khác không? Có quyền đọc không?
3. **Chạy riêng từng bước.** Ví dụ chạy `grep` riêng, sau đó `grep | cut`, rồi thêm `sort`. So sánh đầu ra tại mỗi bước.
4. **Dùng `tee` để giữ đầu ra trung gian** nếu cần đọc lại, nhưng tránh làm lộ dữ liệu nhạy cảm.
5. **Tách stderr khỏi stdout.** Xác minh lỗi của bước nào đang xuất hiện và có bị vô tình trộn vào dữ liệu không.
6. **Kiểm tra mã thoát.** Với Bash có thể bật `pipefail` khi cần phát hiện các bước trung gian thất bại.
7. **Đối chiếu định dạng dữ liệu.** Lệnh ở bên phải có thật sự hiểu kết quả mà lệnh bên trái tạo ra không?
8. **Kiểm tra lại trên dữ liệu đại diện.** Một pipeline hoạt động với 5 dòng thử chưa chắc xử lý đúng file rất lớn hoặc chứa ký tự đặc biệt.

Ví dụ, nếu `uniq -c` in hai dòng `OK` thay vì một dòng có số đếm lớn, trước tiên kiểm tra `sort` đã chạy đúng chưa. Nếu bộ lọc mất dòng tiếng Việt, kiểm tra encoding và biểu thức tìm kiếm. Nếu file kết quả trống bất ngờ, kiểm tra liệu đã chuyển hướng đầu ra **đúng vào file đầu vào** hay chưa.

## 13. Bài tập thực hành

### Bài 1 — Phân biệt ba luồng

Cho chương trình Python ở mục 2, dữ liệu đầu vào gồm:

```text
3
xin_chao
-2
```

Hãy dự đoán những dòng được ghi lên stdout và những dòng được ghi lên stderr.

**Đáp án tham khảo:** stdout gồm `9` và `4` (theo thứ tự nhập hợp lệ). stderr có dòng `Bo qua gia tri khong hop le: xin_chao`. Việc dùng `print` trên hai luồng khác nhau không bảo đảm thứ tự hiển thị xen kẽ tại terminal.

### Bài 2 — Chuyển hướng và nối file

Với file `a.txt` đã chứa `cu`, hãy xác định tác động của hai lệnh:

```bash
printf 'moi\n' > a.txt
printf 'them\n' >> a.txt
```

**Đáp án tham khảo:** Lệnh đầu thay nội dung cũ bằng `moi`. Lệnh thứ hai nối thêm `them`. Kết quả cuối gồm hai dòng `moi` và `them`, không còn `cu`.

### Bài 3 — Đếm dữ liệu qua pipe

Cho các dòng `A`, `B`, `A`, `C`, `B`, `A`. Hãy tạo một pipeline để đếm số lần xuất hiện của từng dòng và sắp theo số lượng giảm dần.

**Đáp án tham khảo:**

```bash
sort file.txt | uniq -c | sort -nr
```

Số lần xuất hiện lần lượt là `A = 3`, `B = 2`, `C = 1`.

### Bài 4 — Phát hiện lỗi bị che

Vì sao lệnh `false | cat` có thể trả mã 0 dù một bước thất bại? Tính năng nào của Bash giúp phát hiện lỗi ở bước trung gian?

**Đáp án tham khảo:** Mặc định shell báo mã thoát của lệnh cuối pipeline; `cat` có thể kết thúc thành công. Trong Bash, `set -o pipefail` giúp pipeline phản ánh bước trung gian trả mã khác 0; `PIPESTATUS` cho phép xem mã từng bước.

### Bài 5 — Chọn cách chuyển hướng

Bạn có một chương trình phát sinh báo cáo hợp lệ trên stdout nhưng đôi lúc báo lỗi kết nối database trên stderr. Hãy viết lệnh lưu báo cáo vào `bao_cao.txt` và lỗi vào `loi.txt` sao cho không trộn hai loại dữ liệu.

**Đáp án tham khảo (Bash):**

```bash
lenh_tao_bao_cao > bao_cao.txt 2> loi.txt
```

Tên `lenh_tao_bao_cao` là ký hiệu thay cho chương trình thực. Nếu cần nối thêm lỗi của nhiều lần chạy, thay `2>` bằng `2>>` và cân nhắc ghi thời gian mỗi lần chạy.

### Bài 6 — Tìm lỗi thiết kế

Một nhóm chạy `sort < du_lieu.txt > du_lieu.txt` rồi phát hiện file nguồn trống. Hãy giải thích nguyên nhân và đề xuất quy trình tránh mất dữ liệu.

**Đáp án tham khảo:** Shell chuẩn bị chuyển hướng ghi đè vào cùng file trước khi `sort` đọc, làm file bị truncate. Ghi kết quả sang file khác, kiểm tra nội dung rồi mới thay thế file gốc theo quy trình an toàn.

### Bài 7 — So sánh Bash và PowerShell

Pipeline `sort file.txt | uniq -c` trong Bash xử lý dữ liệu kiểu gì? Vì sao trong PowerShell có thể chọn `Get-Content file.txt | Group-Object`?

**Đáp án tham khảo:** Các công cụ Unix chủ yếu nhận và xuất văn bản/byte qua pipe; các cmdlet PowerShell chuyển các đối tượng có thuộc tính, nên `Group-Object` trực tiếp tạo nhóm và đếm số phần tử của nhóm.

## 14. Kết luận

**stdin, stdout và stderr** là ba kênh giao tiếp chuẩn, giúp chương trình độc lập với bàn phím, màn hình, file hay nguồn dữ liệu khác. Các toán tử **`<`, `>`, `>>`, `2>`, `2>&1`** cho phép chuyển nguồn và đích của từng luồng, còn **`|`** kết nối kết quả lệnh này với đầu vào lệnh khác. Để sử dụng chính xác, cần hiểu **thứ tự chuyển hướng, mã thoát, cơ chế bộ đệm, ranh giới dữ liệu và sự khác nhau giữa shell**. Những nguyên lý này tạo nền tảng cho tự động hóa, xử lý file, phân tích log và xây dựng chuỗi công cụ theo tư duy chia nhỏ bài toán rồi kết hợp các bước đơn giản thành quy trình lớn hơn.
