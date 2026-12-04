# Process substitution và giới hạn tính tương thích

Giả sử bạn muốn so sánh **hai danh sách sau khi sắp xếp**, nhưng lệnh `diff` thường nhận **tên tệp hoặc đường dẫn** chứ không nhận hai luồng stdin độc lập. Trong Bash, bạn có thể viết:

~~~bash
diff -u <(sort first.txt) <(sort second.txt)
~~~

Hai biểu thức `<(...)` khiến Bash chạy các lệnh `sort` và cung cấp **đường dẫn đại diện cho đầu ra của chúng** để `diff` đọc như hai đầu vào dạng tệp. Cơ chế này gọi là **process substitution** (*thay thế tiến trình*).

Nó rất hữu ích khi làm việc với luồng vào/ra, công cụ CLI, pipeline và tự động hóa. Tuy nhiên, process substitution **không thuộc chuẩn POSIX `sh`**, phụ thuộc khả năng hỗ trợ file descriptor hoặc named pipe của hệ thống, không bảo đảm đối tượng được cung cấp là **regular file**, và **không tự truyền mã thoát của tiến trình phụ** thành mã thoát của lệnh chính.

Bài học thuộc chương **Mở rộng biểu thức** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Trọng tâm là hiểu cách Bash tạo luồng tạm, dùng đúng `<(...)` và `>(...)`, kiểm soát lỗi và chọn phương án tương thích khi chạy trên shell khác, kể cả PowerShell.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích process substitution là gì, khác với **command substitution** `$(...)` và pipeline `|` như thế nào.
- Dùng `<(list)` để đưa **đầu ra** một lệnh vào chương trình yêu cầu đường dẫn tệp để đọc.
- Dùng `>(list)` để đưa **đầu vào** cho một tiến trình xử lý dữ liệu mà chương trình chính ghi ra.
- Mô tả đường dẫn như `/dev/fd/63` hoặc một FIFO tạm và vì sao chúng không phải tệp thông thường.
- Sử dụng kết hợp với `diff`, `comm`, `tee` và vòng lặp `while read` của Bash.
- Nhận ra giới hạn về **tốc độ tiêu thụ luồng, vòng đời tiến trình, quyền truy cập, mã thoát và phát hiện lỗi**.
- Phân biệt Bash, POSIX `sh`, Zsh/Ksh, PowerShell, WSL và các chương trình Windows native.
- Chọn phương án khác như **pipeline, stdin, tệp tạm hoặc API truyền dữ liệu** khi process substitution không phù hợp.

## 2. Định nghĩa và mô hình tư duy

**Process substitution** là một phép **mở rộng của shell**. Bash khởi chạy một danh sách lệnh trong một ngữ cảnh thực thi bất đồng bộ và thay **cú pháp process substitution** bằng **một tên đường dẫn** mà chương trình khác có thể mở để kết nối với luồng của danh sách lệnh đó.

Hai dạng:

~~~bash
<(list)
>(list)
~~~

Trong đó `list` có thể là một lệnh hoặc một nhóm lệnh shell hợp lệ.

| Dạng | Dữ liệu chảy theo hướng nào? | Công dụng |
| --- | --- | --- |
| `<(producer)` | `producer` → đường dẫn giả → **chương trình đọc** | Cấp đầu ra của lệnh như một đầu vào tệp |
| `>(consumer)` | **chương trình ghi** → đường dẫn giả → `consumer` | Gửi dữ liệu ghi vào một lệnh nhận stdin |

Ví dụ thứ nhất:

~~~bash
cat <(printf '%s\n' alpha beta)
~~~

`printf` sinh hai dòng; Bash tạo một pathname đại diện cho luồng đó; `cat` mở pathname để **đọc**. Đầu ra là:

~~~text
alpha
beta
~~~

Ví dụ thứ hai:

~~~bash
printf '%s\n' alpha beta > >(cat)
~~~

Phần `>(cat)` là **đích cho redirection**. `cat` nhận dữ liệu trên stdin, còn `printf` được chuyển stdout đến nơi cung cấp cho `cat`. Ở đây dòng `> >(cat)` có hai thành phần riêng: dấu `>` đầu là **toán tử chuyển hướng stdout**, còn `>(cat)` là **process substitution** tạo đích có thể ghi.

### Sơ đồ dòng dữ liệu

~~~mermaid
flowchart LR
    subgraph R["Đầu vào bằng <(...)"]
      P["sort input.txt"] -->|stdout| K["pipe / fd / FIFO"]
      K -->|đọc| D["diff hoặc cat"]
    end
    subgraph W["Đầu ra bằng >(...)"]
      T["tee hoặc chương trình ghi"] -->|ghi| F["pipe / fd / FIFO"]
      F -->|stdin| C["gzip / wc / cat"]
    end
~~~

**Điều quan trọng nhất:** Bash cung cấp **một đường dẫn sử dụng để mở luồng**, chứ không nhất thiết tạo một tệp chứa đầy đủ dữ liệu trên đĩa.

## 3. Điều gì xảy ra khi Bash xử lý `<(...)`?

Xét:

~~~bash
diff -u <(printf '%s\n' apple banana) <(printf '%s\n' apple cherry)
~~~

Có thể hình dung các bước:

1. Bash nhận diện hai biểu thức process substitution tại những vị trí hợp lệ trong cú pháp.
2. Bash sắp xếp cơ chế liên lạc qua pipe/file descriptor hoặc named pipe, tùy hệ điều hành và bản Bash.
3. Hai `printf` được thực hiện trong các môi trường thực thi độc lập tương ứng.
4. Mỗi biểu thức `<(...)` được thay bằng một tên đường dẫn mà `diff` có thể mở để đọc.
5. Lệnh `diff` được gọi với **hai đối số đường dẫn**, không phải với dữ liệu đã ghép vào command line.
6. Khi `diff` đọc từng đường dẫn, dữ liệu do hai `printf` sinh ra được cung cấp qua luồng.

Ví dụ, trên một số hệ Linux, Bash có thể dùng pathname tương tự:

~~~text
/dev/fd/63
/dev/fd/62
~~~

**Không phụ thuộc vào số 63/62**: chúng không cố định, có thể khác theo lần chạy, môi trường, bản Bash hoặc cơ chế thực thi. Một hệ khác có thể dùng FIFO trong thư mục tạm.

### Cơ chế ở mức thấp

- **Pipe** là kênh byte một chiều giữa các đầu ghi và đọc.
- **File descriptor (FD)** là số hiệu handle mà một tiến trình dùng để tham chiếu đến tài nguyên đã mở.
- **`/dev/fd/N`** trên hệ hỗ trợ có thể cho phép mở lại hoặc truy cập FD theo đường dẫn.
- **Named pipe (FIFO)** là đối tượng đặc biệt trong filesystem có thể được mở qua tên đường dẫn nhưng trao đổi dữ liệu như pipe.

Bash có thể dùng **FIFO hoặc đường dẫn FD** để triển khai process substitution. Hai cách khác nhau chi tiết nhưng có cùng mục đích: cung cấp một pathname nối đến luồng.

**Không suy rằng pathname là regular file.** Đối tượng được mở có thể không hỗ trợ truy cập ngẫu nhiên, `seek`, `mmap` hoặc việc mở lại nhiều lần như tệp trên đĩa.

## 4. `<(...)`: cấp hai luồng đầu vào cho lệnh chỉ nhận tên tệp

Ứng dụng kinh điển:

~~~bash
diff -u <(sort left.txt) <(sort right.txt)
~~~

Lệnh `sort` sắp xếp hai tệp riêng. Bash cấp kết quả qua hai đường dẫn được tạo động; `diff` mở hai đường dẫn đó và so sánh.

Tác dụng:

- Không cần tự đặt tên tệp trung gian.
- Không cần lưu toàn bộ kết quả thành hai tệp tạm thông thường.
- Dễ biểu diễn một phép chuyển đổi dữ liệu **chỉ phục vụ một lần đọc**.
- Có thể dùng với các chương trình vốn được thiết kế nhận đường dẫn đầu vào.

### Ví dụ với dữ liệu tự tạo

~~~bash
diff -u \
  <(printf '%s\n' alpha beta) \
  <(printf '%s\n' alpha gamma)
~~~

Vì dòng `beta` khác `gamma`, `diff` sẽ in khác biệt và thường trả **exit status 1**. Đó là kết quả **có khác biệt**, không đồng nghĩa với việc công cụ `diff` bị lỗi hệ thống.

Các mã thoát thông dụng của GNU/BSD `diff`:

| Mã | Ý nghĩa |
| --- | --- |
| `0` | Hai đầu vào không khác |
| `1` | Hai đầu vào có khác biệt |
| `2` hoặc mã lớn hơn tùy triển khai | Có lỗi khi so sánh |

Một số ứng dụng `diff` có chi tiết mã thoát riêng; đối với script dựa trên mã thoát, đọc tài liệu phiên bản đang sử dụng.

### Cú pháp: không có dấu cách giữa `<` và `(`

Đúng:

~~~bash
cat <(printf '%s\n' hello)
~~~

Không phải cùng cú pháp:

~~~bash
# Sai ý định:
# cat < (printf '%s\n' hello)
~~~

Có dấu cách sau `<`, Bash có thể hiểu `<` là **toán tử redirection** và `(` bắt đầu cú pháp khác, dẫn đến lỗi parse. Process substitution là **một hình thức cú pháp gắn liền**: `<(list)` hoặc `>(list)`.

## 5. `>(...)`: cung cấp đích ghi cho một tiến trình xử lý

Nếu `<(...)` biến đầu ra của một chương trình thành nguồn đọc, `>(...)` biến stdin của một chương trình thành **đích ghi**.

Ví dụ:

~~~bash
printf '%s\n' alpha beta > >(wc -l)
~~~

`printf` gửi hai dòng vào đích `>(wc -l)`; `wc -l` đếm dòng và in kết quả. Một pathname có thể ghi được tạo ra, `wc` kết nối tới phía đọc và chờ dữ liệu.

### Vì sao có thêm ký tự `>` bên ngoài?

Trong:

~~~bash
printf '%s\n' hello > >(cat)
~~~

ký tự `>` thứ nhất là **redirection stdout** của lệnh `printf`. Biểu thức `>(cat)` **tạo tên đích** và tiến trình đọc nó. Nếu chỉ đưa `>(cat)` làm một đối số cho `printf` trong lệnh:

~~~bash
printf '%s\n' >(cat)
~~~

thì `printf` có thể chỉ **in ra đường dẫn thay thế**, thay vì ghi dữ liệu qua pathname đó. Hai dạng có ý nghĩa khác nhau.

### Gửi một luồng cho nhiều nhánh

Lệnh `tee` nhận một luồng stdin, ghi dữ liệu tới stdout và các pathname đối số. Kết hợp với process substitution:

~~~bash
printf '%s\n' one two three |
  tee >(wc -l > count.txt) >(grep 'two' > matched.txt) > /dev/null
~~~

Ý tưởng:

- Nhánh thứ nhất `wc -l` đếm số dòng.
- Nhánh thứ hai `grep` lọc dòng chứa `two`.
- `tee` phân phối cùng một dòng dữ liệu tới cả hai nhánh.
- Stdout chính của `tee` được chuyển đến `/dev/null` trong ví dụ.

**Cảnh báo về đồng bộ:** Hai tiến trình trong `>(...)` có thể tiếp tục xử lý sau khi lệnh `tee` chính kết thúc. Đừng mặc định ngay sau dòng lệnh, `count.txt` và `matched.txt` đã hoàn tất ghi. Nếu kết quả đầu ra là phần bắt buộc của một tác vụ cần kiểm tra thành công, nên dùng cơ chế đồng bộ tiến trình rõ ràng, tệp trung gian hoặc kiến trúc dễ kiểm soát trạng thái hơn.

## 6. Process substitution không phải command substitution

Hai cú pháp nhìn tương tự nhưng **cơ chế rất khác nhau**:

~~~bash
result=$(printf '%s\n' alpha beta)
cat <(printf '%s\n' alpha beta)
~~~

### Command substitution: `$(command)`

`$(...)` chạy lệnh rồi thay biểu thức bằng **dữ liệu stdout của lệnh** (theo quy tắc của Bash). Với Bash:

- Những ký tự newline **ở cuối** output của command substitution bị loại bỏ.
- Nếu mở rộng không có nháy kép, nội dung có thể chịu **word splitting** và globbing.
- Dữ liệu được đưa vào một giá trị văn bản trong ngữ cảnh lệnh/biến, không phải một pathname tới luồng.
- Rất nhiều output có thể tạo chi phí về bộ nhớ và thao tác chuỗi.

Ví dụ:

~~~bash
value=$(printf 'alpha\nbeta\n\n')
printf '<%s>\n' "$value"
~~~

Biến `value` chứa `alpha`, newline, `beta`; các newline kết thúc output đã bị loại.

### Process substitution: `<(command)`

`<(...)` tạo **pathname cho dòng dữ liệu**, không thay thành nội dung đầy đủ:

~~~bash
cat <(printf 'alpha\nbeta\n\n')
~~~

`cat` đọc ba dòng, gồm cả các newline cuối được producer gửi. Dữ liệu đi qua pipe/FD/FIFO chứ không bị chuyển thành chuỗi kết quả lệnh theo cơ chế `$(...)`.

| Câu hỏi | `$(command)` | `<(command)` |
| --- | --- | --- |
| Kết quả mở rộng là gì? | Văn bản stdout | Đường dẫn đại diện luồng đọc |
| Newline cuối output | Bị loại trong command substitution Bash | Có thể được đọc như dữ liệu bình thường |
| Dùng với `diff file1 file2`? | Không phải cách cấp pathname đúng | Phù hợp khi lệnh đọc từ pathname |
| Có nhất thiết gom output làm chuỗi? | Có ở mức ngữ nghĩa command substitution | Không, dữ liệu có thể được stream |
| Mã thoát producer | Có thể theo dõi ở những ngữ cảnh nhất định, ví dụ phép gán riêng | Không tự thành mã thoát của consumer |

**Không nhầm** `<(...)` với phép so sánh số “nhỏ hơn”, cũng không nhầm `>(...)` với redirection `> file`, dù hai cơ chế thường phối hợp.

## 7. So với pipeline `|` và redirection

Pipeline:

~~~bash
printf '%s\n' alpha beta | sort
~~~

chuyển stdout của lệnh trước vào stdin của lệnh sau. Rất phù hợp khi **consumer chỉ cần một stdin**.

Nhưng lệnh như `diff` thường muốn **hai nguồn độc lập**:

~~~bash
diff -u <(sort a.txt) <(sort b.txt)
~~~

Process substitution là giải pháp khi lệnh cần **nhiều đối số dạng pathname**, thay vì chỉ một stdin.

| Nhu cầu | Kỹ thuật nên cân nhắc |
| --- | --- |
| Một nguồn truyền vào stdin | `producer \| consumer` |
| Lấy stdout lệnh thành chuỗi nhỏ | `value=$(producer)` |
| Hai nguồn động cho chương trình cần đường dẫn đọc | `consumer <(producer1) <(producer2)` |
| Chương trình cần pathname ghi, dữ liệu đưa cho một tiến trình khác | `program >(consumer)` nếu chương trình thực sự mở pathname để ghi |
| Dữ liệu cần giữ lâu, đọc lại nhiều lần hoặc seek | Tệp thông thường |
| Muốn biết rõ exit status của **mọi** thành phần | Pipeline với `pipefail` nếu phù hợp, hoặc tổ chức bước/tệp/tiến trình có kiểm tra riêng |

### Cẩn thận với `< <(...)`

Bash có thể kết hợp redirection `<` và process substitution `<(...)`:

~~~bash
while IFS= read -r line; do
  printf 'Line: <%s>\n' "$line"
done < <(printf '%s\n' alpha beta)
~~~

Đây là hai token riêng:

- `<` thứ nhất: **redirect stdin** của vòng lặp.
- `<(...)` thứ hai: tạo **pathname để đọc**.

Khoảng trắng giữa chúng là có chủ đích. Cú pháp `done < <(...)` không giống `done <<(...)` của here-document/here-string.

## 8. Process substitution và vòng lặp `while read`

Một trường hợp thực tế là đọc danh sách do chương trình khác tạo ra mà vẫn cần biến đếm thay đổi trong **shell hiện tại**.

Với pipeline thông thường:

~~~bash
count=0

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    ((count += 1))
  done

printf 'count=%s\n' "$count"
~~~

Trong nhiều cấu hình Bash, vòng `while` phía sau pipe chạy trong **subshell**, nên giá trị `count` ở Bash cha vẫn là `0`. Có ngoại lệ liên quan tùy chọn `lastpipe` và job control, vì vậy không nên diễn đạt “pipeline luôn tạo subshell ở mọi vị trí”.

Dùng process substitution:

~~~bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf '%s\n' alpha beta)

printf 'count=%s\n' "$count"
~~~

Thông thường `count=2` vì vòng `while` chạy trong ngữ cảnh shell hiện tại, còn `printf` tạo dữ liệu cho process substitution.

Điểm tinh tế: **vòng lặp và producer vẫn là hai thành phần riêng**. Nếu lệnh producer thất bại, trạng thái của vòng `while` không tự cho biết đầy đủ lỗi đó.

### Đọc tên file an toàn khi có dấu cách/newline

Với các bản Bash hỗ trợ `read -d ''` và GNU/BSD `find` có `-print0`, bạn có thể truyền tên file phân tách bằng byte NUL:

~~~bash
count=0

while IFS= read -r -d '' path; do
  ((count += 1))
  printf 'File %d: %q\n' "$count" "$path"
done < <(find . -type f -print0)
~~~

Vì tên file Unix có thể chứa dấu cách và ký tự newline, định dạng `-print0` phù hợp hơn đọc mỗi dòng khi dữ liệu là **tên tệp bất kỳ**. `printf '%q'` là định dạng riêng của Bash hữu ích để in dạng có thể quan sát ký tự đặc biệt.

Tuy nhiên, thao tác này **không tự báo lỗi của `find`** cho shell cha. Nếu thành công của `find` là điều kiện bắt buộc, cần cách tổ chức khác để thu mã thoát của nó.

## 9. So sánh danh sách với `comm` và chú ý thứ tự sắp xếp

`comm` xử lý **hai danh sách đã được sắp xếp**. Kết hợp process substitution:

~~~bash
comm -12 \
  <(LC_ALL=C sort users-a.txt) \
  <(LC_ALL=C sort users-b.txt)
~~~

`comm -12` thường ẩn cột chỉ xuất hiện ở tệp thứ nhất và chỉ xuất hiện ở tệp thứ hai, còn lại các dòng **có trong cả hai**.

**Vì sao đặt `LC_ALL=C` cho cả hai lệnh?** `sort` và `comm` cần thống nhất thứ tự so sánh. Nếu hai phía dùng locale/collation khác nhau, kết quả có thể không đúng với giả định “đầu vào đã sort”.

Một số lưu ý:

- `comm` thường đòi đầu vào đã sort theo cùng thứ tự so sánh.
- Những dòng trùng lặp có thể ảnh hưởng kết quả; nếu bài toán muốn thao tác trên **tập hợp duy nhất**, có thể cần `sort -u`.
- Dữ liệu phân tách bằng newline không biểu diễn hoàn hảo tên tệp tùy ý có newline.
- Process substitution không xác nhận `sort` thành công. Nếu cần kiểm tra, hãy chạy các lệnh riêng với trạng thái rõ ràng.

## 10. Giới hạn quan trọng: mã thoát của tiến trình phụ

Đây là một trong những điểm dễ gây lỗi nhất.

~~~bash
diff -u <(sort left.txt) <(sort right.txt)
status=$?
printf 'diff status=%s\n' "$status"
~~~

Biến `status` ở đây phản ánh **lệnh `diff`**, không phải một tập mã thoát đáng tin cậy của **hai tiến trình `sort`**.

Giả sử `left.txt` không tồn tại. `sort` có thể in lỗi ra stderr và trả mã khác 0, trong khi `diff` vẫn có thể đọc một luồng trống hoặc phần dữ liệu còn lại và đưa ra một kết quả so sánh. Khi ấy, chỉ nhìn mã thoát của `diff` **không đủ** để xác nhận toàn bộ thao tác hợp lệ.

### `set -e` và `pipefail` không giải quyết hết

~~~bash
set -euo pipefail
diff -u <(sort left.txt) <(sort right.txt)
~~~

Cờ `pipefail` áp dụng cho **pipeline shell**, ví dụ `a | b | c`; các process substitution không tự là thành viên của pipeline theo cùng cơ chế tổng hợp mã thoát. `set -e` cũng không biến lỗi từ tiến trình process substitution thành một kết quả chắc chắn của lệnh tiêu thụ.

Vì vậy **không tuyên bố pipeline/so sánh đã thành công toàn bộ chỉ vì consumer trả 0**.

### Cách làm dễ kiểm tra hơn khi cần độ tin cậy

Nếu yêu cầu là “chỉ so sánh sau khi cả hai bước chuẩn bị thành công”, hãy tạo tệp trung gian:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

left=left.txt
right=right.txt

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$tmpdir"' EXIT

if ! LC_ALL=C sort "$left" > "$tmpdir/left.sorted"; then
  printf 'Không sắp xếp được %s\n' "$left" >&2
  exit 2
fi

if ! LC_ALL=C sort "$right" > "$tmpdir/right.sorted"; then
  printf 'Không sắp xếp được %s\n' "$right" >&2
  exit 2
fi

if diff -u "$tmpdir/left.sorted" "$tmpdir/right.sorted"; then
  printf 'Hai danh sách giống nhau\n'
else
  diff_status=$?
  if (( diff_status == 1 )); then
    printf 'Hai danh sách khác nhau\n'
    exit 1
  fi
  printf 'Lỗi khi so sánh: %s\n' "$diff_status" >&2
  exit "$diff_status"
fi
~~~

Bản này có nhiều dòng hơn nhưng **đọc/kiểm tra được mã thoát của từng bước**. Nó giả định `mktemp -d`, `sort` và `diff` có mặt trên hệ Unix-like đang dùng, và được chạy với đầu vào đáng tin cậy. `trap` dọn thư mục tạm đã được tạo cho tiến trình hiện tại; không sửa đường dẫn `tmpdir` sau đó.

### Nếu dữ liệu lớn?

Tệp tạm có chi phí I/O và dung lượng, nhưng thường là lựa chọn phù hợp khi cần:

- Kiểm tra kết quả chuẩn bị trước khi dùng.
- Có khả năng đọc lại hoặc truy cập ngẫu nhiên.
- Tái hiện lỗi bằng dữ liệu trung gian.
- Bảo đảm vòng đời tệp và dọn dẹp rõ ràng.

Nếu cần stream đồng thời và giám sát trạng thái producer, nên thiết kế quản lý tiến trình rõ ràng, dùng `wait` với PID phù hợp khi thực sự kiểm soát được PID hoặc xây dựng API/IPC khác. **Không tự cho rằng `$!` luôn mang đầy đủ PID của mọi process substitution trong lệnh phức tạp**; hành vi có các trường hợp đặc biệt và không phải một API tổng hợp trạng thái cho nhiều producer.

## 11. Giới hạn luồng: dữ liệu chưa chắc đã sẵn sàng cùng lúc

Một process substitution làm việc với **luồng**. Khi producer chưa ghi, consumer đọc có thể phải chờ. Khi consumer không đọc, producer ghi có thể bị chặn vì pipe đầy. Nếu một đầu thoát sớm, đầu kia có thể gặp EOF hoặc `SIGPIPE` tùy tình huống.

Điều đó dẫn tới các lưu ý:

- Process substitution **không bảo đảm thứ tự hoàn thành** giữa những tiến trình phụ độc lập.
- Không tự giả định `>(consumer)` đã xử lý xong toàn bộ dữ liệu ngay khi producer chính trả về.
- Một chương trình có thể mở pathname được cung cấp nhiều lần; FIFO/FD không cam kết hành vi như mở lại regular file.
- Consumer yêu cầu `seek`, biết kích thước file trước, `mmap` hoặc kiểm tra kiểu regular file có thể **không hỗ trợ** pathname process substitution.
- Lệnh có thể bị treo nếu các đầu đọc/ghi không được mở đúng cách hoặc consumer không đọc dữ liệu theo giao thức mong đợi.

### Khi nào nên dùng tệp thật?

Ví dụ một CLI muốn đường dẫn đầu vào nhưng sẽ đọc đi đọc lại, tính checksum riêng, truy cập ngẫu nhiên hoặc lưu lại tên tệp để dùng sau:

~~~bash
# Có thể không phù hợp nếu mytool cần regular file:
mytool --input <(generate-data)
~~~

Nếu `mytool` yêu cầu regular file, hãy tạo **tệp tạm có vòng đời được quản lý**, đợi producer hoàn thành rồi đưa tên tệp cho `mytool`. Process substitution chỉ cung cấp một **pathname có thể mở để giao tiếp**, không cam kết mọi thuộc tính của tệp trên đĩa.

## 12. Vòng đời của tên đường dẫn và file descriptor

Không nên lưu `/dev/fd/63` được tạo bởi một process substitution để dùng như một đường dẫn ổn định trong tương lai.

Ví dụ:

~~~bash
cat <(printf '%s\n' hello)
~~~

Đường dẫn thay thế được dùng trong **ngữ cảnh thực thi cụ thể**; các FD liên quan có thể bị đóng sau đó. Nếu in ra một pathname như `/dev/fd/63` rồi thử mở nó trong một lệnh khác, nó có thể không còn hợp lệ hoặc không trỏ đến luồng mong muốn.

Tương tự, không nên gửi một pathname process substitution cho dịch vụ chạy ở tiến trình khác **về sau**, cho chương trình chạy trong container/namespace khác, hoặc cho ứng dụng Windows native không thể truy cập descriptor/FIFO mà Bash đã tạo.

Khi cần chuyển dữ liệu qua các bước độc lập và có vòng đời dài hơn, hãy dùng tệp hoặc một giao thức truyền được thiết kế cho việc đó.

### Bất đồng bộ không đồng nghĩa thực thi song song bảo đảm

Bash sắp xếp process substitution để producer/consumer có thể chạy bất đồng bộ, nhưng:

- Hệ điều hành quyết định lịch chạy thực tế.
- Consumer có thể chờ producer và ngược lại.
- Các bước xử lý có thể phụ thuộc vào kích thước bộ đệm của pipe.
- Không có cam kết rằng hai tiến trình phụ sẽ luôn “hoàn thành cùng một lúc”.

Điều cần quan tâm trong automation không phải chỉ tốc độ, mà là **đủ dữ liệu, có xử lý hết, có báo lỗi và có dọn tài nguyên** hay chưa.

## 13. Quoting và ranh giới cú pháp

Các ví dụ đúng:

~~~bash
expected='hello world'
actual='hello  world'

diff -u \
  <(printf '%s\n' "$expected") \
  <(printf '%s\n' "$actual")
~~~

Dấu nháy ở **bên trong** process substitution bảo vệ giá trị biến; còn `<(...)` phải được Bash nhận diện theo cú pháp riêng.

### Không quote toàn bộ chuỗi cú pháp thành literal

~~~bash
# Chỉ in chuỗi literal, không tạo process substitution:
printf '%s\n' '<(printf hello)'
~~~

Dữ liệu sinh ra bởi một biến cũng không tự được Bash parse lại thành process substitution:

~~~bash
literal='<(printf hello)'

printf '<%s>\n' "$literal"
# <(printf hello)
~~~

Nếu bạn gán nội dung giống cú pháp shell vào biến rồi dùng `eval`, bạn đang yêu cầu Bash **thực thi dữ liệu như mã**. Đó là rủi ro command injection khi dữ liệu không đáng tin cậy; không dùng `eval` để “khôi phục” process substitution từ một chuỗi.

### Phân biệt với redirection và phép so sánh

~~~bash
# Process substitution cấp pathname để đọc:
cat <(printf 'one\n')

# Redirection lấy stdin từ một tệp:
cat < input.txt

# So sánh chuỗi trong [[ ... ]] theo cú pháp Bash:
[[ apple < banana ]]
~~~

Dấu `<` và `>` có nhiều vai trò tùy ngữ cảnh parser. Không tách ký tự `<` khỏi `(` trong `<(...)`.

## 14. Process substitution trong script: yêu cầu đúng shell

Process substitution **không được chuẩn hóa bởi POSIX `sh`**. Chẳng hạn:

~~~bash
#!/usr/bin/env bash

diff -u <(sort first.txt) <(sort second.txt)
~~~

Nếu một script dùng cú pháp trên, hãy chạy bằng Bash:

~~~bash
bash ./compare.sh
~~~

Hoặc, trên hệ hỗ trợ và khi tệp có quyền thực thi, chạy trực tiếp để shebang chọn interpreter:

~~~bash
./compare.sh
~~~

Không nên gọi:

~~~bash
# Có thể báo syntax error: sh thường không hỗ trợ <(...).
sh ./compare.sh
~~~

Khi gọi rõ `sh script.sh`, chương trình `sh` được dùng để diễn giải script, **không dựa vào shebang để đổi sang Bash**. Trên nhiều bản Linux, `/bin/sh` liên kết tới Dash hoặc một shell nhỏ khác không hỗ trợ process substitution.

### Bảng tương thích định hướng

| Môi trường | Có nên dùng process substitution Bash nguyên dạng? | Lưu ý |
| --- | --- | --- |
| **Bash trên Linux** | Thường có | Cần hỗ trợ pipe/FD/FIFO phù hợp; container tối giản có thể khác |
| **Bash trên macOS** | Thường có | Bash đi kèm có thể là phiên bản cũ, nhưng process substitution là tính năng lâu đời |
| **Bash trong WSL** | Thường có | Phụ thuộc môi trường Linux bên trong WSL và khả năng mở FD của chương trình nhận |
| **Bash trong Git Bash/MSYS2 trên Windows** | Cần kiểm chứng theo runtime và chương trình native | Đường dẫn FD/FIFO có thể không dùng được với ứng dụng Windows native |
| **POSIX `sh` / Dash** | **Không** dùng | Không thuộc cú pháp POSIX `sh`; sẽ có lỗi parse |
| **Zsh, Ksh** | Có cơ chế tương tự trong nhiều triển khai | Cú pháp/phạm vi hỗ trợ và trường hợp biên có thể khác |
| **PowerShell** | **Không** dùng cú pháp Bash `<(...)` / `>(...)` | Có pipeline đối tượng và các cơ chế truyền dữ liệu riêng |
| **`cmd.exe`** | **Không** dùng | Dùng cú pháp của Command Prompt hoặc tệp tạm |

Không nên kết luận “nếu chương trình là Bash thì process substitution luôn hoạt động trên mọi hệ”. Cơ chế này cần nền tảng hỗ trợ **named pipe hoặc đường dẫn FD** mà Bash có thể sử dụng. Với môi trường triển khai cụ thể, kiểm tra bằng một ví dụ nhỏ trước khi xây dựng script quan trọng.

### Không chỉ là cú pháp: chương trình nhận cũng phải hỗ trợ

Ngay cả khi Bash tạo pathname hợp lệ, **ứng dụng** được gọi có thể:

- Chỉ chấp nhận regular file.
- Đóng các file descriptor trước khi mở pathname.
- Di chuyển sang tiến trình khác/container khác.
- Từ chối pathname dạng `/dev/fd/N`.
- Mở file nhiều lần hoặc cần seek.

Khi đó, process substitution có thể thất bại vì **hợp đồng I/O của ứng dụng**, không phải do Bash không hỗ trợ cú pháp.

## 15. PowerShell: đạt cùng mục tiêu bằng kỹ thuật khác

PowerShell có **pipeline của đối tượng**, khác với pipeline byte của các công cụ native trên Unix. Thay vì viết `diff <(sort a) <(sort b)`, bạn có thể so sánh danh sách đã xử lý trong PowerShell:

~~~powershell
$left = Get-Content -LiteralPath './left.txt' | Sort-Object
$right = Get-Content -LiteralPath './right.txt' | Sort-Object

Compare-Object -ReferenceObject $left -DifferenceObject $right
~~~

`Compare-Object` so sánh các đối tượng/giá trị và hiển thị các mục khác biệt theo quy tắc PowerShell. Nó **không phải bản sao của GNU `diff -u`**: định dạng, ý nghĩa thứ tự dòng, xử lý giá trị trùng lặp và mã thoát khác nhau. Nếu cần bản patch text chuẩn unified diff, dùng công cụ chuyên dụng hoặc tệp trung gian.

Khi chương trình native chỉ cần **stdin**, có thể truyền qua pipeline:

~~~powershell
Get-Content -LiteralPath './data.txt' | Select-String 'error'
~~~

Đây là pipeline PowerShell; không cần phát minh cú pháp `<(...)`.

Khi chương trình yêu cầu **hai pathname**, cách dễ hiểu và tương thích hơn là tạo tệp trung gian với vòng đời quản lý rõ ràng, hoặc dùng API truyền luồng nếu chương trình hỗ trợ.

### Lưu ý về đường dẫn FD qua Windows

Trong WSL, một tiến trình Linux có thể sử dụng `/dev/fd/N` theo môi trường của nó; nhưng điều đó **không tự đảm bảo** một chương trình Windows native được gọi từ Bash qua lớp tương thích sẽ mở được pathname ấy. Với Git Bash/MSYS2, quy tắc ánh xạ đường dẫn và hỗ trợ FD là một phần của runtime. Khi tích hợp đa hệ, hãy kiểm tra **chương trình nhận thực sự** chứ không chỉ kiểm tra Bash có parse được `<(...)`.

## 16. Phương án thay thế tương thích hơn

### A. Pipeline nếu chỉ có một nguồn stdin

~~~bash
sort data.txt | uniq -c
~~~

Đây là cấu trúc phổ biến và không cần `<(...)`. Trong Bash, có thể bật `set -o pipefail` để mã thoát của pipeline phản ánh một số lỗi của các thành phần theo quy tắc Bash.

### B. Tệp tạm khi cần hai nguồn và kiểm tra lỗi

~~~bash
#!/usr/bin/env bash
set -euo pipefail

tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$tmpdir"' EXIT

LC_ALL=C sort first.txt > "$tmpdir/first.sorted"
LC_ALL=C sort second.txt > "$tmpdir/second.sorted"

diff -u "$tmpdir/first.sorted" "$tmpdir/second.sorted"
~~~

Mẫu trên không cần process substitution; bước `sort` lỗi sẽ làm script dừng theo `set -e` trong ngữ cảnh tuần tự này. Tuy nhiên mã `1` của `diff` có thể chỉ biểu thị **có khác biệt**. Nếu script cần phân loại riêng “khác dữ liệu” và “lỗi xử lý”, hãy dùng `if diff ...; then ... else status=$?; ...` như ở mục 10.

`mktemp -d` là tiện ích phổ biến trên Linux/macOS nhưng **không phải một phần cú pháp shell** và có thể cần điều chỉnh trên hệ khác. Trong script liên quan dữ liệu nhạy cảm, cân nhắc `umask 077` trước khi tạo tài nguyên và quản lý quyền của thư mục tạm.

### C. Ghi trực tiếp qua stdin nếu CLI hỗ trợ

~~~bash
generate-report | consumer
~~~

Đây là ví dụ khái niệm; `generate-report` và `consumer` chỉ là tên đại diện. Nếu CLI có chế độ đọc stdin, dùng nó thường đơn giản hơn cung cấp pathname giả.

### D. Giao thức/API/IPC cho dữ liệu liên tục

Khi chương trình cần nhiều kênh dữ liệu hai chiều, nhận nhiều thông điệp hoặc cập nhật trạng thái, hãy dùng API, socket, named pipe được quản lý rõ ràng hoặc một kiến trúc truyền dữ liệu có kiểm soát vòng đời. Process substitution không phải hệ thống giao tiếp có xác nhận và đồng bộ tổng quát.

## 17. Thực hành an toàn từng bước

Bài thực hành dùng **Bash** với các lệnh `printf`, `cat`, `diff` và `sort`. Không cần cài chương trình hay sửa `PATH`.

### Thực hành 1 — Quan sát nội dung thay vì pathname

~~~bash
cat <(printf '%s\n' red blue)
~~~

**Kỳ vọng:**

~~~text
red
blue
~~~

Tiếp theo:

~~~bash
printf 'pathname: <%s>\n' <(printf 'demo\n')
~~~

Bạn có thể thấy đường dẫn kiểu `/dev/fd/N` hoặc một tên FIFO; **không cần cố mở lại đường dẫn đó ở lệnh kế tiếp** vì vòng đời FD có thể đã hết.

### Thực hành 2 — So sánh hai luồng

~~~bash
diff -u \
  <(printf '%s\n' alpha beta) \
  <(printf '%s\n' alpha gamma)

code=$?
printf 'diff exit=%s\n' "$code"
~~~

**Kỳ vọng:** `diff` cho biết `beta` khác `gamma` và thường trả mã `1`. Mã này thể hiện **dữ liệu khác nhau**, không phải cú pháp process substitution sai.

### Thực hành 3 — Đếm dòng qua vòng lặp

~~~bash
count=0

while IFS= read -r line; do
  ((count += 1))
done < <(printf '%s\n' first second third)

printf 'count=%s\n' "$count"
~~~

**Kỳ vọng:** `count=3`. Đây là ví dụ cho thấy phần thân vòng `while` có thể cập nhật biến ở shell hiện tại khi stdin đến từ process substitution.

### Thực hành 4 — Gửi dữ liệu tới một tiến trình tiêu thụ

~~~bash
printf '%s\n' first second > >(wc -l)
~~~

**Kỳ vọng:** `wc` in số dòng là `2`. Nếu chạy script hoặc terminal tự động, lưu ý tiến trình xử lý phụ có thể không đồng bộ hoàn toàn với lúc lệnh chính kết thúc.

### Thực hành 5 — Kiểm tra tính tương thích

Lưu nội dung sau thành một Bash script thử nghiệm:

~~~bash
#!/usr/bin/env bash

cat <(printf 'hello\n')
~~~

Chạy bằng Bash:

~~~bash
bash ./demo.sh
~~~

Quan sát hành vi khác biệt nếu cố chạy bằng POSIX `sh`:

~~~bash
# Không chạy trong workflow production; đây chỉ là phép thử:
sh ./demo.sh
~~~

**Kỳ vọng:** Nhiều triển khai `sh` như Dash sẽ báo lỗi cú pháp vì không hỗ trợ `<(...)`. Không dùng thử nghiệm này để kết luận Bash hỏng; interpreter khác nhau xử lý các ngôn ngữ khác nhau.

### Thực hành 6 — Kiểm tra lỗi producer

~~~bash
diff -u \
  <(sort definitely-not-existing-a.txt) \
  <(sort definitely-not-existing-b.txt)

status=$?
printf 'consumer status=%s\n' "$status"
~~~

**Quan sát:** `sort` thường báo không tìm thấy tệp, nhưng `status` là trạng thái của `diff`. Kết quả có thể khiến bạn hiểu nhầm rằng “toàn bộ quy trình thành công hoặc chỉ khác dữ liệu”. **Không sử dụng dạng này để xác thực thành công của producer**; bài tập nhằm quan sát đúng giới hạn.

## 18. Những sai lầm phổ biến và cách xử lý

| Sai lầm / triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `sh script.sh` báo lỗi ở `<(...)` | `sh` không phải Bash và POSIX `sh` không hỗ trợ cú pháp này | Gọi bằng Bash đúng interpreter hoặc bỏ process substitution |
| `cat < (cmd)` bị lỗi parse | Có dấu cách giữa `<` và `(` | Viết `cat <(cmd)` |
| `printf '%s\n' >(cmd)` chỉ in pathname | Bạn truyền pathname làm **đối số** thay vì redirect stdout | Dùng `printf ... > >(cmd)` nếu muốn ghi vào consumer |
| `diff` có mã 0 trong khi `sort` báo lỗi | Exit status producer không tự lan sang consumer | Kiểm tra từng bước hoặc dùng tệp tạm |
| `set -o pipefail` không phát hiện lỗi trong `<(cmd)` | Process substitution không là thành viên pipeline tổng hợp trạng thái | Thiết kế kiểm soát lỗi riêng |
| Một công cụ không đọc được `/dev/fd/N` | Không hỗ trợ fd/FIFO, cần regular file hoặc bị đóng FD | Dùng tệp thật; kiểm tra runtime và chương trình nhận |
| Tệp do `>(cmd)` ghi chưa xong | Tiến trình phụ xử lý bất đồng bộ | Đồng bộ hóa hoặc dùng phương án tuần tự |
| Lưu pathname process substitution rồi mở sau | FD/pathname có vòng đời giới hạn | Không lưu lâu; dùng tệp hoặc giao thức riêng |
| Lệnh bị treo khi mở FIFO | Producer/consumer chờ nhau hoặc không tiêu thụ luồng | Kiểm tra hai phía, hợp đồng I/O và đóng FD |
| Gọi ứng dụng Windows native không mở được pathname | Đường dẫn/FD không qua được ranh giới runtime | Tệp tạm hoặc kênh native tương thích |
| Dùng `eval` để dựng `<(...)` từ chuỗi người dùng | Chuyển dữ liệu thành mã shell | Không dùng `eval`; biểu diễn đối số và luồng có cấu trúc |

## 19. Câu hỏi tự kiểm tra có đáp án

### Câu 1 — Kết quả của `<(...)` là dữ liệu hay pathname?

**Câu hỏi:** `diff <(sort a) <(sort b)` nhận nguyên chuỗi kết quả `sort` trong hai đối số hay nhận đường dẫn đến luồng?

**Đáp án:** Nhận **hai đối số pathname** mà Bash tạo ra để đại diện hai luồng đọc. `diff` mở pathname và đọc nội dung.

### Câu 2 — Tại sao `>(...)` không giống `>(file)`?

**Đáp án:** `>(consumer)` là **process substitution**, tạo đường dẫn ghi nối đến stdin của một tiến trình. `> file` là **toán tử redirect stdout** tới một pathname. Có thể kết hợp cả hai như `> >(consumer)`; vị trí của hai thành phần quyết định ý nghĩa.

### Câu 3 — Vì sao `$?` sau `diff` chưa đủ?

**Đáp án:** `$?` biểu thị trạng thái của **lệnh `diff` vừa thực hiện**. Các producer bên trong `<(...)` chạy riêng; lỗi của chúng không được tự động gom vào exit status của consumer. Muốn kiểm tra kết quả mọi bước, phải tổ chức kiểm soát mã thoát riêng.

### Câu 4 — Khi nào dùng `< <(...)`?

**Đáp án:** Khi cần chuyển stdout của một producer thành **stdin** cho một vòng lặp hoặc lệnh trong Bash:

~~~bash
while IFS= read -r line; do
  printf '<%s>\n' "$line"
done < <(printf '%s\n' one two)
~~~

Phần `<` là redirection, còn `<(...)` tạo pathname.

### Câu 5 — Process substitution có chạy trong Dash không?

**Đáp án:** Không; `<(...)` / `>(...)` không thuộc cú pháp POSIX `sh`, và Dash không hỗ trợ chúng. Dùng Bash đúng interpreter hoặc một phương án khác.

### Câu 6 — Vì sao `mytool --input <(generate-data)` có thể thất bại?

**Đáp án:** `mytool` có thể chỉ chấp nhận regular file, cần truy cập ngẫu nhiên, mở lại pathname, giữ pathname để sử dụng về sau, hoặc chạy trong namespace khác. Những khả năng này vượt quá hợp đồng của process substitution. Dùng tệp tạm có vòng đời rõ ràng khi cần.

### Câu 7 — Khi nào PowerShell phù hợp hơn với pipeline đối tượng?

**Đáp án:** Khi thao tác dữ liệu là các đối tượng/giá trị PowerShell và cmdlet nhận pipeline, có thể dùng `Get-Content`, `Sort-Object` và `Compare-Object` thay vì mô phỏng process substitution Bash. Nhưng khi yêu cầu **unified diff theo byte/dòng**, cần công cụ so sánh và hợp đồng đầu vào thích hợp.

## 20. Ghi nhớ

**Process substitution** trong Bash dùng `<(list)` để đưa **stdout của một lệnh** thành pathname có thể đọc, và `>(list)` để tạo pathname có thể ghi nối đến **stdin của một lệnh**. Đây là cơ chế giao tiếp qua pipe/file descriptor hoặc FIFO; nó **không biến luồng thành regular file** và **không phải command substitution** `$(...)`.

Sử dụng process substitution khi chương trình cần **pathname** cho luồng dữ liệu, ví dụ `diff <(sort a) <(sort b)`, hoặc khi muốn vòng `while` đọc producer qua `< <(...)`. Nhưng đừng bỏ qua các giới hạn: **vòng đời FD**, **đồng bộ**, **yêu cầu seek/regular file**, **mã thoát của producer**, **khả năng hỗ trợ của interpreter và runtime**.

Trong script cần tương thích POSIX `sh`, với chương trình Windows native, hoặc khi độ tin cậy đòi kiểm tra riêng từng bước, hãy ưu tiên **pipeline đơn giản, stdin, tệp tạm có dọn dẹp, hoặc API/IPC** phù hợp. Chọn giải pháp dựa trên hợp đồng I/O và mức độ cần kiểm tra kết quả, không chỉ dựa trên độ ngắn của câu lệnh.
