# Khả năng chạy đồng thời giữa các chặng

## 1. Một pipeline có bắt buộc chạy từng lệnh xong mới chạy lệnh tiếp theo?

Hãy xem lệnh Bash:

~~~bash
printf 'alpha\nbeta\ngamma\n' | grep 'a' | sort
~~~

Dấu <code>|</code> nối **stdout của chặng bên trái** với **stdin của chặng bên phải**. Bash không phải đợi <code>printf</code> chạy xong mới bắt đầu <code>grep</code>, rồi đợi <code>grep</code> kết thúc mới khởi động <code>sort</code>. Các chặng của một pipeline có thể **cùng tồn tại và thực hiện công việc chồng lấp theo thời gian**, trong phạm vi cơ chế xử lý của shell và hệ điều hành.

Điều này khác một chuỗi lệnh dùng dấu chấm phẩy:

~~~bash
first_command
second_command
third_command
~~~

Các lệnh trong chuỗi trên được thực thi tuần tự theo dòng điều khiển của shell; trong khi pipeline kết nối các chặng bằng luồng dữ liệu.

Bài học thuộc chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Hiểu tính đồng thời giữa các chặng giúp bạn viết script Bash và PowerShell đọc/ghi luồng đúng, tiết kiệm bộ nhớ khi xử lý dữ liệu, kiểm soát tiến trình, mã thoát, PATH và quoting, đồng thời chẩn đoán các trường hợp pipeline bị chậm, treo hoặc báo thành công giả.

Sau bài này, bạn sẽ có thể:

- Giải thích ý nghĩa của **concurrency**, **parallelism**, **streaming** và **backpressure** trong pipeline.
- Mô tả cách các chặng Bash được khởi chạy và trao đổi dữ liệu qua pipe của hệ điều hành.
- Chứng minh bằng thí nghiệm rằng producer và consumer có thể làm việc cùng lúc.
- Phân biệt **chặng đang chạy** với **chặng đã tạo ra đầu ra**; nhận biết lệnh có buffering.
- Hiểu điều gì xảy ra khi chặng sau đọc chậm hoặc kết thúc sớm.
- Kiểm tra lỗi từng chặng bằng <code>PIPESTATUS</code> và <code>pipefail</code>.
- Phân biệt pipeline với <code>;</code>, <code>&amp;&amp;</code>, <code>||</code> và chạy nền bằng <code>&amp;</code>.
- So sánh pipeline tiến trình Bash với pipeline đối tượng PowerShell, tránh đồng nhất streaming với chạy song song nhiều luồng.

## 2. Ba khái niệm phải tách bạch

### 2.1. Concurrent: các công việc có thể tiến triển xen kẽ

**Concurrency** nghĩa là hai hoặc nhiều công việc có khoảng thời gian hoạt động chồng lấp. Hệ điều hành có thể phân lịch cho mỗi tiến trình lần lượt trên một CPU; không bắt buộc các chặng phải thực thi CPU cùng một thời điểm.

Trong Bash, khi các chặng là chương trình ngoài, shell thường tạo và kết nối nhiều tiến trình. Chúng có thể lần lượt đọc, xử lý, ghi dữ liệu mà không phải theo trình tự “đợi chặng trước hoàn tất rồi mới bắt đầu”.

### 2.2. Parallel: thực sự chạy đồng thời trên tài nguyên xử lý

**Parallelism** là trường hợp nhiều công việc thật sự được thực thi đồng thời, chẳng hạn trên các lõi CPU khác nhau. Pipeline nhiều tiến trình **có khả năng** tận dụng nhiều lõi nếu các chặng đều tính toán nặng và máy đủ tài nguyên, nhưng cú pháp <code>|</code> không đảm bảo tăng tốc hoặc đảm bảo mọi chặng cùng tiêu thụ CPU ngay lập tức.

Một chặng có thể đang đợi input, đợi pipe có chỗ trống, đợi I/O đĩa hoặc bị scheduler tạm dừng. Vì vậy concurrent không đồng nghĩa với việc tất cả đều bận làm việc ở từng mili giây.

### 2.3. Streaming: chặng sau có thể xử lý dữ liệu từng phần

**Streaming** là cách dữ liệu được truyền dần thay vì luôn lưu toàn bộ tập dữ liệu rồi mới chuyển. Lệnh đọc từng dòng có thể xử lý ngay khi dòng đầu xuất hiện.

Tuy nhiên, **không phải mọi chặng đều xuất dữ liệu ngay**. Ví dụ <code>sort</code> thường cần đọc toàn bộ đầu vào để xác định thứ tự cuối cùng, nên có thể chỉ xuất kết quả khi nhận EOF.

| Khái niệm | Câu hỏi cốt lõi | Điều không được suy diễn |
| --- | --- | --- |
| Concurrency | Các chặng có thể có thời gian chạy chồng lấp không? | Không bảo đảm mọi chặng cùng dùng CPU |
| Parallelism | Các công việc có thực sự chạy song song trên tài nguyên tính toán? | Không được suy ra chỉ từ một dấu pipe |
| Streaming | Chặng sau có thể tiêu thụ dữ liệu khi chặng trước chưa kết thúc không? | Không bảo đảm mọi lệnh đều xuất kết quả từng dòng |
| Buffering | Dữ liệu có được giữ tạm trong pipe/thư viện/chương trình không? | Không phải dữ liệu nào cũng được chuyển ngay |
| Backpressure | Chặng chậm có thể khiến chặng trước phải chờ không? | Không thể giả định tốc độ producer quyết định toàn bộ pipeline |

## 3. Mô hình dữ liệu và thời gian của một pipeline

Xét pipeline Bash:

~~~bash
generate_data | transform_data | save_data
~~~

Đây là các tên lệnh minh họa; không phải tiện ích có sẵn. Mô hình:

~~~mermaid
flowchart LR
    A["Chặng 1: tạo dữ liệu"] -->|"stdout → pipe A"| B["Chặng 2: biến đổi"]
    B -->|"stdout → pipe B"| C["Chặng 3: tiêu thụ"]
    X["stdin ngoài pipeline"] -.-> A
    C --> Y["stdout cuối pipeline"]
~~~

Mỗi chặng nhận luồng từ vị trí khác nhau:

- Chặng đầu nhận stdin như shell cấp hoặc thông qua redirection.
- Chặng giữa thường nhận stdin từ stdout của chặng trước.
- Chặng cuối xuất stdout theo quy tắc của lời gọi, thường ra terminal hoặc file được redirect.
- Stderr của các chặng **không tự được đưa vào pipe stdout**; nó thường vẫn đi tới stderr của tiến trình cha, trừ khi có chuyển hướng riêng.

Một sơ đồ thời gian có thể như sau:

~~~text
Thoi gian ---->

Producer:  [tao A][cho][tao B][tao C][ket thuc]
Pipe:           A         B      C   EOF
Consumer:       [xu ly A][xu ly B][xu ly C][ket thuc]
               ^ Hoat dong cua hai chang chong lap
~~~

Sơ đồ chỉ thể hiện một lịch trình có thể xảy ra, không phải bảo đảm chính xác thứ tự các thông báo trên mọi máy.

### 3.1. Thứ tự dữ liệu trong pipe

Pipe là một luồng byte có thứ tự. Nếu **một producer** ghi tuần tự A rồi B vào cùng một pipe và không có lỗi, consumer sẽ đọc các byte theo thứ tự đã ghi. Nhưng:

- Ranh giới một lần <code>write()</code> không nhất thiết trùng ranh giới một lần <code>read()</code>.
- Đầu ra có thể được chia theo block, không phải luôn theo từng dòng.
- Nếu nhiều tiến trình cùng ghi vào một pipe, thứ tự xen kẽ giữa các producer phụ thuộc lịch chạy và giới hạn tính nguyên tử của thao tác ghi.

Vì vậy, script dùng <code>read</code> theo dòng cần đảm bảo dữ liệu có newline phù hợp hoặc xử lý được dòng cuối không kết thúc bằng newline.

## 4. Bash khởi chạy các chặng như thế nào?

Với các pipeline thông thường của Bash trên hệ Unix, shell thiết lập các pipe, khởi chạy các chặng rồi chờ pipeline hoàn thành khi chạy foreground.

Ví dụ:

~~~bash
printf 'one\ntwo\n' | grep 'o' | wc -l
~~~

Tại thời điểm pipeline hoạt động, <code>grep</code> có thể đang đợi dữ liệu hoặc đang xử lý trong khi <code>printf</code> vẫn còn hoạt động. <code>wc</code> có thể đọc được dữ liệu từ <code>grep</code> trước khi tất cả tiến trình hoàn tất, nhưng thường cần EOF mới in số đếm tổng.

Bash chạy mỗi chặng pipeline trong môi trường thực thi thích hợp, thường là **tiến trình con hoặc subshell**. Với builtin hoặc function, chặng pipeline vẫn thường được tách môi trường, nên thay đổi biến bên trong không tự trở về shell cha. Có ngoại lệ <code>lastpipe</code> được bàn riêng ở mục 11.

### 4.1. Quan sát PID chặng bằng BASHPID

Trong Bash, biến đặc biệt <code>BASHPID</code> cho biết PID của Bash đang thực thi ngữ cảnh hiện tại:

~~~bash
producer() {
  printf 'Producer BASHPID=%s\n' "$BASHPID" >&2
  printf 'alpha\nbeta\n'
}

consumer() {
  printf 'Consumer BASHPID=%s\n' "$BASHPID" >&2
  while IFS= read -r line; do
    printf 'Got: %s\n' "$line"
  done
}

producer | consumer
~~~

Các thông báo PID được ghi ra stderr để không trở thành dữ liệu đầu vào của consumer. Trên Bash thông thường, bạn có thể thấy PID hai chặng khác nhau. **Thứ tự thông báo trên stderr không được đảm bảo**, vì hai chặng được phân lịch độc lập.

Không dùng <code>$$</code> để suy luận PID của mọi Bash subshell: trong Bash, <code>$$</code> thường vẫn là PID shell gốc trong một số ngữ cảnh subshell, còn <code>BASHPID</code> phản ánh PID Bash hiện tại. Sự khác nhau này có ích khi tìm hiểu tính đồng thời.

### 4.2. Shell chờ khi pipeline ở foreground

~~~bash
printf 'done\n' | cat
printf 'Pipeline da ket thuc\n'
~~~

Theo dòng điều khiển thông thường của Bash, câu lệnh thứ hai bắt đầu sau khi foreground pipeline kết thúc. Trong nội bộ pipeline, các chặng có thể chạy chồng lấp; **giữa hai pipeline foreground riêng biệt**, shell vẫn thực hiện tuần tự nếu không yêu cầu chạy nền.

Đừng suy ra rằng chỉ cần dùng pipe là toàn bộ script trở thành bất đồng bộ.

## 5. Thí nghiệm: chứng minh hai chặng chạy chồng lấp

Ví dụ sau chỉ dùng Bash, <code>printf</code>, <code>sleep</code> và <code>read</code>; không tạo hay xóa file. Mỗi chặng vừa làm việc vừa đợi một giây.

~~~bash
(
  SECONDS=0

  producer() {
    printf 'A\n'
    sleep 1
    printf 'B\n'
    sleep 1
  }

  consumer() {
    while IFS= read -r line; do
      printf 'Nhan %s tai ~%s giay\n' "$line" "$SECONDS"
      sleep 1
    done
  }

  producer | consumer
  printf 'Tong thoi gian ~%s giay\n' "$SECONDS"
)
~~~

Khi chạy trong một môi trường không quá tải, kết quả có thể tương tự:

~~~text
Nhan A tai ~0 giay
Nhan B tai ~1 giay
Tong thoi gian ~2 giay
~~~

Vì sao? Producer gửi A rồi đợi một giây, trong lúc consumer có thể xử lý A và cũng đợi một giây. Đến gần giây thứ nhất, producer gửi B, consumer bắt đầu xử lý B. Tổng thời gian xấp xỉ **hai giây** thay vì cộng toàn bộ bốn lần đợi thành bốn giây.

Các con số chỉ để minh họa. <code>SECONDS</code> có độ phân giải giây, chi phí khởi tạo và scheduler có thể khiến kết quả lệch. Nếu chạy riêng producer đến hết (khoảng hai giây), sau đó mới chạy consumer trên dữ liệu đã thu (khoảng hai giây), tổng thời gian có thể gần bốn giây.

### 5.1. Điều gì chứng minh tính đồng thời?

- Dòng A được consumer nhận **trước** khi producer kết thúc toàn bộ công việc.
- Khoảng thời gian các chặng đợi/xử lý có thể chồng lấp.
- Tổng thời gian thường nhỏ hơn tổng thời gian của hai công việc hoàn toàn tuần tự.

Thí nghiệm không chứng minh hai chặng dùng **hai lõi CPU**; các lệnh <code>sleep</code> chủ yếu cho tiến trình chờ. Nó chứng minh được luồng dữ liệu chuyển đi khi producer chưa kết thúc.

## 6. Pipe là bộ đệm hữu hạn: đồng thời không có nghĩa là không chờ

Pipe ở hệ điều hành có dung lượng đệm hữu hạn, không phải một kho chứa vô hạn. Producer ghi dữ liệu vào pipe, consumer đọc dữ liệu đó.

~~~mermaid
flowchart LR
    P["Producer ghi nhanh"] --> K["Pipe buffer hữu hạn"]
    K --> C["Consumer đọc chậm"]
    C -.->|"Đọc chậm làm buffer đầy"| K
    K -.->|"Buffer đầy → producer có thể bị chặn khi ghi"| P
~~~

Ba trường hợp chính:

1. **Chưa có dữ liệu:** consumer đang chờ đọc có thể bị block cho tới khi producer ghi thêm hoặc mọi đầu ghi đóng.
2. **Còn chỗ trong pipe:** producer có thể ghi và tiếp tục mà không đợi consumer xử lý xong từng byte.
3. **Pipe đầy:** producer ghi theo chế độ blocking thông thường phải chờ tới khi consumer đọc bớt dữ liệu.

Cơ chế người đọc chậm kéo người viết chậm theo thường gọi là **backpressure**.

### 6.1. Vì sao backpressure hữu ích?

Nếu producer tạo 1 GB dữ liệu mỗi giây nhưng consumer chỉ xử lý được 10 MB mỗi giây, chương trình không thể coi pipe như một vùng nhớ không giới hạn. Bộ đệm hữu hạn khiến producer bị chặn khi cần, qua đó **giới hạn lượng dữ liệu tồn đọng** mà không cần lưu toàn bộ đầu vào.

Đó là một lý do pipeline streaming có thể xử lý tập dữ liệu lớn mà không phải tải tất cả vào RAM của một chương trình. Tuy vậy, từng chặng **có thể tự tích lũy dữ liệu trong bộ nhớ**; pipe hữu hạn không bảo đảm mọi chương trình đều tiêu thụ ít RAM.

### 6.2. Backpressure có thể làm pipeline chậm hoặc trông như treo

Nếu consumer chậm do CPU, I/O đĩa hoặc một tài nguyên khác, producer có thể phải chờ ghi. Pipeline lúc đó không phải lỗi của shell.

Một trường hợp rủi ro hơn là các tiến trình chờ lẫn nhau vì thiết kế giao thức dữ liệu không đúng. Chẳng hạn consumer chờ một dòng kết thúc bằng newline trong khi producer chờ phản hồi từ kênh khác nhưng chưa flush dữ liệu. Để chẩn đoán, kiểm tra nơi các chặng đang block, dữ liệu đã flush chưa và lúc nào EOF được gửi.

## 7. EOF, đóng pipe và kết thúc sớm của consumer

Một chặng đọc stdin thường kết thúc khi nhận **EOF**: không còn dữ liệu và mọi đầu ghi liên quan đã đóng. Trong pipeline đơn giản, việc producer kết thúc và đóng phía ghi cho consumer biết sẽ không có thêm byte nào.

Ví dụ:

~~~bash
printf 'first\nsecond\n' | cat
~~~

<code>cat</code> đọc tới EOF rồi kết thúc. Nếu producer giữ đầu ghi mở mãi nhưng không gửi dữ liệu, consumer có thể tiếp tục chờ dù trước đó đã đọc một số dòng.

### 7.1. Consumer dừng sớm: head và SIGPIPE

~~~bash
yes | head -n 3
~~~

Ví dụ này trên hệ Unix có <code>yes</code> và <code>head</code>. <code>head</code> chỉ cần ba dòng, rồi có thể đóng đầu đọc. Producer <code>yes</code> vẫn có thể cố ghi thêm; khi không còn reader, nó thường gặp tín hiệu **SIGPIPE** hoặc lỗi ghi tương ứng.

Những điều cần phân biệt:

- <code>head</code> kết thúc đúng mục đích **không có nghĩa** producer cũng kết thúc với mã 0.
- Trên hệ Unix, tiến trình chết vì SIGPIPE (tín hiệu 13) thường được Bash biểu diễn bằng trạng thái **141 = 128 + 13**, nhưng kết quả có thể tùy chương trình, nền tảng và cách xử lý tín hiệu.
- Đây có thể là hành vi bình thường khi chủ động giới hạn dữ liệu, nhưng lại quan trọng nếu script bật <code>pipefail</code> và muốn coi toàn bộ pipeline thành công.

Không dùng <code>yes</code> đơn lẻ để thử nghiệm vì nó sẽ tiếp tục tạo dữ liệu không giới hạn; chỉ dùng cùng consumer giới hạn hoặc kiểm soát hủy tiến trình.

### 7.2. Nhiều reader/writer hoặc file descriptor bị giữ mở

Nếu một tiến trình con khác vô tình giữ đầu ghi của pipe, consumer có thể không nhận EOF như bạn mong đợi. Đây là lỗi thiết kế file descriptor hoặc vòng đời tiến trình, thường gặp trong hệ thống tự tạo pipe/phối hợp nhiều tiến trình.

Với shell pipeline đơn giản, Bash quản lý phần lớn việc nối và đóng file descriptor. Khi tự viết chương trình native, wrapper hoặc xử lý background process, cần kiểm tra tài nguyên nào được kế thừa và khi nào chúng được đóng.

## 8. Một chặng đang chạy không đồng nghĩa một chặng đang xuất dữ liệu

### 8.1. Chương trình streaming

Một số chương trình xử lý dữ liệu từng dòng/từng block và có thể xuất kết quả khi nhận được một phần đầu vào. Các bộ lọc như <code>cat</code> thường phù hợp với kiểu streaming đơn giản.

~~~bash
printf 'A\nB\nC\n' | cat
~~~

Tuy nhiên, ngay cả khi logic chương trình xử lý dòng, đầu ra nhìn thấy tại chặng tiếp theo còn phụ thuộc vào **buffering ở thư viện stdout**.

### 8.2. Chương trình cần toàn bộ đầu vào

~~~bash
printf 'C\nA\nB\n' | sort
~~~

<code>sort</code> thường phải đọc toàn bộ tập dữ liệu hoặc một lượng lớn dữ liệu rồi mới tạo thứ tự cuối cùng. Chặng <code>sort</code> có thể đã **được khởi chạy từ sớm**, nhưng output chưa xuất hiện cho đến khi nó có đủ dữ liệu.

Những chặng như <code>sort</code>, một số công cụ tổng hợp, nén hoặc báo cáo có thể tạo “điểm chặn” trong luồng streaming. Vì vậy hãy kiểm tra thuật toán của từng chặng thay vì chỉ xem cú pháp pipeline.

### 8.3. Buffering stdout của thư viện

Khi stdout nối với terminal, một số chương trình dùng **line buffering**; khi stdout nối với pipe hoặc file, chúng có thể dùng **block buffering**. Điều này phụ thuộc chương trình và thư viện.

Hệ quả: producer đã xử lý nhiều dòng, nhưng consumer chưa thấy dòng nào vì dữ liệu vẫn ở bộ đệm người dùng, chưa được flush tới pipe.

Các hướng xử lý thường gặp:

- Dùng chế độ **unbuffered** hoặc **line-buffered** khi chương trình hỗ trợ.
- Chủ động gọi hàm flush trong chương trình tự viết.
- Dùng tùy chọn tương ứng của runtime, ví dụ <code>python -u</code> khi thích hợp.
- Trên hệ GNU, <code>grep --line-buffered</code> là tùy chọn hữu ích trong một số pipeline; không giả định mọi bản grep đều có.
- Trên hệ có GNU <code>stdbuf</code>, có thể điều chỉnh buffering với một số chương trình phù hợp; công cụ này không giải quyết mọi kiểu buffering nội bộ.

Đừng mặc định <code>sleep</code> hoặc đặt thêm một pipe là cách khắc phục buffering. Cần xác định **chặng nào đang giữ dữ liệu**.

## 9. Pipeline exit status: kết quả cuối chưa chắc phản ánh mọi lỗi

Bash mặc định dùng **trạng thái của chặng cuối** làm trạng thái kết quả pipeline, nếu không bật <code>pipefail</code> và không có các biến thể cú pháp khác.

~~~bash
false | true
printf 'Trang thai pipeline mac dinh: %s\n' "$?"
~~~

Kết quả thông thường là <code>0</code>, vì <code>true</code> (chặng cuối) thành công, dù <code>false</code> (chặng đầu) trả mã khác 0.

**Không được đồng nhất trạng thái pipeline = 0 với việc mọi chặng thành công.** Trong automation, điều này có thể khiến một lỗi ở bước đọc dữ liệu, chuyển đổi định dạng hoặc giải nén bị che mất bởi chặng cuối ghi file thành công.

### 9.1. Xem trạng thái từng chặng bằng PIPESTATUS

Bash có mảng đặc biệt <code>PIPESTATUS</code> chứa trạng thái của các lệnh trong foreground pipeline vừa hoàn tất:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Stage 1: %s\n' "${codes[0]}"
printf 'Stage 2: %s\n' "${codes[1]}"
~~~

Kỳ vọng:

~~~text
Stage 1: 1
Stage 2: 0
~~~

**Phải sao chép <code>PIPESTATUS</code> ngay lập tức**, trước khi chạy lệnh khác như <code>printf</code>, <code>echo</code> hoặc một phép gán riêng. Các lệnh đó có thể cập nhật mảng trạng thái đặc biệt.

<code>PIPESTATUS</code> là tính năng của Bash, không phải biến tiêu chuẩn của mọi shell POSIX <code>sh</code> và cũng không có cùng ngữ nghĩa trong PowerShell.

### 9.2. Bật pipefail để không bỏ qua lỗi ở các chặng trước

~~~bash
(
  set -o pipefail

  false | true
  rc=$?

  printf 'Pipeline status voi pipefail: %s\n' "$rc"
)
~~~

Khi bật <code>pipefail</code>, trạng thái pipeline là **mã khác 0 của chặng ngoài cùng bên phải trong số các chặng thất bại**, hoặc 0 nếu tất cả chặng trả 0.

Trong ví dụ trên, kết quả là 1. Chạy trong subshell để không để lại tùy chọn <code>pipefail</code> trong phiên Bash cha.

Nếu có ba chặng:

~~~bash
(
  set -o pipefail
  bash -c 'exit 3' | bash -c 'exit 4' | true
  rc=$?
  printf 'Exit code: %s\n' "$rc"
)
~~~

Kết quả thông thường là **4** vì đó là trạng thái khác 0 của chặng thất bại nằm xa nhất về bên phải. <code>pipefail</code> không tự cộng mã lỗi hoặc luôn trả mã lỗi của chặng đầu.

### 9.3. SIGPIPE là tình huống phải diễn giải theo nghiệp vụ

Nếu cố ý đọc vài dòng đầu của một luồng rất dài:

~~~bash
(
  set -o pipefail
  yes | head -n 3
  rc=$?
  printf 'Pipeline exit: %s\n' "$rc"
)
~~~

Kết quả có thể khác 0 do producer gặp SIGPIPE sau khi consumer đã đủ dữ liệu. Vì thế, **bật pipefail giúp phát hiện lỗi nhưng đòi hỏi bạn hiểu ý nghĩa của từng lỗi**. Đừng chỉ xóa bỏ mọi mã khác 0; nếu việc dừng sớm là chủ đích, hãy thiết kế logic và cách bắt trạng thái phù hợp.

## 10. set -e không thay cho kiểm tra trạng thái pipeline

Trong Bash, <code>set -e</code> (*errexit*) có nhiều ngoại lệ cú pháp. Tác dụng còn bị ảnh hưởng bởi các cấu trúc <code>if</code>, <code>while</code>, danh sách <code>&amp;&amp;</code>/<code>||</code>, pipeline và <code>pipefail</code>.

Ví dụ:

~~~bash
(
  set -e
  false | true
  printf 'Van chay neu pipeline duoc xem la thanh cong\n'
)
~~~

Với Bash mặc định không bật <code>pipefail</code>, pipeline thường trả 0 từ chặng cuối, nên <code>set -e</code> không xem pipeline này là thất bại.

So sánh:

~~~bash
(
  set -e
  set -o pipefail
  false | true
  printf 'Dong nay thuong khong duoc chay\n'
)
~~~

Bash trong subshell thường kết thúc khi pipeline được xem là thất bại. Tuy vậy, **đừng dựa tuyệt đối vào <code>set -e</code> để triển khai xử lý lỗi**, vì các trường hợp ngoại lệ theo ngữ cảnh dễ gây bất ngờ.

Nếu cần biết lỗi để báo cáo:

~~~bash
(
  set -o pipefail

  if false | true; then
    printf 'Pipeline thanh cong\n'
  else
    rc=$?
    printf 'Pipeline that bai: %s\n' "$rc" >&2
  fi
)
~~~

Đặt pipeline trong điều kiện <code>if</code> giúp quản lý rõ cả hai nhánh. Với pipeline thật, bạn còn cần hiểu mã 1 có thể là “không có kết quả phù hợp” ở một số tiện ích như <code>grep</code>, không nhất thiết là lỗi hệ thống.

## 11. Các chặng Bash thường ở môi trường riêng: biến không tự truyền ngược

Một bẫy phổ biến là thay biến trong chặng cuối rồi mong shell cha nhận giá trị đó:

~~~bash
count=0

printf 'a\nb\n' | while IFS= read -r line; do
  count=$((count + 1))
done

printf 'Count o shell cha: %s\n' "$count"
~~~

Trong Bash điển hình, kết quả là **0**, vì vòng <code>while</code> nằm trong chặng pipeline chạy ở subshell và sửa một bản sao của biến.

Đây không phải bằng chứng chặng cuối chạy sau; nó là kết quả của **môi trường thực thi tách biệt**.

### 11.1. Ngoại lệ lastpipe

Bash có tùy chọn <code>lastpipe</code>. Trong những điều kiện phù hợp, đặc biệt khi **job control** không hoạt động, Bash có thể chạy **chặng cuối** của pipeline ở môi trường shell hiện tại. Do đó, ví dụ biến đếm có thể cho kết quả khác nếu tùy chọn này được bật.

Không dựa vào <code>lastpipe</code> khi viết script cần chạy trên nhiều máy hoặc nhiều loại shell, trừ khi bạn kiểm soát và kiểm chứng rõ cấu hình.

### 11.2. Cách tránh phụ thuộc thay đổi biến trong pipeline

Nếu dữ liệu đã có trong file và bạn muốn vòng lặp sửa biến của shell hiện tại, có thể chuyển hướng stdin thay vì đặt vòng lặp bên phải pipe:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < './input.txt'

printf 'Count: %s\n' "$count"
~~~

Ví dụ giả định file <code>input.txt</code> tồn tại. Khi vòng <code>while</code> chạy trong shell hiện tại, thay đổi biến có thể còn lại sau khi vòng lặp kết thúc.

Nếu cần lấy **kết quả cuối** của một chặng pipeline, thường nên để chương trình xuất kết quả lên stdout, rồi gán/đọc qua một giao diện dữ liệu rõ ràng thay vì dựa vào tác động lên biến toàn cục.

## 12. Pipeline khác gì với ghép lệnh và chạy nền?

Cùng nhìn các cú pháp điều khiển luồng trong Bash:

| Cú pháp | Ý nghĩa chính | Có tự truyền stdout chặng trước sang stdin chặng sau không? |
| --- | --- | --- |
| <code>A \| B</code> | Pipeline dữ liệu; các chặng có thể chạy chồng lấp | **Có** |
| <code>A ; B</code> | Thực thi A rồi B, bất kể A thành công hay thất bại | Không |
| <code>A &amp;&amp; B</code> | Chỉ chạy B nếu A trả thành công (0) | Không |
| <code>A \|\| B</code> | Chỉ chạy B nếu A trả thất bại (khác 0) | Không |
| <code>A &amp; B</code> | Khởi chạy A nền, shell có thể tiếp tục B mà không chờ A | Không |
| <code>A \| B &amp;</code> | Khởi chạy cả pipeline ở nền | **Có**, giữa A và B |

### 12.1. Dấu chấm phẩy và điều kiện là tuần tự theo dòng điều khiển

~~~bash
printf 'Buoc 1\n'; printf 'Buoc 2\n'
~~~

~~~bash
mkdir -p './out' && printf 'Da co thu muc output\n'
~~~

Ở dạng <code>&amp;&amp;</code>, vế phải chỉ được chạy nếu vế trái trả mã 0. Đây là **ghép lệnh theo điều kiện**, khác cơ chế truyền dữ liệu streaming.

~~~bash
false || printf 'Chay nhanh du phong\n'
~~~

Dạng <code>||</code> chạy nhánh phải khi nhánh trái thất bại. Hai toán tử <code>&amp;&amp;</code> và <code>||</code> trong Bash có cùng mức ưu tiên và kết hợp từ trái sang phải; nếu logic phức tạp, hãy dùng nhóm lệnh hoặc <code>if</code> để thể hiện điều kiện rõ ràng.

### 12.2. Dấu & chạy nền không giống dấu |

~~~bash
sleep 2 &
job_pid=$!
printf 'Job nen: %s\n' "$job_pid"
wait "$job_pid"
printf 'Job nen da hoan tat\n'
~~~

Khi dùng <code>&amp;</code>, Bash thường không đợi tác vụ nền hoàn thành trước khi chạy lệnh tiếp theo. <code>$!</code> chứa PID của job chạy nền gần nhất theo ngữ nghĩa của Bash; <code>wait</code> đồng bộ hóa với job đã khởi chạy.

Điều này khác pipeline foreground: chặng sau **đọc dữ liệu** từ chặng trước qua pipe, còn hai lệnh bất kỳ chạy nền và foreground **không tự có** kênh truyền dữ liệu giữa chúng.

### 12.3. Ghép pipeline với điều kiện

~~~bash
(
  set -o pipefail
  printf 'a\nb\n' | grep 'a' && printf 'Xu ly tiep thanh cong\n'
)
~~~

Vế phải <code>&amp;&amp;</code> bắt đầu **sau khi pipeline bên trái hoàn thành thành công theo chính sách trạng thái đã đặt**. Bên trong pipeline, <code>printf</code> và <code>grep</code> vẫn có thể chạy chồng lấp.

Không diễn giải <code>&amp;&amp;</code> như một pipe dữ liệu hoặc <code>|</code> như một điều kiện “chỉ chạy nếu thành công”.

## 13. Concurrency và hiệu năng: khi nào pipeline có lợi?

Đối với xử lý dữ liệu lớn:

~~~bash
find ./logs -type f -name '*.log' | sort | wc -l
~~~

Các chặng có thể cùng chạy, và có thể không cần một file trung gian lưu mọi tên file. Tuy nhiên, cách viết này **không nhất thiết tối ưu** để đếm file: <code>sort</code> không cần thiết nếu chỉ đếm, và đầu ra tên file có newline có thể khiến việc đếm sai với một số tên file đặc biệt.

Ví dụ trên minh họa rằng **pipeline là cấu trúc truyền dữ liệu**, không tự đảm bảo thuật toán tối ưu. Với tên file có ký tự newline, cần giao thức tách bản ghi phù hợp (như dữ liệu phân tách bằng NUL khi công cụ hỗ trợ), thay vì mặc định một tên file tương ứng một dòng.

Khi đánh giá hiệu năng, hãy xét:

- **Throughput:** số đơn vị dữ liệu hoàn thành mỗi giây.
- **Latency:** thời gian từ lúc bản ghi đầu được tạo đến khi kết quả tương ứng xuất hiện.
- **Bottleneck:** chặng chậm nhất có thể giới hạn throughput toàn bộ.
- **Buffering:** có thể làm latency cao dù tổng throughput chấp nhận được.
- **Memory:** pipe có bộ đệm hữu hạn nhưng mỗi chương trình có thể tự giữ nhiều dữ liệu.
- **Scheduling:** nhiều tiến trình hoạt động không đảm bảo thời gian giảm tuyến tính theo số chặng.
- **I/O và CPU:** các chặng có thể tranh cùng đĩa, mạng hoặc CPU, khiến song song không nhanh hơn.

Nếu nhiệm vụ là chạy **nhiều tác vụ độc lập** chứ không phải biến đổi một luồng dữ liệu, có thể cần job/background processes, worker pool hoặc công cụ parallel execution thay vì thêm pipe giữa các lệnh không liên quan.

## 14. PowerShell: pipeline đối tượng không đồng nghĩa parallel execution

Bash và PowerShell cùng dùng dấu <code>|</code>, nhưng chúng không có cùng mô hình dữ liệu và mô hình thực thi.

Trong PowerShell, pipeline giữa các **cmdlet** thường truyền **đối tượng**. Nhiều cmdlet có các pha <code>Begin</code>, <code>Process</code>, <code>End</code>; một số xử lý đối tượng dần qua pipeline. Tuy nhiên, các script block/cmdlet trong một pipeline thông thường **không mặc nhiên chạy song song trên nhiều thread hay nhiều runspace**.

Ví dụ:

~~~powershell
1..3 |
    ForEach-Object {
        Start-Sleep -Milliseconds 400
        "So $_"
    } |
    ForEach-Object {
        "Nhan: $_"
    }
~~~

Ở đây, dữ liệu có thể được chuyển theo từng đối tượng qua các chặng; nhưng việc xuất hiện hai <code>ForEach-Object</code> **không tự tạo hai worker thread chạy đồng thời**. Các thao tác <code>Process</code> của các cmdlet trong một PowerShell pipeline thông thường được phối hợp theo cơ chế xử lý pipeline của PowerShell, không phải một “process riêng cho mỗi chặng cmdlet” như hình dung từ Bash.

### 14.1. Thí nghiệm quan sát streaming đối tượng

~~~powershell
$clock = [System.Diagnostics.Stopwatch]::StartNew()

1..3 |
    ForEach-Object {
        Start-Sleep -Milliseconds 400
        $_
    } |
    ForEach-Object {
        "Nhan $_ tai $($clock.ElapsedMilliseconds) ms"
    }

$clock.Stop()
~~~

Bạn có thể quan sát các thời điểm nhận đối tượng tăng dần khoảng 400 ms trong điều kiện ổn định. Điều này minh họa **streaming từng đối tượng**, không chứng minh ba lần xử lý diễn ra cùng lúc.

### 14.2. Cmdlet có thể phải buffer toàn bộ dữ liệu

~~~powershell
3, 1, 2 | Sort-Object | ForEach-Object {
    "Nhan $_"
}
~~~

<code>Sort-Object</code> thường phải thu thập dữ liệu trước khi phát ra kết quả đã sắp xếp. Dù chặng sau đã nằm trong pipeline, nó không nhất thiết nhận kết quả khi chặng trước chưa hoàn tất.

Các cmdlet tổng hợp, sắp xếp hoặc định dạng cũng có thể có buffering theo cách riêng. Vì vậy, tính “dữ liệu đến từng phần” phải xét từng loại cmdlet và lệnh native được ghép vào pipeline.

### 14.3. PowerShell gọi chương trình native

Nếu pipeline PowerShell chứa các chương trình native, hệ điều hành có thể chạy những tiến trình native có thời gian sống chồng lấp. Nhưng cách PowerShell truyền dữ liệu giữa native và cmdlet, encoding, stdout/stderr và cách các phiên bản xử lý stream có thể khác Bash.

Đừng giả định một pipeline PowerShell có chính xác những pipe byte, mã thoát và subprocess cho **mọi** chặng giống Bash. Khi việc truyền byte nguyên vẹn hoặc thời điểm flush là yêu cầu quan trọng, hãy thử trên đúng phiên bản PowerShell, nền tảng và công cụ đích.

## 15. PowerShell chạy song song thực sự cần cơ chế rõ ràng

Từ PowerShell 7, <code>ForEach-Object -Parallel</code> cho phép xử lý **các phần tử đầu vào** bằng các runspace song song theo chính sách giới hạn concurrency.

~~~powershell
1..4 | ForEach-Object -Parallel {
    Start-Sleep -Milliseconds 400
    "Hoan thanh $_"
} -ThrottleLimit 4
~~~

Điều này khác pipeline đối tượng thông thường ở mục trước:

- <code>ForEach-Object -Parallel</code> chủ động cho phép xử lý **nhiều phần tử** đồng thời.
- Mức đồng thời bị giới hạn bởi <code>-ThrottleLimit</code>, tài nguyên và scheduler.
- **Thứ tự kết quả không được đảm bảo** giống thứ tự đầu vào.
- Việc dùng biến từ runspace cha, trạng thái dùng chung và exception có những quy tắc riêng; cần thiết kế như một tác vụ concurrent thật sự.
- Windows PowerShell 5.1 không có tham số <code>-Parallel</code> của <code>ForEach-Object</code> như PowerShell 7.

Các cơ chế khác như PowerShell jobs, thread jobs hoặc tiến trình nền phục vụ mục đích khác nhau. Không nên thêm <code>-Parallel</code> chỉ vì muốn “pipeline nhanh hơn”: tác vụ nhỏ có thể tốn overhead và kết quả có thể bị đổi thứ tự.

### 15.1. Bảng đối chiếu Bash và PowerShell

| Câu hỏi | Bash pipeline thông thường | PowerShell pipeline thông thường |
| --- | --- | --- |
| Dữ liệu truyền chủ yếu | Byte từ stdout sang stdin | Đối tượng giữa cmdlet; văn bản/byte ở ranh giới native tùy phiên bản |
| Các chặng đều là tiến trình hệ điều hành? | Thường được chạy trong các tiến trình/subshell riêng; có ngoại lệ | **Không** đối với nhiều chặng cmdlet |
| Có thể xử lý đầu vào dần? | Có, tùy chương trình và buffering | Có, tùy cmdlet và chặng có buffer hay không |
| Mặc nhiên song song nhiều lõi? | Không đảm bảo | Không đảm bảo |
| Trạng thái riêng từng chặng | <code>PIPESTATUS</code> trong Bash | Không có một mảng tương đương trực tiếp cho mọi cmdlet/native stage |
| Tự yêu cầu nhiều việc độc lập chạy song song | Background jobs, processes hoặc công cụ điều phối riêng | Jobs, thread jobs, <code>ForEach-Object -Parallel</code> trong phiên bản phù hợp |

## 16. Thiết kế pipeline Bash đáng tin cậy trong automation

Giả sử bạn có file log và muốn tìm các dòng chứa một chuỗi cố định rồi thống kê:

~~~bash
#!/usr/bin/env bash

input='./app.log'
needle='ERROR'
output='./error-summary.txt'

if [[ ! -r "$input" ]]; then
  printf 'Khong doc duoc input: %s\n' "$input" >&2
  exit 2
fi

set -o pipefail

if grep -F -- "$needle" "$input" | sort | uniq -c > "$output"; then
  printf 'Da ghi ket qua: %s\n' "$output"
else
  rc=$?
  printf 'Pipeline that bai voi exit=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Ví dụ dành cho hệ Unix có <code>grep</code>, <code>sort</code>, <code>uniq</code>; giả định đường dẫn đầu vào và thư mục đầu ra phù hợp.

Những điểm cần hiểu:

1. <code>grep</code> đọc input và tạo dòng khớp.
2. <code>sort</code> có thể cần thu gom dữ liệu trước khi xuất thứ tự.
3. <code>uniq -c</code> đếm các dòng giống nhau liên tiếp ở luồng đã sắp xếp.
4. Shell kết nối stdout giữa các chặng, rồi redirect stdout chặng cuối vào file.
5. <code>pipefail</code> giúp lỗi của chặng trước không bị ẩn bởi chặng cuối trả 0.
6. Các đường dẫn và giá trị biến được quote để bảo toàn ranh giới đối số.
7. Trạng thái được lưu ngay trong nhánh <code>else</code> khi pipeline thất bại.

**Chú ý nghiệp vụ:** <code>grep</code> trả 1 khi **không có dòng khớp**, và <code>pipefail</code> sẽ coi pipeline ở đây là khác 0 dù không có lỗi hệ thống. Nếu “không tìm thấy ERROR” là kết quả **bình thường**, script cần thiết kế cách phân biệt trường hợp đó với lỗi đọc file, thay vì tự động coi mọi mã khác 0 là hỏng hoặc bỏ qua hết lỗi.

Với job lớn, cần thêm xử lý file đích ghi dở nếu pipeline lỗi: chẳng hạn ghi vào một file tạm được quản lý rồi chỉ thay file đích khi toàn bộ pipeline thành công. Điều đó thuộc thiết kế tính nhất quán dữ liệu, không tự được đảm bảo bởi dấu pipe.

## 17. Quy trình chẩn đoán một pipeline chậm, bị chặn hoặc báo kết quả sai

1. **Xác định shell và phiên bản:** Bash, PowerShell, hay shell khác?
2. **Tách cú pháp điều khiển:** phần nào là pipeline, phần nào là <code>;</code>, <code>&amp;&amp;</code>, <code>||</code>, <code>&amp;</code>?
3. **Xác định stdin/stdout/stderr từng chặng:** chặng nào sản xuất, biến đổi và nhận dữ liệu?
4. **Quan sát thời điểm bắt đầu/kết thúc:** thêm log ngắn vào stderr để không trộn dữ liệu stdout.
5. **Kiểm tra buffering:** chặng nào có cần toàn bộ đầu vào hoặc chưa flush dữ liệu?
6. **Kiểm tra backpressure:** consumer chậm hoặc không đọc stdin có thể làm producer bị chặn.
7. **Kiểm tra EOF:** có tiến trình nào giữ đầu ghi không, hoặc producer chưa kết thúc?
8. **Kiểm tra SIGPIPE:** consumer có chủ ý dừng sớm như <code>head</code> không?
9. **Kiểm tra trạng thái:** Bash lưu <code>PIPESTATUS</code> ngay; cân nhắc <code>pipefail</code>.
10. **Kiểm tra biến/scope:** Bash stage có đang ở subshell, PowerShell có dùng runspace song song không?
11. **Đo lại bằng dữ liệu kiểm thử:** so sánh ít dữ liệu, nhiều dữ liệu, output có newline và không có newline.
12. **Quan sát tài nguyên:** CPU, I/O, bộ nhớ và throughput, thay vì giả định mọi tình trạng “không có output” là treo.

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Consumer chỉ in kết quả rất muộn | Chặng trung gian buffer hoặc cần EOF | Kiểm tra thuật toán, flush, chế độ line-buffered |
| Producer ngừng tiến triển khi consumer chậm | Pipe buffer đầy, backpressure | Tối ưu consumer, giới hạn dữ liệu, kiểm tra I/O |
| Pipeline trả 0 dù chặng đầu lỗi | Bash mặc định lấy trạng thái chặng cuối | Dùng <code>PIPESTATUS</code>, <code>pipefail</code> |
| Có <code>head</code> thì pipefail báo lỗi | Chặng trước gặp SIGPIPE khi đầu đọc đóng sớm | Xem đây có phải kết thúc sớm chủ đích không |
| Biến cập nhật trong vòng while không còn sau pipe | Chặng pipeline chạy trong subshell Bash | Dùng input redirection hoặc cấu trúc khác |
| Dấu pipe trong PowerShell không tăng tốc song song | Pipeline cmdlet thường không tự tạo worker riêng | Dùng cơ chế concurrency rõ nếu thực sự cần |
| Output trong PowerShell bị đổi thứ tự | Có thể dùng <code>-Parallel</code> hoặc jobs | Thiết kế xử lý thứ tự nếu có yêu cầu |
| Có output trên stderr nhưng không tới consumer | Pipe chỉ nối stdout theo mặc định | Dùng redirect rõ ràng nếu muốn nhập stderr vào xử lý |

## 18. Thực hành có đáp án định hướng

### Bài 1. Dự đoán thời gian pipeline và ghép lệnh

Trong Bash:

~~~bash
(
  SECONDS=0

  producer() {
    printf 'A\n'
    sleep 1
    printf 'B\n'
    sleep 1
  }

  consumer() {
    while IFS= read -r line; do
      printf 'Nhan: %s\n' "$line"
      sleep 1
    done
  }

  producer | consumer
  printf 'Pipeline mat khoang %s giay\n' "$SECONDS"
)
~~~

**Câu hỏi:** vì sao thời gian thường gần hai giây, không phải bốn giây? Nếu producer viết toàn bộ dữ liệu ra file rồi mới chạy consumer từ file đó, thời gian có thể khác như thế nào?

**Gợi ý đáp án:** khi nối bằng pipe, các khoảng đợi/xử lý của hai chặng chồng lấp; nếu tách thành hai công việc tuần tự, thời gian sẽ xấp xỉ tổng thời gian từng công việc.

### Bài 2. Chứng minh chặng sau có thể nhận dữ liệu sớm

~~~bash
producer() {
  printf 'first\n'
  sleep 2
  printf 'second\n'
}

producer | while IFS= read -r line; do
  printf 'Da nhan: %s\n' "$line"
done
~~~

**Câu hỏi:** dòng <code>first</code> có nhất thiết phải đợi producer kết thúc mới xuất hiện không?

**Đáp án:** không. Nếu các chặng đọc và flush dữ liệu theo cách phù hợp, consumer có thể nhận dòng đầu trước khi producer gửi dòng sau. Thời điểm cụ thể tùy scheduler và buffering.

### Bài 3. Quan sát PIPESTATUS

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'So chang: %s\n' "${#codes[@]}"
printf 'Trang thai: %s %s\n' "${codes[0]}" "${codes[1]}"
~~~

**Kỳ vọng:** có hai chặng với trạng thái 1 và 0. Giải thích vì sao nếu bạn chạy <code>echo</code> trước khi lưu <code>PIPESTATUS</code>, thông tin có thể thay đổi.

### Bài 4. Kiểm tra pipefail

~~~bash
(
  false | true
  printf 'Khong pipefail: %s\n' "$?"

  set -o pipefail
  false | true
  printf 'Co pipefail: %s\n' "$?"
)
~~~

**Kỳ vọng:** theo Bash thông thường, kết quả lần lượt là 0 và 1. Giải thích quy tắc chọn trạng thái của pipeline mặc định và khi bật <code>pipefail</code>.

### Bài 5. Giải thích SIGPIPE khi consumer kết thúc sớm

~~~bash
(
  set -o pipefail
  yes | head -n 3
  rc=$?
  printf 'Status: %s\n' "$rc"
)
~~~

**Câu hỏi:** vì sao ba dòng đã được in đúng mà pipeline vẫn có thể trả mã khác 0? Có thể kết luận lỗi dữ liệu không?

**Đáp án:** chặng trước có thể gặp SIGPIPE khi <code>head</code> dừng đọc. Cần phân biệt lỗi đầu ra không hợp lệ với kết thúc sớm có chủ đích; không kết luận chỉ dựa trên mã khác 0.

### Bài 6. Biến trong pipeline có được cập nhật ở shell cha?

~~~bash
count=0

printf 'a\nb\n' | while IFS= read -r line; do
  count=$((count + 1))
done

printf 'Count=%s\n' "$count"
~~~

**Câu hỏi:** vì sao kết quả có thể là 0? Trường hợp nào của Bash có thể làm kết quả khác? Nếu cần cập nhật biến shell hiện tại khi đọc file, nên thay đổi cấu trúc thế nào?

**Gợi ý:** chặng <code>while</code> thông thường chạy ở subshell; <code>lastpipe</code> là ngoại lệ có điều kiện. Đọc từ file bằng input redirection giúp tránh tạo pipeline cho chính vòng lặp.

### Bài 7. PowerShell streaming có bằng parallelism?

~~~powershell
$clock = [System.Diagnostics.Stopwatch]::StartNew()

1..3 |
    ForEach-Object {
        Start-Sleep -Milliseconds 300
        $_
    } |
    ForEach-Object {
        "Nhan $_ tai $($clock.ElapsedMilliseconds) ms"
    }

$clock.Stop()
~~~

**Câu hỏi:** kết quả xuất hiện dần có chứng minh ba phần tử chạy đồng thời trên ba thread không?

**Đáp án:** không. Pipeline cmdlet có thể stream đối tượng trong luồng xử lý thông thường. Muốn xử lý nhiều item song song, cần cơ chế riêng như <code>ForEach-Object -Parallel</code> trên PowerShell 7, và phải chấp nhận các quy tắc về tài nguyên và thứ tự kết quả.

### Bài 8. Thiết kế một pipeline có kiểm soát lỗi

Yêu cầu viết script Bash đọc log, lọc các dòng khớp, sắp xếp và ghi kết quả. Script phải:

- Quote đường dẫn input/output và chuỗi mẫu.
- Phát hiện lỗi đọc file đầu vào.
- Không che mất lỗi của chặng trước trong pipeline.
- Phân biệt trường hợp không có dòng khớp với lỗi chương trình khi nghiệp vụ yêu cầu.
- Không ghi nhầm nội dung chẩn đoán stderr vào dữ liệu stdout.
- Có thể giải thích khi nào dữ liệu xuất hiện ở chặng sau và vì sao một chặng <code>sort</code> có thể trì hoãn output.

**Gợi ý:** bắt đầu từ cấu trúc ở mục 16; kiểm tra cả trường hợp file rỗng, file không tồn tại, dòng không khớp và đường dẫn chứa khoảng trắng.

## 19. Checklist khi dùng nhiều chặng trong script

1. **Mục tiêu là luồng dữ liệu hay nhiều việc độc lập?** Pipeline phù hợp khi chặng sau nhận output chặng trước.
2. **Bạn đang ở Bash hay PowerShell?** Cùng dấu pipe nhưng mô hình dữ liệu và thực thi khác nhau.
3. **Đầu ra có streaming thật không?** Kiểm tra chương trình cần đọc hết input hoặc buffering stdout.
4. **Consumer có đọc đủ nhanh không?** Pipe buffer hữu hạn có thể gây backpressure.
5. **Có ai đóng đầu đọc sớm không?** Nhận diện SIGPIPE và trạng thái producer.
6. **Có tiến trình giữ đầu ghi khiến không nhận EOF không?** Kiểm tra vòng đời file descriptor khi pipeline treo.
7. **Có trộn stdout và stderr không?** Chỉ redirect khi chủ động cần xử lý cả hai luồng.
8. **Mã thoát phản ánh toàn pipeline chưa?** Dùng <code>PIPESTATUS</code> hoặc <code>pipefail</code> theo yêu cầu.
9. **Có phụ thuộc biến ở shell cha không?** Chặng Bash pipeline thường ở môi trường riêng.
10. **Có cần giữ thứ tự bản ghi không?** Xét nhiều producer, jobs hoặc PowerShell parallel.
11. **Có thực sự nhanh hơn không?** Đo throughput, latency, CPU, I/O và memory.
12. **Đã kiểm tra lỗi ở dữ liệu thật chưa?** Thử đầu vào rỗng, không khớp, ngắt sớm, chặng thất bại và dữ liệu lớn.

---

**Ghi nhớ:** Một pipeline Bash gồm nhiều chặng có thể **chạy chồng lấp theo thời gian** vì chúng được kết nối bằng pipe và thường tồn tại như những môi trường thực thi/tiến trình riêng. Nhưng điều đó không đảm bảo mỗi chặng xử lý song song trên một lõi CPU riêng hoặc luôn xuất kết quả ngay; buffering, EOF và backpressure có thể quyết định nhịp dữ liệu. Khi tự động hóa, hãy phân biệt pipeline với ghép lệnh tuần tự, theo dõi trạng thái từng chặng bằng <code>PIPESTATUS</code>/<code>pipefail</code>, và nhớ rằng pipeline cmdlet PowerShell có thể stream đối tượng **mà không tự động tạo các worker chạy song song**.
