# Bộ đệm, bên nhận chậm và đường ống bị đóng

Một pipeline như `producer | consumer` trông giống một dòng dữ liệu đi thẳng từ lệnh này sang lệnh khác. Thực tế, dữ liệu đi qua **bộ đệm**, chương trình ghi và chương trình đọc có thể chạy với tốc độ khác nhau, và đầu đọc có thể **đóng đường ống trước khi bên ghi hoàn thành**. Vì thế, ba hiện tượng rất khác nhau dễ bị nhầm lẫn: **kết quả đến muộn do buffering**, **bên ghi tạm dừng do bên đọc chậm**, và **bên ghi gặp lỗi vì không còn bên đọc**.

Ví dụ, `yes | head -n 1` thường chỉ in một dòng rồi dừng nhanh. Tuy nhiên, chương trình `yes` có thể kết thúc bởi tín hiệu **SIGPIPE** trên Unix vì `head` đã lấy đủ dữ liệu và đóng đầu đọc. Khi bật `pipefail`, trạng thái của cả pipeline có thể là **khác 0**, mặc dù người dùng đã thấy đúng một dòng như mong muốn. Ngược lại, một chương trình `grep` nằm giữa pipeline có thể khiến dữ liệu hiển thị chậm vì nó **giữ lại kết quả trong bộ đệm của chính mình**, dù đầu đọc phía sau không hề chậm.

Trong chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giải thích đường đi của dữ liệu, các điều kiện chờ, cách đóng pipe và cách kiểm soát mã thoát. Nội dung phục vụ mục tiêu làm chủ shell, luồng vào/ra, quoting, tiến trình, Bash và PowerShell để viết script tự động hóa **dễ kiểm tra, không che giấu lỗi và không phụ thuộc vào suy đoán về tốc độ chương trình**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **bộ đệm của ứng dụng** (user-space buffering) với **bộ đệm của pipe trong hệ điều hành**.
- Giải thích vì sao một **consumer chậm** làm producer phải chờ khi bộ đệm pipe đầy (*backpressure*).
- Phân biệt **pipe tạm thời rỗng** với **EOF** khi tất cả đầu ghi đã đóng.
- Phân biệt **consumer đọc chậm** với **consumer đóng đầu đọc**, dẫn tới `SIGPIPE` hoặc lỗi `EPIPE` phía producer.
- Quan sát mã thoát của từng lệnh Bash bằng `PIPESTATUS` và hiểu tác động của `pipefail`, `&&`, `||`, `set -e`.
- Chọn cách giảm độ trễ bằng `fflush`, `stdbuf` hoặc tùy chọn của chương trình **khi chúng thực sự được hỗ trợ**.
- Nhận diện tình huống treo do giữ đầu ghi mở, không đọc đồng thời stdout/stderr, hoặc chờ tiến trình chưa thể kết thúc.
- Phân biệt pipeline byte/tiến trình của Bash, CMD với **pipeline đối tượng** của PowerShell; biết giới hạn của các phép so sánh.

## 2. Một pipeline không phải một “chuỗi lệnh chạy tuần tự”

Trong Bash/POSIX `sh`:

```bash
printf 'b\na\nc\n' | sort
```

Shell nối **stdout** của lệnh bên trái với **stdin** của lệnh bên phải bằng một pipe (đường ống) và khởi chạy các thành phần theo cơ chế triển khai của shell. `sort` đọc các dòng, sắp xếp rồi in kết quả; hai thành phần của pipeline **có thể hoạt động chồng lấn về thời gian** thay vì đợi lệnh trái kết thúc mới bắt đầu lệnh phải.

```text
                  Tiến trình / lệnh A
                  stdout (fd 1)
                        │ write()
                        ▼
             ┌─────────────────────┐
             │ Pipe trong kernel   │
             │ Bộ đệm có giới hạn  │
             └─────────────────────┘
                        │ read()
                        ▼
                  Tiến trình / lệnh B
                  stdin (fd 0)
```

**Những đặc điểm quan trọng:**

1. Pipe thông thường truyền một **luồng byte có thứ tự**, không phải “mỗi lệnh in một lần là một bản ghi độc lập”.
2. Pipe có **dung lượng hữu hạn**; kích thước cụ thể phụ thuộc hệ điều hành, cấu hình và API, không nên ghi cứng một con số.
3. `read`/`write` có thể trả về **ít byte hơn yêu cầu**; chương trình cần xử lý phù hợp.
4. Việc gọi `printf`, `write`, `read` hay xuất ra terminal không đồng nghĩa toàn bộ dữ liệu đã đến consumer cuối.
5. Trong đường ống `A | B | C`, mỗi liên kết giữa hai thành phần có thể có **bộ đệm và trạng thái đóng** riêng.

Một pipeline còn có luồng **stderr** của từng chương trình. Trong Bash, dấu `|` theo mặc định nối **stdout** của phía trái, **không tự nối stderr**; stderr vẫn có thể tới terminal hoặc được chuyển hướng riêng.

## 3. Hai lớp bộ đệm dễ bị nhầm lẫn

Khi chương trình dùng thư viện xuất nhập chuẩn như stdio, đường đi có thể có **hai lớp đệm**:

```text
  Chương trình ghi                                  Chương trình đọc
┌────────────────────┐                           ┌────────────────────┐
│ Xử lý dữ liệu      │                           │ Xử lý dữ liệu      │
│                    │                           │                    │
│ Buffer người dùng  │                           │ Buffer người dùng  │
│ (nếu thư viện có)  │                           │ (nếu thư viện có)  │
└─────────┬──────────┘                           └──────────▲─────────┘
          │ write()                                         │ read()
          ▼                                                 │
     ┌──────────────────── Pipe buffer của kernel ──────────┘
     │          có sức chứa hữu hạn
     └───────────────────────────────────────────────────────
```

| Lớp | Ai quản lý? | Khi nào dữ liệu được chuyển tiếp? |
| --- | --- | --- |
| **Buffer trong ứng dụng/thư viện** | Code hoặc runtime (C stdio, Python, Java, v.v.) | Khi đầy, có lệnh flush, kết thúc bình thường hoặc quy tắc thư viện |
| **Pipe buffer trong kernel** | Hệ điều hành | Khi đầu đọc thực hiện `read` và có dữ liệu; khi đầy, đầu ghi có thể phải chờ |
| **Buffer của consumer hoặc tầng hiển thị** | Chương trình nhận và hệ thống UI | Khi consumer xử lý/flush/format dữ liệu; có thể tạo thêm độ trễ |

**Ví dụ:** producer `printf` dữ liệu vào bộ đệm ứng dụng nhưng chưa flush. Kernel **chưa có byte nào** để chuyển tới consumer; `read` ở consumer có thể chờ. Tăng dung lượng pipe của kernel không giải quyết nguyên nhân đó.

Ngược lại, producer có thể đã `write()` thành công vào pipe, nhưng consumer bận xử lý từng dòng nên chưa đọc nhanh. Khi pipe đầy, producer **không thể cứ ghi vô hạn** mà không chịu áp lực ngược.

### 3.1. Buffering không đồng nghĩa “trễ do mạng”

Ngay trên một máy không dùng mạng, pipeline vẫn có thể chậm hiển thị vì thư viện ứng dụng đệm stdout. Khi một lệnh được chạy trực tiếp trên terminal, nó có thể hiển thị từng dòng; khi cùng lệnh được đặt giữa pipeline, nó có thể xuất theo từng khối.

Đây là sự khác biệt giữa **đích stdout là terminal** và **đích stdout là pipe/file**. Không cần có proxy, HTTP, socket hay network để thấy hiện tượng này.

### 3.2. Không giả định một lần `write()` ứng với một lần `read()`

Giả sử A ghi:

```text
alpha\n
beta\n
```

Consumer có thể đọc được cả hai dòng trong một lượt, một nửa dòng ở lượt đầu, hoặc nhiều đoạn khác nhau tùy kích thước đọc, trạng thái bộ đệm và lịch thực thi. Khi cần xử lý **dòng**, consumer phải tự tìm ký tự newline và ghép các đoạn; khi cần xử lý **bản ghi nhị phân**, phải định nghĩa framing rõ ràng.

Pipe không tự cam kết “mỗi dòng là một thông điệp” chỉ vì producer dùng `printf '%s\n'`.

## 4. Bên nhận chậm: backpressure hoạt động thế nào?

Giả sử chương trình A ghi nhanh hơn chương trình B đọc:

```text
Thời điểm 1: [A ghi]  >>> PIPE: [..........] >>> [B đọc chậm]
Thời điểm 2: [A ghi]  >>> PIPE: [########..] >>> [B đọc chậm]
Thời điểm 3: [A chờ ]     PIPE: [##########] >>> [B vẫn đọc]
Thời điểm 4: [A ghi tiếp] PIPE: [######....] >>> [B đã giải phóng chỗ]
```

Với pipe ở chế độ **blocking** (thông dụng cho các CLI bình thường), khi bộ đệm đầy, lời gọi ghi có thể **bị chặn** cho đến khi B đọc bớt dữ liệu hoặc xảy ra điều kiện khác như đầu đọc đóng. Nhờ đó, lượng dữ liệu tồn tại trong pipe không tăng vô hạn.

Cơ chế này gọi là **backpressure**: tốc độ của bên nhận áp lực ngược trở lại phía bên gửi. Backpressure không tự chứng minh chương trình có lỗi.

### 4.1. Một ví dụ Bash hữu hạn và không tạo file

```bash
# Ví dụ chỉ in 5 dòng, consumer chủ động xử lý chậm.
producer() {
  local n
  for n in 1 2 3 4 5; do
    printf 'item-%s\n' "$n"
  done
}

slow_consumer() {
  local line
  while IFS= read -r line; do
    printf 'Đã nhận: <%s>\n' "$line"
    sleep 0.3
  done
}

producer | slow_consumer
```

Ví dụ chạy trong **Bash** có lệnh `sleep`. Do chỉ có năm dòng, lượng dữ liệu rất nhỏ nên pipe có thể chưa đầy; đây là ví dụ về **consumer chậm**, không phải bằng chứng producer bị block do pipe đầy. Với luồng lớn hơn, producer có thể phải chờ khi lượng dữ liệu chưa được tiêu thụ vượt sức chứa pipe.

Không lấy thời gian của năm dòng này làm thông số hiệu năng thực tế. Tốc độ phụ thuộc CPU, I/O, ứng dụng và cách đọc của consumer.

### 4.2. Bên nhận chậm khác bên nhận đã ngừng

| Trạng thái | Còn đầu đọc mở? | Producer thường thấy gì? |
| --- | --- | --- |
| Consumer đọc nhanh | Có | Ghi tiếp được theo khả năng hệ thống |
| Consumer đọc chậm | Có | Bộ đệm có thể đầy và producer **chờ** |
| Consumer tạm thời chưa đọc | Có | Producer có thể chờ, không tự động nhận `SIGPIPE` |
| Consumer đã đóng **tất cả** đầu đọc | Không | Lần ghi tiếp theo có thể gặp `SIGPIPE` hoặc `EPIPE` trên Unix |

**Đầu đọc còn mở** là điều quyết định: một consumer ngủ hoặc đang tính toán nhưng vẫn giữ fd đọc sẽ không khiến kernel báo “không còn người đọc” chỉ vì nó chưa đọc.

### 4.3. Backpressure làm pipeline tiêu thụ tài nguyên có kiểm soát, không làm ứng dụng nhanh hơn

Khi B chậm vì thực hiện truy vấn, tính toán hoặc ghi đĩa, A có thể buộc phải chạy theo tốc độ của B. Thêm một chương trình `cat` vào giữa không tự loại bỏ nút thắt; còn có thể làm tăng số bước truyền dữ liệu.

Muốn tối ưu phải xác định **consumer chậm do xử lý**, **producer chậm do flush**, hay **pipe kernel bị đầy**. Ba vấn đề đòi hỏi ba cách giải quyết khác nhau.

## 5. Vì sao stdout của chương trình đôi khi không hiện ngay?

Nhiều thư viện C stdio dùng các chế độ đệm:

| Chế độ | Ý nghĩa | Nơi thường thấy |
| --- | --- | --- |
| **Không đệm** (*unbuffered*) | Gửi dữ liệu qua thư viện ngay theo thao tác ghi | Một số luồng chẩn đoán, theo quyết định runtime |
| **Đệm theo dòng** (*line-buffered*) | Khi gặp newline, thường flush phần dữ liệu đã đệm | Một số stdout khi nối terminal |
| **Đệm theo khối** (*fully/block-buffered*) | Gom dữ liệu tới khi buffer đầy hoặc flush | Nhiều stdout khi nối pipe/file |

Đây là **hành vi của runtime/thư viện**, không phải thuộc tính bắt buộc do Bash gán cho mọi chương trình. Chương trình viết bằng Go, Rust, Java, Python hoặc dùng API hệ điều hành trực tiếp có thể có hành vi khác nhau.

Ví dụ đường đi:

```text
Chạy trực tiếp: app -> terminal
  app có thể flush theo newline => thấy từng dòng sớm

Đặt vào pipe:  app | filter
  app có thể gom nhiều dòng => filter nhận theo từng đợt
```

Ngay cả khi producer ghi mỗi dòng kết thúc bằng `\n`, **newline không bảo đảm lập tức có byte ở đầu đọc** nếu bộ đệm phía producer không tự flush lúc gặp newline.

### 5.1. Cách nhận biết buffering ở tầng ứng dụng

Khi luồng dữ liệu “đến muộn”, hãy đặt câu hỏi:

1. Producer có **thực sự tạo dữ liệu** thường xuyên không, hay chỉ tạo một lượt lớn khi tác vụ kết thúc?
2. Producer có **flush stdout** không?
3. Producer có tự thay chế độ đệm khi stdout không phải terminal không?
4. Có bước trung gian như `grep`, `awk`, format hoặc logger **đệm lại output** không?
5. Consumer có đang đọc chậm hay đang **đợi đủ bản ghi** trước khi in?

`sort` là ví dụ của lệnh thường cần **thu thập và xử lý đủ dữ liệu** trước khi có kết quả sắp xếp đầy đủ. Nếu `sort` chưa in gì, nguyên nhân không nhất thiết là lỗi stdout buffering; có thể đó chính là logic phải đợi EOF để sắp xếp.

### 5.2. Flush là trách nhiệm của chương trình ghi

Trong chương trình do bạn phát triển, nếu muốn cập nhật kết quả tiến độ theo thời gian thực, hãy sử dụng API flush của runtime khi phù hợp. **Flush ở producer** khác với cố ép consumer in ra sớm khi consumer chưa nhận byte nào.

Với công cụ ngoài, hãy tìm tùy chọn được **chính công cụ hỗ trợ** thay vì giả định mọi chương trình đều tuân một biến môi trường hoặc cờ giống nhau.

## 6. `stdbuf`, line-buffering và những giới hạn của chúng

Trên hệ Linux có **GNU coreutils**, lệnh `stdbuf` có thể điều chỉnh buffering của một số chương trình dùng thư viện stdio tương thích:

```bash
# Chỉ xem trợ giúp nếu công cụ tồn tại.
command -v stdbuf
stdbuf --help
```

Một ví dụ về ý tưởng:

```bash
# Nếu chương trình grep hỗ trợ --line-buffered (thường là GNU grep):
some_producer | grep --line-buffered 'ERROR' | some_consumer
```

`some_producer` và `some_consumer` là tên minh họa. `grep --line-buffered` yêu cầu grep flush stdout thường xuyên hơn theo dòng; đây là **tính năng của một số triển khai grep**, không phải cờ POSIX bắt buộc.

Nếu dùng `stdbuf`:

```bash
# GNU stdbuf: -oL đặt stdout đệm theo dòng khi chương trình tương thích.
some_producer | stdbuf -oL grep 'ERROR' | some_consumer
```

**Những giới hạn phải biết:**

- `stdbuf` **không có sẵn trên mọi macOS, Windows, BusyBox hay container tối giản**.
- Nó chủ yếu hữu ích với chương trình dùng **C stdio** theo cách mà cơ chế của `stdbuf` can thiệp được.
- Nếu chương trình tự thiết lập buffer, dùng API I/O riêng hoặc không còn qua stdio, `stdbuf` có thể **không có tác dụng**.
- Đổi buffering của **một bước** không khắc phục độ trễ do bước khác hoặc logic phải đợi EOF.
- Line-buffering thường phụ thuộc **newline**. Dữ liệu không có newline có thể vẫn bị đệm.

Ví dụ với ứng dụng Python (nếu môi trường có Python) có thể dùng `python -u` hoặc cấu hình `PYTHONUNBUFFERED`, nhưng cách thức này là **của Python**, không tự áp dụng cho Bash hay chương trình ngoài khác. Bài này không yêu cầu cài hay chạy Python để hiểu cơ chế.

### 6.1. Tại sao không dùng pseudo-terminal cho mọi pipeline?

Một số công cụ đổi buffering khi thấy stdout là **TTY**. Ép chạy dưới pseudo-terminal có thể làm dữ liệu xuất sớm hơn, nhưng cũng có thể đổi **format hiển thị, mã màu, tín hiệu, echo, newline** và hành vi tương tác. Vì vậy, pseudo-terminal không phải cách khắc phục mặc định cho pipeline xử lý dữ liệu máy.

Với dữ liệu có cấu trúc, ưu tiên cấu hình flush hoặc protocol rõ ràng từ chương trình phát dữ liệu.

## 7. Pipe rỗng chưa chắc là EOF

Consumer gọi `read()` khi pipe chưa có byte nào:

- Nếu **vẫn còn ít nhất một đầu ghi đang mở**, `read()` trên pipe blocking thường **chờ** đến khi có dữ liệu hoặc trạng thái thay đổi.
- Nếu **tất cả đầu ghi đã đóng** và bộ đệm đã hết dữ liệu, `read()` trả về **`0` byte**, biểu thị **EOF**.
- Nếu pipe đang có byte được đệm, consumer có thể đọc các byte đó **trước** khi nhận EOF, dù mọi writer đã đóng.

```text
        Writer vẫn mở                       Writer đã đóng hết
        ┌───────────┐                        ┌─────────────┐
        │ pipe trống│                        │ pipe trống  │
        └─────┬─────┘                        └──────┬──────┘
              │ read()                                │ read()
              ▼                                       ▼
           Chờ dữ liệu                          EOF (0 byte)
```

Đây là lý do một consumer “đứng im” chưa chứng minh pipeline bị deadlock. Nó có thể đang **chờ input** mà producer chưa tạo, hoặc một bản sao đầu ghi còn mở nên consumer chưa được báo EOF.

### 7.1. Vì sao giữ dư đầu ghi mở có thể làm chương trình treo?

Giả sử producer chính đã kết thúc nhưng một **tiến trình con khác vẫn giữ bản sao fd ghi** của pipe. Kernel vẫn thấy còn writer; consumer đang chờ EOF có thể **tiếp tục chờ** ngay cả khi bạn nghĩ luồng dữ liệu đã hoàn thành.

Trong code tạo subprocess hoặc pipe thủ công, phải đóng các đầu pipe **không sử dụng** ở từng tiến trình. Với shell pipeline thông thường, shell phụ trách phần lớn việc nối/đóng fd, nhưng chương trình tự fork/spawn con vẫn có thể gây ra trường hợp giữ fd ngoài ý muốn.

## 8. Đầu đọc đã đóng: `SIGPIPE` và `EPIPE` trên Unix

Trái với consumer chậm, một consumer có thể **chủ động kết thúc sớm**, đóng đầu đọc pipe trước khi producer viết xong. Ví dụ:

```bash
yes sample | head -n 2
```

Trên hệ Unix có `yes` và `head`, `yes` tạo dữ liệu liên tục; `head -n 2` chỉ cần **hai dòng** rồi kết thúc. Khi không còn tiến trình nào giữ đầu đọc, một lần ghi tiếp theo của producer vào pipe có thể dẫn tới:

- **Tín hiệu `SIGPIPE`**: mặc định thường kết thúc tiến trình ghi trên Unix.
- Nếu tín hiệu được bỏ qua/xử lý theo cách phù hợp, lời gọi `write()` có thể thất bại với lỗi **`EPIPE`** (*Broken pipe*).

```text
             yes sample       |        head -n 2
           ghi liên tục       |        đọc 2 dòng
                              ▼
                         ┌────────┐
                         │  PIPE  │
                         └────────┘
                              │
                         head kết thúc
                       (đầu đọc đóng)
                              │
                              ▼
                 yes ghi tiếp → SIGPIPE/EPIPE
```

Đây là tình huống **rất khác** với pipe đầy do consumer đọc chậm. Pipe đầy nhưng **còn reader** thường làm writer chờ; **không còn reader** mới là nguyên nhân của lỗi broken pipe khi writer tiếp tục ghi.

### 8.1. `head` dừng sớm không nhất thiết có nghĩa pipeline bị hỏng

Khi bạn chỉ muốn hai dòng đầu, `head` làm đúng nhiệm vụ. Producer nhận `SIGPIPE` có thể là **hệ quả bình thường của consumer chủ động ngừng đọc**, không phải lỗi dữ liệu.

Tuy vậy, không được mặc định **mọi `SIGPIPE` đều lành tính**. Consumer có thể đóng sớm do **lỗi thật** (không ghi được file, sai định dạng, hết bộ nhớ, bị kill); producer vẫn có thể nhận `SIGPIPE`. Cần xem **trạng thái và stderr của cả hai bên**, cũng như mục tiêu pipeline.

### 8.2. Vì sao mẫu nhỏ đôi khi không gây `SIGPIPE`?

```bash
printf 'a\nb\nc\n' | head -n 1
```

Lệnh trên thường in `a`. Nhưng `printf` có thể **ghi xong toàn bộ dữ liệu vào pipe buffer** trước khi `head` đóng đầu đọc. Khi đó producer đã thành công, và **không nhận `SIGPIPE`**.

Vì vậy, đừng viết test yêu cầu producer **luôn trả mã `141`** chỉ vì phía sau có `head -n 1`. Việc signal xảy ra phụ thuộc thời điểm ghi, lượng dữ liệu, kích thước buffer và thời điểm reader đóng.

### 8.3. Nếu đầu ra bị chuyển qua nhiều bước

```bash
some_producer | filter_one | head -n 1
```

`head` đóng đầu đọc của pipe giữa `filter_one` và `head`. `filter_one` có thể gặp `SIGPIPE` khi ghi tiếp; từ đó nó có thể ngừng đọc pipe giữa `some_producer` và `filter_one`, khiến `some_producer` **cũng có thể** gặp `SIGPIPE`.

Lỗi có thể **lan ngược qua pipeline**. Khi chẩn đoán, không chỉ nhìn mã thoát của chương trình cuối cùng.

## 9. Bash: mã thoát mặc định của pipeline

Trong Bash, khi **không bật `pipefail`**, exit status của một pipeline thông thường là trạng thái của **lệnh cuối** (không xét trường hợp có `!` đảo trạng thái):

```bash
false | true
printf 'Trạng thái pipeline: %s\n' "$?"
```

Đầu ra:

```text
Trạng thái pipeline: 0
```

Lệnh `false` thất bại (thường trả `1`) nhưng `true` là lệnh cuối và thành công. Vì vậy **mã `0` của pipeline không chứng minh mọi thành phần đều thành công**.

Trong trường hợp `yes | head -n 2`, mặc định trạng thái pipeline thường là mã của `head`, tức có thể bằng `0` dù `yes` bị `SIGPIPE`.

### 9.1. Kiểm tra từng thành phần bằng `PIPESTATUS`

Bash có biến mảng đặc biệt **`PIPESTATUS`**, chứa trạng thái của từng lệnh trong pipeline vừa thực thi:

```bash
# Dùng subshell để không làm thay đổi trạng thái bên ngoài ví dụ.
(
  false | true

  # Phải chụp ngay: lệnh tiếp theo sẽ cập nhật PIPESTATUS.
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Lệnh trái: %s; lệnh phải: %s\n' \
    "${statuses[0]}" "${statuses[1]}"
)
```

Kết quả:

```text
Lệnh trái: 1; lệnh phải: 0
```

**Chú ý thứ tự:** ngay cả một lệnh `printf` hoặc `echo` tiếp theo cũng có thể thay đổi `PIPESTATUS`. Hãy lưu **toàn bộ mảng bằng một phép gán ngay sau pipeline** trước khi làm bất cứ thao tác nào khác.

Với ba thành phần:

```bash
(
  false | true | true
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Các trạng thái: %s\n' "${statuses[*]}"
)
```

Thông thường in `1 0 0`. Trạng thái từng phần tử giúp tìm **lệnh nào** thất bại, thay vì chỉ biết lệnh cuối đã thành công.

### 9.2. `SIGPIPE` thường được báo như mã `141` trên Linux

Trong Bash/Linux, trạng thái **một tiến trình bị kết thúc do tín hiệu** thường được biểu diễn bằng `128 + số tín hiệu`. `SIGPIPE` thường có số hiệu `13`, dẫn đến `141`.

```bash
(
  yes x | head -n 1
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Trạng thái producer và consumer: %s\n' "${statuses[*]}"
)
```

Bạn **có thể** thấy `141 0`, nhưng không được giả định đó là kết quả cố định trên mọi hệ điều hành, shell, phiên bản tiện ích hay mọi lịch thực thi. Một producer có thể tự xử lý `EPIPE`, in thông báo hoặc trả mã lỗi khác. Kiểm tra cùng **thông điệp lỗi và kỳ vọng của ứng dụng**.

## 10. `pipefail`: khi lỗi ở một bước ảnh hưởng toàn pipeline

Bash hỗ trợ tùy chọn:

```bash
set -o pipefail
```

Khi bật, trạng thái pipeline là mã khác 0 của **thành phần thất bại ngoài cùng bên phải**, hoặc `0` nếu mọi thành phần thành công. Nó không chỉ lấy mã của lệnh cuối như mặc định.

Ví dụ **được cô lập trong subshell**:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Có pipefail, pipeline trả %s\n' "$status"
)
```

Kết quả là `1`. Bây giờ lấy ví dụ consumer dừng sớm:

```bash
(
  set -o pipefail

  yes x | head -n 1
  status=$?

  printf 'Mã thoát pipeline: %s\n' "$status"
)
```

`head` có thể thành công nhưng `yes` gặp `SIGPIPE`, nên trạng thái pipeline **có thể khác 0**. Nếu script bật `set -e` cùng `pipefail`, một pipeline kiểu này còn có thể khiến script **kết thúc sớm** nếu không được đặt trong ngữ cảnh kiểm tra trạng thái.

### 10.1. `pipefail` không phải “càng nghiêm ngặt càng đúng”

`pipefail` hữu ích khi mọi thành phần **được kỳ vọng xử lý hết dữ liệu** và lỗi ở bước trung gian cần làm hỏng toàn bộ workflow, ví dụ:

```bash
producer | transform | save_result
```

Nhưng nếu **consumer được thiết kế để chủ động đọc một ít dữ liệu rồi đóng pipe**, mã lỗi của producer do `SIGPIPE` có thể là tác dụng phụ đã biết. Nếu mặc định coi mọi mã khác 0 là thất bại nghiệp vụ, bạn sẽ có những cảnh báo hoặc bước CI thất bại không cần thiết.

**Cách đúng:** xác định pipeline có đòi producer **xử lý hết** hay không. Với consumer dừng sớm có chủ đích, hãy kiểm tra lý do dừng và trạng thái từng thành phần, xử lý trường hợp SIGPIPE đã dự kiến **một cách cụ thể**, không vô điều kiện bỏ mọi lỗi.

### 10.2. Đừng ẩn tất cả lỗi bằng `|| true`

```bash
# DỄ CHE LỖI THẬT:
some_producer | head -n 1 || true
```

Cách này bỏ qua cả các lỗi nghiêm trọng của `some_producer`, `head` hoặc lỗi liên quan môi trường. Nếu `head` không khởi chạy được, `|| true` vẫn khiến nhánh sau coi là thành công.

Khi workflow cần giám sát lỗi đáng tin, hãy dùng **kiểm tra riêng consumer, producer và điều kiện đã biết**. Đừng đưa `|| true` vào chỉ để làm cho báo cáo CI xanh.

## 11. Ghép lệnh: `&&`, `||`, `;` dựa vào trạng thái pipeline

Các toán tử ghép lệnh Bash hoạt động với **exit status của lệnh hoặc pipeline phía trái**:

| Cú pháp | Quy tắc chính |
| --- | --- |
| `A ; B` | Chạy B sau A, không phụ thuộc A thành công hay thất bại |
| `A && B` | Chạy B **chỉ khi** A có trạng thái thành công (`0`) |
| `A || B` | Chạy B **chỉ khi** A thất bại (mã khác `0`) |
| `A | B` | Nối stdout A với stdin B; trạng thái cuối theo quy tắc pipeline |

**Ví dụ mặc định:**

```bash
false | true && printf 'Nhánh thành công được chạy\n'
```

Do lệnh cuối của pipeline là `true`, nhánh `&&` thường **được chạy**, dù lệnh trái `false` thất bại.

**Ví dụ có `pipefail`:**

```bash
(
  set -o pipefail
  false | true && printf 'Không in dòng này\n'
  printf 'Dòng sau vẫn chạy\n'
)
```

Vì pipeline thất bại theo `pipefail`, vế phải `&&` bị **bỏ qua**. Dòng `printf` sau đó vẫn chạy vì đây là lệnh riêng, không có `set -e` trong ví dụ.

### 11.1. Pipeline bị đóng sớm có thể đảo quyết định của `&&`

```bash
(
  set -o pipefail
  yes sample | head -n 1 && printf 'Đã hoàn thành\n'
)
```

Bạn có thể thấy một dòng `sample`, nhưng **không thấy** `Đã hoàn thành` nếu `yes` bị `SIGPIPE` và `pipefail` trả trạng thái khác `0`. Với chế độ mặc định không có `pipefail`, cùng một câu lệnh lại có thể chạy nhánh `&&` vì `head` thành công.

Điều này cho thấy **trạng thái điều khiển ghép lệnh phụ thuộc chính sách xử lý lỗi của pipeline**, không chỉ phụ thuộc dữ liệu đã hiển thị.

### 11.2. `set -e` không thay thế thiết kế xử lý lỗi

Trong Bash, `set -e` (*errexit*) có nhiều ngoại lệ theo ngữ cảnh, chẳng hạn một số lệnh được dùng làm điều kiện cho `if`, `while`, danh sách `&&`/`||` và các thành phần pipeline. Khi kết hợp `set -e`, `pipefail`, hàm và subshell, diễn giải đúng sẽ phức tạp hơn câu nói “cứ mã khác 0 là script dừng”.

Nếu cần xử lý lỗi theo nghiệp vụ, viết rõ:

```bash
if some_command; then
  printf 'Thành công\n'
else
  status=$?
  printf 'Thất bại, mã %s\n' "$status" >&2
fi
```

`some_command` chỉ là tên minh họa. Đừng dùng `if ! some_command; then status=$?` rồi tưởng `$?` là mã gốc, vì `!` đã đảo trạng thái.

## 12. Producer kết thúc và consumer chờ EOF

Không phải lúc nào consumer cũng đọc từng dòng rồi in ngay. Một số công cụ cần **biết rằng không còn dữ liệu mới**:

```bash
printf 'c\na\nb\n' | sort
```

`sort` thường chờ đọc hết input trước khi tạo kết quả sắp xếp đầy đủ. Nếu producer **giữ stdout mở vô thời hạn**, consumer có thể chờ mãi dù thực tế đã đọc nhiều dòng.

Ví dụ minh họa về nguyên tắc:

```text
Producer viết xong dữ liệu dự kiến
        │
        ├── nhưng vẫn giữ pipe mở
        ▼
Consumer cần EOF để kết thúc xử lý
        │
        └── vẫn chờ, chưa in kết quả cuối
```

Điểm cần xử lý không nhất thiết là “tăng tốc bộ đệm”. Có thể phải **đóng đúng đầu ghi** hoặc thay đổi giao thức để consumer biết khi nào một lô dữ liệu hoàn thành.

### 12.1. `read` trên pipe không biết trước dữ liệu sẽ đến vào lúc nào

```bash
printf 'một\nhai\n' | while IFS= read -r line; do
  printf 'Đọc <%s>\n' "$line"
done
```

Khi pipe hết dữ liệu nhưng writer còn mở, `read` có thể chờ. Khi writer đóng và dữ liệu đã đọc hết, `read` nhận EOF, vòng lặp kết thúc.

Đối với luồng văn bản, nếu producer kết thúc với **dòng cuối không có newline**, vòng lặp `while read` thông thường có thể bỏ qua dòng cuối khi `read` trả trạng thái EOF. Trường hợp cần bảo toàn dòng cuối, dùng kiểm tra `|| [[ -n $line ]]` phù hợp như một kỹ thuật riêng về đọc dòng.

## 13. Pipeline nhiều tầng: nơi nào đang giữ dữ liệu?

Xét một pipeline:

```bash
producer | filter | formatter | consumer
```

Độ trễ có thể xuất hiện ở một hoặc nhiều tầng:

```text
producer --[pipe A]--> filter --[pipe B]--> formatter --[pipe C]--> consumer
    │                    │                   │                   │
    └─ buffer ứng dụng    └─ xử lý/flush       └─ format/flush     └─ đọc chậm
```

Để tìm nút thắt:

1. Thử kiểm tra **producer độc lập** trong môi trường an toàn: dữ liệu có được tạo theo đúng nhịp không?
2. Thêm từng stage **một** để xác định bước bắt đầu gây chậm.
3. Kiểm tra stage đó **có đọc liên tục**, **có flush stdout** hay **phải đợi EOF**.
4. Nếu consumer bị kill/dừng sớm, kiểm tra các stage phía trước có nhận `SIGPIPE` hoặc báo `Broken pipe` không.
5. Kiểm tra exit status và stderr của **tất cả stage**, không chỉ kết quả hiển thị cuối.

Không đưa dòng đầu ra nhạy cảm vào log khi chỉ cần chẩn đoán độ trễ. Ghi dấu thời gian hoặc số bản ghi **không chứa dữ liệu mật** có thể đủ để nhận biết bước nào nhận và trả dữ liệu chậm.

## 14. Khi stdout và stderr đều được chuyển qua pipe: nguy cơ kẹt

Một lỗi phổ biến trong ứng dụng điều phối tiến trình:

1. Ứng dụng cha tạo tiến trình con và **redirect cả stdout lẫn stderr** vào hai pipe riêng.
2. Cha **chỉ đọc stdout** cho đến khi kết thúc, không đọc stderr.
3. Con ghi rất nhiều stderr; pipe stderr đầy nên **con bị chặn ở `write()`**.
4. Con không tiếp tục ghi/đóng stdout; cha tiếp tục chờ stdout hoặc chờ con kết thúc.

```text
                ┌───────────────┐
                │ Tiến trình con│
                ├───────────────┤
stdout pipe ───►│               │──► Cha đang chờ stdout/exit
stderr pipe ───►│  ghi bị block │    Cha không đọc stderr
                └───────────────┘
                         ▲
                    stderr đầy
```

Đây có thể là **deadlock do quy trình đọc**, không chỉ là “program chạy hơi chậm”. Nó xuất hiện trong code dùng `subprocess`, `ProcessStartInfo`, các thư viện tạo tiến trình hoặc môi trường CI tùy cách điều phối.

### 14.1. Cách xử lý đúng

- **Đọc đồng thời cả stdout và stderr**, hoặc sử dụng API cấp cao được thiết kế để thu cả hai luồng mà không bị chặn; kiểm tra tài liệu API cụ thể.
- Nếu cho phép về mặt nghiệp vụ, **gộp** stderr và stdout để chỉ cần một luồng, nhưng phải chấp nhận mất phân biệt nguồn lỗi và thứ tự log không tuyệt đối.
- Tránh gọi **chờ kết thúc tiến trình** trước khi xả đủ output nếu điều đó khiến con không thể ghi tiếp.
- Không giữ thừa các đầu pipe mở sau khi tiến trình liên quan đã hoàn thành.
- Thêm timeout phù hợp cho tác vụ hữu hạn và cơ chế hủy an toàn, nhưng nhớ rằng timeout **không sửa được nguyên nhân deadlock**.

Với Bash, `producer 2>&1 | consumer` nối **cả stdout và stderr** producer vào pipeline (vì `2>&1` ở phía producer), nhưng nó cũng thay đổi cách log lỗi được đưa vào dữ liệu. Không gộp bừa khi consumer cần input có format rõ ràng.

## 15. PowerShell: pipeline đối tượng không đồng nhất với Unix pipe

Trong PowerShell, cú pháp:

```powershell
1, 2, 3 | ForEach-Object {
    "Đã xử lý: $_"
}
```

chuyển **đối tượng** qua pipeline của PowerShell, không đơn thuần đặt các tiến trình native vào cùng một pipe kernel với byte stream.

### 15.1. Bên nhận chậm trong pipeline PowerShell

```powershell
1..5 | ForEach-Object {
    Start-Sleep -Milliseconds 300
    "Nhận item $_"
}
```

Đây là ví dụ hữu hạn, không ghi file. Bước `ForEach-Object` xử lý từng phần tử chậm, nên toàn bộ pipeline mất thời gian tương ứng. Sự chậm này phát sinh từ **cách xử lý đối tượng**; không thể kết luận Windows kernel pipe buffer đã đầy.

Một số cmdlet như `Sort-Object` cần **thu thập dữ liệu đủ để sắp xếp** trước khi trả kết quả; việc output xuất hiện muộn có thể là chủ đích của thuật toán, không phải stdout chưa flush.

### 15.2. Bên nhận dừng sớm trong PowerShell

```powershell
1..10 | Select-Object -First 2
```

`Select-Object -First 2` chỉ cần hai phần tử đầu; engine PowerShell có thể **dừng yêu cầu dữ liệu từ các bước trước** khi đã đạt giới hạn. Hành vi này không tương đương hoàn toàn với `head` đóng file descriptor ở một pipeline native Unix.

Đừng suy ra PowerShell sẽ luôn cho `SIGPIPE`, `EPIPE` hoặc mã `141` khi một cmdlet dừng sớm. Nếu một bước là **chương trình native**, cách chuyển byte, object và trạng thái có thể phụ thuộc phiên bản PowerShell, hệ điều hành và cơ chế gọi native.

### 15.3. `$?`, `$LASTEXITCODE` và error stream

Trong PowerShell:

- `$?` biểu thị trạng thái thành công của **lệnh hoặc pipeline vừa thực thi** theo quy tắc PowerShell.
- `$LASTEXITCODE` thường ghi nhận mã thoát của **chương trình native gần nhất** hoặc script thích hợp, không phải mảng mã thoát mọi stage như Bash `PIPESTATUS`.
- Cmdlet có **non-terminating errors** trên error stream; cách pipeline và lệnh điều phối báo trạng thái cần được xem theo PowerShell chứ không áp trực tiếp `pipefail` của Bash.
- PowerShell 7 có toán tử nối lệnh `&&`/`||`; **Windows PowerShell 5.1 không có cú pháp đó**. Trong các phiên bản hỗ trợ, cách chúng quyết định chạy vế phải dựa vào trạng thái thành công theo cơ chế PowerShell.

Ví dụ xử lý rõ ràng:

```powershell
Get-Item -LiteralPath './file-khong-ton-tai.txt' -ErrorAction SilentlyContinue |
    Out-Null

# Cẩn thận: các lệnh tiếp theo cũng thay đổi $?, không kiểm tra muộn.
```

Với một chương trình native, hãy gọi và kiểm tra `$LASTEXITCODE` **ngay sau lệnh** (trước khi gọi chương trình native khác), kết hợp xử lý error stream nếu cần. Khi phải bảo đảm mọi bước thành công, viết điều kiện/kiểm tra từng bước thay vì giả định pipeline object có semantics lỗi hệt Bash.

## 16. CMD/Windows: pipe và mã lỗi không phải `SIGPIPE` của Unix

CMD hỗ trợ các ký hiệu quen thuộc:

```bat
REM Ví dụ pipeline đơn giản trên Windows
echo one | findstr "one"

REM && chỉ chạy lệnh sau khi lệnh trước thành công theo errorlevel
echo done && echo next
```

`|` nối dữ liệu giữa hai phía (có thể khởi chạy command processor con khi xử lý lệnh nội bộ). CMD cũng có `&`, `&&`, `||` để ghép lệnh, nhưng cách đánh giá trạng thái và việc giữ biến/đầu ra có những khác biệt so với Bash.

**Chú ý quan trọng:**

- CMD không có tùy chọn `set -o pipefail` hoặc mảng `PIPESTATUS` của Bash.
- Lỗi khi đọc/ghi pipe phía chương trình native Windows có thể được báo qua **API/exit code riêng**, không phải mô hình Unix `SIGPIPE = 13`.
- Trên Windows, `echo`, `findstr`, `more` và các chương trình khác có quy tắc xử lý newline/encoding khác tiện ích Unix; không dùng kết quả hiển thị để kết luận byte stream giống nhau.
- Khi tự viết batch, kiểm tra `ERRORLEVEL` theo ngữ cảnh và chương trình thực; không suy mã thoát của producer từ một pipeline chỉ qua phần cuối.

Để xử lý dữ liệu nhị phân hoặc cấu trúc giữa các tiến trình native, hãy kiểm tra giao thức của từng chương trình, shell và runtime thay vì dựa vào một phép thay thế cú pháp đơn giản từ Bash sang CMD.

## 17. Cách thiết kế pipeline ít bất ngờ

Một pipeline có thể ổn định hơn nếu bạn trả lời được năm câu hỏi trước khi đưa vào CI hoặc service:

| Câu hỏi | Quyết định thiết kế |
| --- | --- |
| **Bên ghi cần đẩy hết dữ liệu không?** | Nếu có, consumer phải đọc hết hoặc có giao thức dừng được phối hợp |
| **Bên nhận có được phép dừng sớm không?** | Nếu có, mô tả rõ cách xử lý `SIGPIPE`/`EPIPE` và mã thoát |
| **Đầu ra cần gần thời gian thực không?** | Kiểm tra flush/buffering ở từng stage, không chỉ kích thước pipe |
| **Có cả stdout và stderr không?** | Quyết định tách/gộp và bảo đảm các pipe được xả để tránh deadlock |
| **Lỗi của stage nào phải làm hỏng cả job?** | Dùng `pipefail`/kiểm tra riêng khi phù hợp, đồng thời xét trường hợp dừng sớm hợp lệ |

### 17.1. Với consumer chủ động cần một phần nhỏ

Nếu một pipeline được thiết kế để lấy **dòng đầu tiên**, việc consumer đóng pipe sớm là có chủ đích. Không nên thiết kế job sao cho **mọi SIGPIPE đều báo thất bại**, nhưng cũng không nên **bỏ mọi lỗi**.

Với đầu vào hữu hạn, nếu muốn tránh đóng pipe sớm và chấp nhận đọc toàn bộ dữ liệu, một lựa chọn là:

```bash
printf 'one\ntwo\nthree\n' | sed -n '1p'
```

`sed -n '1p'` trong ví dụ này in dòng đầu **nhưng vẫn đọc đến EOF** vì không có lệnh `q` để thoát sớm. Nó tránh cơ chế consumer cố ý đóng pipe sau dòng đầu, nhưng **không phù hợp cho luồng vô hạn**: consumer sẽ đợi mãi để kết thúc pipeline. Đây là một **đánh đổi** giữa xử lý đầy đủ và dừng sớm, không phải một mẹo tối ưu vô điều kiện.

### 17.2. Với pipeline cần xử lý hết dữ liệu

```bash
(
  set -o pipefail
  printf 'b\na\nc\n' | sort | grep 'a'
  status=$?
  printf 'Trạng thái pipeline: %s\n' "$status"
)
```

Pipeline này **hữu hạn** và các chương trình thông thường đọc hết đầu vào. Với công cụ có sẵn trên Unix, `pipefail` giúp phát hiện lỗi của các stage thay vì chỉ nhìn `grep`.

Khi có chuyển hướng ghi file, hãy dùng file thử nghiệm riêng trước, kiểm tra quyền và mã thoát, và tránh ghi đè chính tệp đầu vào.

### 17.3. Khi debug, giới hạn dữ liệu và thời gian

Với một nguồn dữ liệu liên tục, không chạy trực tiếp một pipeline mà bạn **không biết cách dừng**. Trên terminal Unix, `Ctrl+C` thường gửi SIGINT tới nhóm tiến trình foreground; chương trình có thể xử lý tín hiệu khác nhau. Nếu sử dụng `timeout` (thường có ở GNU coreutils), hãy kiểm tra công cụ có tồn tại và hiểu timeout tác động tới tiến trình/nhóm tiến trình nào.

Trong chẩn đoán thường ngày, ưu tiên **nguồn hữu hạn vài dòng** hoặc dữ liệu giả để kiểm tra hoạt động của pipeline trước khi thử với dòng dữ liệu thật.

## 18. Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Đến khi producer kết thúc mới thấy nhiều dòng | Producer hoặc filter **block-buffered**, hoặc công cụ cần EOF | Xác định stage chậm; xem flush/tùy chọn line-buffering và logic xử lý |
| Producer ngừng ghi một lúc, consumer vẫn chạy | Consumer đọc chậm khiến **pipe đầy** | Đo tốc độ consumer, lượng dữ liệu và năng lực xử lý; xem backpressure |
| Consumer không kết thúc dù producer “đã xong” | Vẫn còn **đầu ghi pipe đang mở** | Kiểm tra child process/fd và thời điểm đóng đúng |
| `yes | head` in đúng nhưng `pipefail` báo lỗi | Head dừng sớm; producer có thể nhận `SIGPIPE` | Chụp `PIPESTATUS`, kiểm tra consumer và yêu cầu nghiệp vụ |
| Lỗi `Broken pipe` trên stderr | Bên đọc đã đóng, producer vẫn ghi | Xác định vì sao bên đọc đóng; xử lý dừng sớm hợp lệ hoặc lỗi reader |
| Pipeline báo thành công dù stage đầu thất bại | Bash mặc định lấy trạng thái stage cuối | Dùng `PIPESTATUS`, cân nhắc `pipefail` |
| Pipeline báo lỗi với `head` dù kết quả mong muốn đã có | `pipefail` nhìn thấy `SIGPIPE` dự kiến | Thiết kế chính sách thành công rõ ràng; không dùng `|| true` bừa |
| Đổi `stdbuf` không có tác dụng | Runtime tự đệm, không dùng stdio hoặc stage khác chậm | Kiểm tra công cụ và chương trình có hỗ trợ không |
| Pipeline có `sort` không xuất gì khi nguồn chưa đóng | `sort` cần đủ đầu vào/EOF | Cho nguồn hữu hạn hoặc chọn thuật toán streaming khác |
| Ứng dụng tạo subprocess bị treo | Cha không đọc stderr, pipe đầy; hoặc đợi exit quá sớm | Đọc cả stdout/stderr đồng thời, đóng fd dư |
| PowerShell `Select-Object -First` dừng sớm | Pipeline object được engine tối ưu dừng | Không tự suy ra SIGPIPE 141; xem loại stage, version |
| Chỉ thấy lỗi trên terminal, không thấy trong pipe | Pipe mặc định nối stdout, stderr đi riêng | Chọn redirect stderr có chủ đích như `2>&1` theo đúng shell |

## 19. Bài tập thực hành có lời giải

### Bài 1 — Nhận diện bộ đệm nào đang giữ dữ liệu

Một producer mỗi giây tạo một dòng, nhưng chỉ khi kết thúc sau 20 giây thì consumer mới nhận tất cả dòng. Consumer đọc rất nhanh.

**Câu hỏi:** Có thể kết luận kernel pipe đầy vì consumer chậm không?

**Đáp án:** Không. Consumer nhanh và dữ liệu tới theo một đợt gợi ý **buffering ở producer hoặc một stage trung gian** hay logic chỉ phát output khi kết thúc. Cần kiểm tra stdout đích, flush và khả năng chương trình cần EOF trước khi kết luận.

### Bài 2 — Bên đọc chậm khiến bên ghi ra sao?

Một producer tạo dữ liệu liên tục, consumer mỗi giây chỉ đọc một lượng nhỏ nhưng **giữ đầu đọc mở**.

**Câu hỏi:** Khi pipe đầy, producer sẽ nhận ngay `SIGPIPE` hay thường phải chờ?

**Đáp án:** Với pipe blocking thông thường, producer **chờ** cho đến khi có chỗ trống hoặc trạng thái thay đổi. `SIGPIPE`/`EPIPE` gắn với việc **không còn đầu đọc**, không chỉ với consumer chậm.

### Bài 3 — Khi nào consumer thấy EOF?

Producer chính đóng đầu ghi nhưng một tiến trình con khác vẫn giữ **bản sao đầu ghi** mở, dù nó không ghi gì.

**Câu hỏi:** Consumer đã chắc chắn nhận EOF chưa?

**Đáp án:** Chưa. Khi còn writer mở, consumer có thể tiếp tục chờ dữ liệu. EOF chỉ tới khi **mọi đầu ghi** đều đóng và bộ đệm còn lại đã được đọc hết.

### Bài 4 — Dự đoán mã thoát mặc định

```bash
false | true
printf '%s\n' "$?"
```

**Đáp án:** Thường in `0` trong Bash mặc định vì `true` là stage cuối. Điều đó **không chứng minh** `false` thành công.

### Bài 5 — Dự đoán tác động của `pipefail`

```bash
(
  set -o pipefail
  false | true
  printf '%s\n' "$?"
)
```

**Đáp án:** In `1`. `pipefail` chọn trạng thái thất bại của stage ngoài cùng bên phải có mã khác 0; ví dụ có một stage lỗi là `false`.

### Bài 6 — `yes | head` có nhất thiết là lỗi nghiệp vụ?

```bash
yes item | head -n 1
```

**Câu hỏi:** Nếu thấy đúng một dòng `item` nhưng producer kết thúc vì SIGPIPE, có nên coi pipeline luôn thất bại không?

**Đáp án:** Không thể quyết định chỉ từ mã SIGPIPE. Nếu mục tiêu đúng là **đọc một dòng rồi dừng**, việc đầu đọc đóng sớm có thể bình thường. Nhưng phải kiểm tra rằng consumer **thành công có chủ đích** chứ không đóng vì một lỗi khác, và xác định chính sách mã thoát phù hợp.

### Bài 7 — `PIPESTATUS` cần được đọc khi nào?

```bash
false | true
echo 'đang debug'
printf '%s\n' "${PIPESTATUS[*]}"
```

**Câu hỏi:** Tại sao kết quả cuối không còn phản ánh chính xác pipeline đầu?

**Đáp án:** `echo` là một lệnh mới, đã cập nhật `PIPESTATUS`. Đúng hơn:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[*]}"
```

### Bài 8 — Độ trễ do `sort` có phải lỗi buffering không?

Một stream chưa kết thúc được đưa qua `sort`, và bạn không thấy kết quả sắp xếp cuối cùng.

**Đáp án:** `sort` thường cần đọc hết đầu vào để xác định thứ tự đúng cho toàn bộ dữ liệu. Đây có thể là **yêu cầu thuật toán chờ EOF**, không phải một lỗi buffering có thể sửa bằng `stdbuf`.

### Bài 9 — Hai pipe stdout/stderr khiến subprocess treo

Ứng dụng cha chỉ đọc stdout của tiến trình con, trong khi tiến trình con ghi rất nhiều stderr và bị kẹt.

**Câu hỏi:** Giải pháp đúng hơn là tăng dung lượng pipe hay đọc cả hai luồng?

**Đáp án:** **Đọc đồng thời cả stdout và stderr**, dùng API hỗ trợ hoặc phối hợp an toàn các luồng, là cách xử lý nguyên nhân. Tăng kích thước buffer có thể chỉ trì hoãn lúc treo.

### Bài 10 — PowerShell có mặc định giống Unix pipe không?

```powershell
1..100 | Select-Object -First 1
```

**Câu hỏi:** Có thể kết luận một tiến trình Unix bị `SIGPIPE` và trả `141` không?

**Đáp án:** Không. Đây là **pipeline đối tượng của PowerShell**; việc `Select-Object` ngừng nhận phần tử có cơ chế riêng. Không áp mô hình lỗi SIGPIPE của Unix native pipe một cách máy móc.

### Bài 11 — Ghép lệnh với trạng thái pipeline

```bash
false | true && printf 'OK\n'
```

**Câu hỏi:** Vì sao có thể in `OK`? Điều gì thay đổi khi bật `pipefail`?

**Đáp án:** Mặc định Bash dùng trạng thái stage cuối (`true` trả `0`), nên nhánh `&&` được chạy. Với `pipefail`, pipeline thất bại do `false`, nên nhánh `&&` bị bỏ qua. Ví dụ nhấn mạnh **ghép lệnh phụ thuộc trạng thái**, không chỉ dữ liệu in ra.

## 20. Ghi nhớ

- **Pipe có bộ đệm hữu hạn.** Bên nhận chậm có thể tạo *backpressure* khiến bên ghi tạm chờ; đó **không đồng nghĩa** đầu đọc đã đóng.
- **Buffering của ứng dụng khác pipe buffer của kernel.** Dữ liệu có thể chưa rời producer vì thư viện chưa flush; `stdbuf`, line buffering hoặc API flush chỉ hữu ích khi chương trình và môi trường hỗ trợ.
- **EOF chỉ tới khi mọi đầu ghi đã đóng** và dữ liệu còn trong pipe đã đọc hết. Nếu còn writer mở, consumer có thể tiếp tục chờ dù không còn dữ liệu mới.
- **`SIGPIPE`/`EPIPE` trên Unix** xuất hiện khi writer cố ghi mà **không còn reader**; `head` dừng sớm có chủ đích là tình huống thường gặp nhưng không chứng minh mọi lỗi broken pipe đều bình thường.
- **Bash mặc định lấy trạng thái stage cuối**; `PIPESTATUS` cho biết từng stage, còn `pipefail` có thể làm pipeline báo lỗi khi producer bị SIGPIPE. `&&`, `||`, `set -e` sẽ chịu tác động của cách xác định trạng thái đó.
- **PowerShell có pipeline đối tượng**, CMD/Windows có quy tắc tiến trình và mã lỗi riêng. Không tự suy `SIGPIPE = 141` cho mọi pipeline trên mọi hệ thống.
- **Thiết kế luồng an toàn** cần biết consumer có được dừng sớm hay không, phải đọc/đóng cả stdout và stderr đúng cách, và chọn chính sách lỗi phù hợp với nghiệp vụ trước khi đưa pipeline vào CI.
