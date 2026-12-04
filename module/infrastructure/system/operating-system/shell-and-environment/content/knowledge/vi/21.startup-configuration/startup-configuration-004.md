# BASH_ENV trong phiên Bash không tương tác

## 1. Vì sao cùng một lệnh Bash có thể hoạt động khác nhau giữa terminal và CI?

Giả sử bạn đã khai báo một hàm tiện ích trong <code>~/.bashrc</code>:

~~~bash
say_hello() {
    printf 'Hello from Bash\n'
}
~~~

Khi mở terminal Bash tương tác, hàm có thể dùng được. Nhưng chạy:

~~~bash
bash -c 'say_hello'
~~~

bạn có thể nhận:

~~~text
bash: line 1: say_hello: command not found
~~~

Đó không nhất thiết là lỗi PATH hay lỗi tên hàm. **Một Bash không tương tác thông thường không tự đọc <code>~/.bashrc</code> theo cách của Bash tương tác.** Nó có quy tắc khởi động riêng; biến môi trường **<code>BASH_ENV</code>** có thể chỉ định file được Bash đọc và thực thi *trước khi* chạy script hoặc lệnh được giao.

Ví dụ khái niệm:

~~~bash
BASH_ENV='/absolute/path/to/noninteractive-init.bash' bash -c 'say_hello'
~~~

Nếu file đó định nghĩa <code>say_hello</code>, Bash con có thể sử dụng hàm ngay trong đoạn <code>-c</code> mà không cần sửa <code>~/.bashrc</code>.

Bài này thuộc chương **Cấu hình khởi động** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module giúp làm chủ môi trường dòng lệnh: shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, mã thoát, tiến trình và script; thực hành cấu hình PATH, tự động hóa Bash và phân biệt Bash với PowerShell. Trong bối cảnh đó, <code>BASH_ENV</code> là một điểm giao giữa **startup file**, **biến môi trường được kế thừa**, **phạm vi tiến trình** và **bảo mật script tự động hóa**.

**Mục tiêu học tập:**

1. Hiểu khi nào Bash đọc <code>BASH_ENV</code> và nó khác <code>~/.bashrc</code>, profile và <code>ENV</code> thế nào.
2. Biết khai báo/export <code>BASH_ENV</code> cho đúng process, chọn đường dẫn an toàn và kiểm tra nguồn cấu hình.
3. Phân biệt ảnh hưởng của <code>source</code> tới shell con với việc thay đổi environment của shell cha.
4. Tránh lỗi startup lặp lại ở nested Bash, script CI, cron hoặc lời gọi <code>bash -c</code>.
5. Nhận biết khi nào các ngoại lệ như invoked-as-<code>sh</code>, POSIX mode, privileged execution và SSH làm hành vi khác.
6. Thiết kế file khởi tạo tối thiểu, không phụ thuộc TTY, có thể kiểm thử và không làm nhiễm stdout.
7. Chẩn đoán lệnh “chạy được trong terminal nhưng thất bại trong automation” bằng các lệnh kiểm tra an toàn.

## 2. BASH_ENV là gì?

<code>BASH_ENV</code> là **biến môi trường mà Bash có thể xem khi khởi chạy ở chế độ không tương tác**. Trong trường hợp Bash được gọi theo hành vi Bash thông thường, nó kiểm tra biến này và sử dụng giá trị đã được mở rộng làm **tên file để đọc và thực thi** trước nội dung script/lệnh chính.

Sơ đồ luồng:

~~~mermaid
flowchart TD
    A["Process cha khởi chạy Bash"] --> B["Bash khởi tạo"]
    B --> C{"Non-interactive Bash, chế độ khởi động phù hợp?"}
    C -->|Có| D{"BASH_ENV có trong environment và xác định file?"}
    D -->|Có| E["Đọc/thực thi file BASH_ENV trong Bash mới"]
    D -->|Không| F["Không có file BASH_ENV để nạp"]
    C -->|Không| G["Áp quy tắc khởi động của chế độ khác"]
    E --> H["Chạy bash -c / script chính"]
    F --> H
    G --> H
~~~

Về trực giác, Bash xử lý gần với việc chạy:

~~~bash
# MÔ HÌNH ĐỂ HIỂU, không phải mã Bash thực sự chèn nguyên văn:
if [[ -n ${BASH_ENV-} ]]; then
    . "$BASH_ENV"
fi
~~~

Điểm cốt lõi:

- Nội dung file được thực thi **trong môi trường của Bash mới**, gần giống <code>source</code>/<code>.</code>, không phải như một executable chạy trong process riêng chỉ vì nó là startup file.
- File nạp có thể **định nghĩa hàm, đặt biến, thay PATH, đặt shell options, in thông báo hoặc tự gọi lệnh ngoài**.
- Những tác động đó xuất hiện *trước* lệnh <code>bash -c</code> hoặc script chính và có thể làm thay đổi kết quả.
- **Bash không dùng PATH để tìm file tên trong <code>BASH_ENV</code>.** Vì vậy nên dùng đường dẫn rõ ràng, tốt nhất là đường dẫn tuyệt đối tới file tin cậy.
- Việc nạp file không phụ thuộc vào việc startup file có executable bit hay shebang riêng: nó là shell code được **đọc** bởi Bash.

> **Phạm vi:** Cơ chế này dành cho Bash trong các chế độ khởi động thích hợp. Nó không phải chuẩn chung của mọi <code>sh</code>, không phải thiết lập mặc định của PowerShell và không thay thế mọi loại startup file.

### 2.1. “Không tương tác” nghĩa là gì?

Một shell **interactive** thường nhận lệnh từ người dùng và quản lý prompt/job control theo chế độ tương tác. **Non-interactive Bash** thường chạy lệnh được truyền bằng <code>-c</code> hoặc nội dung một script.

~~~bash
bash -c 'printf "One command\n"'
bash './job.sh'
~~~

Trong một Bash đang chạy, kiểm tra cờ tương tác bằng biến đặc biệt <code>$-</code>:

~~~bash
case $- in
    *i*) printf 'interactive\n' ;;
    *)   printf 'non-interactive\n' ;;
esac
~~~

Một shell **có stdin là TTY** không tự động đồng nghĩa interactive, và một shell chạy script có thể có stdout ghi ra terminal mà vẫn non-interactive. Cờ <code>-i</code> khi gọi Bash cho phép yêu cầu interactive mode; đó là **chế độ khác**, có bộ quy tắc startup khác.

### 2.2. BASH_ENV là đường dẫn đến script, không phải danh sách lệnh

Một cách viết đúng:

~~~bash
BASH_ENV='/opt/project/config/bash-env.bash' bash -c 'printf "ready\n"'
~~~

Không viết:

~~~bash
# Sai mục đích: đây là chuỗi để Bash diễn giải làm TÊN FILE
# chứ không phải câu lệnh startup cần chạy.
BASH_ENV='export PATH=/some/path'
~~~

Giá trị <code>BASH_ENV</code> được Bash dùng để xác định **file**. Nếu bạn cần thực thi nhiều lệnh khởi tạo, đặt chúng vào một file shell được kiểm soát và trỏ <code>BASH_ENV</code> tới file đó.

### 2.3. Mô hình khác với source thủ công ở đâu?

Khi bạn viết:

~~~bash
source './setup.bash'
bash -c '...'
~~~

file setup chạy trong **shell đang gọi**, rồi Bash con được tạo sau đó có thể kế thừa **các biến đã export**, không tự kế thừa mọi biến shell riêng và hàm không export.

Ngược lại, khi giá trị <code>BASH_ENV</code> được **truyền cho Bash con**, chính Bash con nạp file trong môi trường của nó. Vì vậy hàm trong file có thể tồn tại ở shell con mà không cần export hàm từ shell cha.

## 3. Quy tắc startup: BASH_ENV đứng ở đâu?

Cần phân biệt bốn chiều:

1. **Interactive hay non-interactive?**
2. **Login hay non-login shell?**
3. **Được gọi dưới tên Bash hay tên <code>sh</code>, có POSIX mode hay không?**
4. **Có ngoại lệ do remote shell, privileged mode hoặc thiết lập của runtime không?**

### 3.1. Bảng định hướng thường gặp

| Lời gọi/ngữ cảnh | File startup thường liên quan | BASH_ENV có vai trò gì? |
| --- | --- | --- |
| Bash interactive login | <code>/etc/profile</code> và profile người dùng theo quy tắc Bash | Không phải cơ chế chính của phiên này |
| Bash interactive non-login | <code>~/.bashrc</code> khi được phép và tồn tại | Không phải cơ chế chính của phiên này |
| <code>bash -c '...'</code> (Bash mode thông thường, không tương tác) | File được chỉ bởi <code>BASH_ENV</code> khi đủ điều kiện | **Có** |
| <code>bash ./script.sh</code> (không tương tác) | File được chỉ bởi <code>BASH_ENV</code> khi đủ điều kiện | **Có** |
| <code>bash -i -c '...'</code> | Quy tắc của Bash tương tác, thường <code>~/.bashrc</code> | Không mặc định áp như non-interactive |
| Bash invoked as <code>sh</code> | Quy tắc tương thích <code>sh</code> | Không giả định đọc BASH_ENV |
| Bash POSIX mode | Quy tắc startup riêng của POSIX mode và biến <code>ENV</code> cho interactive shell | Không dùng BASH_ENV theo quy tắc Bash-mode thông thường |
| Script chạy bằng <code>dash</code> hoặc <code>sh</code> khác | Quy tắc của shell thực tế | Không có cam kết dùng BASH_ENV |

Bảng là định hướng thực hành, **không phải bảng đầy đủ cho mọi tổ hợp flags/OS**. Bash non-interactive **login** có thể chịu thêm quy tắc profile; Bash được gọi qua SSH/rsh daemon có ngoại lệ startup đặc biệt. Muốn chắc chắn, hãy xác định **executable, argv, mode thực tế và version**, rồi kiểm thử.

### 3.2. Non-interactive không tự đọc ~/.bashrc

~~~bash
bash -c 'printf "hello\n"'
~~~

Trong trường hợp Bash non-interactive thông thường, <code>~/.bashrc</code> không được nạp đơn giản vì file tồn tại. Do đó những alias, functions hoặc PATH chỉ được khai báo trong <code>~/.bashrc</code> có thể không xuất hiện.

Không tự chữa lỗi bằng cách cho mọi script <code>source ~/.bashrc</code>. File đó có thể chứa prompt, <code>stty</code>, <code>tput</code>, lệnh thay shell options, plugin tương tác hoặc output ngoài ý muốn. Nên tách **cấu hình batch tối thiểu** khỏi cấu hình cho người dùng tương tác.

### 3.3. Login shell không đồng nghĩa interactive shell

Một Bash có thể được gọi với tùy chọn login nhưng chạy command từ <code>-c</code>. Nó có thể chịu ảnh hưởng của profile startup theo cơ chế login **và** điều kiện đọc BASH_ENV của Bash non-interactive, tùy chế độ thực tế.

Không khẳng định “đã có <code>--login</code> thì chắc chắn không còn BASH_ENV” hoặc ngược lại. Khi debug, kiểm tra <code>$-</code>, <code>shopt login_shell</code> (Bash), file startup được nạp và biến môi trường thực tế.

### 3.4. SSH và remote shell có ngoại lệ

Bash có logic riêng khi xác định nó được chạy không tương tác bởi một số remote shell daemon: trong những điều kiện được mô tả bởi tài liệu Bash, nó có thể đọc <code>~/.bashrc</code> ngay cả khi non-interactive. Khi được gọi với tên <code>sh</code>, hành vi này lại khác.

Vì vậy, **không suy ra chính sách BASH_ENV chỉ từ chuỗi <code>ssh host 'cmd'</code>**. SSH client/server, cấu hình remote account, login shell và cách daemon khởi động đều có thể ảnh hưởng. Hãy dùng một probe nhỏ trên remote để xác nhận trước khi dựa vào startup side effects.

## 4. Biến shell và biến môi trường: phải truyền BASH_ENV cho process con

Một Bash con chỉ nhìn thấy các biến mà launcher truyền qua **environment**. Đặt một biến chỉ trong shell cha mà chưa export có thể không đủ:

~~~bash
BASH_ENV='/absolute/path/to/setup.bash'
bash -c 'printf "hello\n"'
~~~

Đây là một **biến shell** ở caller; nếu nó chưa có thuộc tính export, child không tự nhận nó. Lưu ý nếu <code>BASH_ENV</code> từng được export từ trước, phép gán mới có thể giữ thuộc tính export. Để thí nghiệm chính xác, dùng một process/phiên sạch hoặc kiểm tra với <code>export -p</code>.

### 4.1. Cách an toàn: gán môi trường chỉ cho một lời gọi

~~~bash
BASH_ENV='/absolute/path/to/setup.bash' \
    bash -c 'printf "Command executed\n"'
~~~

Cú pháp assignment đặt **environment cho lệnh Bash con được gọi**, không cần thay biến <code>BASH_ENV</code> lâu dài ở mọi process sau đó.

Điều này thường phù hợp với test, CI hoặc một bước build có phạm vi giới hạn.

### 4.2. Export cho những child được gọi tiếp theo

~~~bash
export BASH_ENV='/absolute/path/to/setup.bash'

bash -c 'printf "First child\n"'
bash -c 'printf "Second child\n"'
~~~

Mỗi Bash con trong phạm vi kế thừa environment sẽ có cơ hội đọc file BASH_ENV, không phải chỉ lần đầu.

Khi không còn cần:

~~~bash
unset BASH_ENV
~~~

<code>unset</code> bỏ biến khỏi shell hiện tại và những environment được tạo từ đó về sau. **Nó không quay ngược thay đổi môi trường** của process con đã chạy.

### 4.3. Xác minh giá trị có thực sự đi qua environment

Từ caller, lệnh sau có thể dùng để kiểm tra giá trị được truyền qua environment:

~~~bash
env | grep '^BASH_ENV='
~~~

<code>env</code> liệt kê môi trường hiện tại; lưu ý môi trường có thể chứa **secrets**. Đừng dán toàn bộ output <code>env</code> lên ticket/CI log. Nếu chỉ muốn xem đúng biến trong Bash hiện tại:

~~~bash
printf 'BASH_ENV=<%s>\n' "${BASH_ENV-}"
~~~

Nhưng in giá trị của một shell variable **không tự chứng minh nó đã export**; hãy phân biệt hai điều đó.

## 5. Giá trị BASH_ENV được xử lý như thế nào?

Bash lấy giá trị từ environment, thực hiện bước mở rộng theo quy tắc của Bash rồi dùng kết quả làm **tên file để đọc**. Không có bước dò PATH cho tên file đó.

### 5.1. Đường dẫn tuyệt đối là mặc định tốt cho automation

~~~bash
BASH_ENV='/opt/app/config/noninteractive.bash' bash -c ':'
~~~

Lợi ích:

- Không phụ thuộc current working directory của job.
- Không bị trỏ nhầm vào file cùng tên trong thư mục không đáng tin.
- Dễ kiểm soát owner/permission và review.
- Log/chẩn đoán có thể xác định đúng file được nạp.

Đường dẫn ví dụ không nhất thiết tồn tại trên máy của bạn; phần thực hành phía sau dùng file được tạo trong thư mục tạm thuộc quyền quản lý của bạn.

### 5.2. Không dùng PATH để tìm tên file BASH_ENV

Nếu trong PATH có thư mục chứa <code>setup.bash</code>, lệnh sau **không có nghĩa** Bash sẽ tìm file đó qua PATH:

~~~bash
BASH_ENV='setup.bash' bash -c 'printf "hello\n"'
~~~

Tên tương đối nếu được sử dụng sẽ được hiểu trong ngữ cảnh đường dẫn làm việc của process khi startup (và có thể chịu mở rộng theo quy tắc Bash), **không phải tìm executable theo PATH**.

Nếu file <code>setup.bash</code> trong working directory hiện tại bị người khác sửa, việc nạp nó tự động là một rủi ro bảo mật.

### 5.3. Mở rộng dấu ~ và biến trong giá trị

Bash thực hiện mở rộng giá trị <code>BASH_ENV</code> theo các quy tắc áp dụng cho startup file. Trong thực tế, bạn có thể gặp đường dẫn chứa các thành phần như <code>$HOME</code> hoặc dấu <code>~</code> ở đầu.

**Không biến một chuỗi chưa tin cậy thành shell code để suy đoán kết quả mở rộng.** Đối với CI và system services, hãy truyền **đường dẫn tuyệt đối đã được tính ở launcher tin cậy**. Điều này dễ kiểm chứng hơn so với phụ thuộc nhiều lớp quoting/expansion.

### 5.4. Nếu file không tồn tại hoặc không đọc được?

Nếu <code>BASH_ENV</code> trỏ tới file sai hoặc không đọc được, kết quả cụ thể có thể thay đổi theo Bash version/chế độ khởi động và tình huống file. Đừng giả định có thể dùng nó làm “file tùy chọn luôn bị bỏ qua im lặng”.

Muốn khởi tạo đáng tin cậy, kiểm tra file ở launcher trước khi gọi Bash con, hoặc tạo một startup file rõ ràng theo quy trình cấu hình. Trong kiểm thử, quan sát **stderr và exit status** của Bash, không chỉ stdout của script chính.

## 6. Phân biệt những cơ chế dễ bị nhầm

| Cơ chế | Ai nạp? | Mục đích thường gặp |
| --- | --- | --- |
| <code>~/.bashrc</code> | Bash tương tác non-login theo quy tắc | Alias, prompt, completion, cấu hình người dùng |
| <code>/etc/profile</code> và profile người dùng | Bash login theo quy tắc | Cấu hình đăng nhập và môi trường phiên |
| <code>BASH_ENV</code> | Bash non-interactive phù hợp khi biến ở environment | Khởi tạo tối thiểu trước script/<code>-c</code> |
| <code>ENV</code> | Một số shell/POSIX interactive theo quy tắc riêng | Startup của interactive shell tương thích |
| <code>source file</code> / <code>. file</code> | Shell hiện tại khi mã yêu cầu trực tiếp | Nạp mã trong cùng shell |
| <code>export VAR=value</code> | Shell hiện tại | Gửi biến qua environment cho child |
| <code>bash --rcfile file</code> | Bash tương tác khi áp dụng | Chọn file startup thay <code>~/.bashrc</code> |
| <code>PATH</code> | Shell/exec lookup | Tìm tên chương trình, **không tìm file BASH_ENV** |

**Điểm nhớ:** <code>PATH</code> giúp tìm executable; <code>BASH_ENV</code> xác định file khởi tạo của Bash không tương tác. Một biến là **dữ liệu chỉ định đường dẫn file**, biến kia là **chuỗi các thư mục tìm chương trình**. Chúng có thể ảnh hưởng qua lại (file startup thay PATH), nhưng không thay thế nhau.

## 7. Phòng thí nghiệm: quan sát Bash nạp BASH_ENV trước bash -c

Các ví dụ thực hành sau dành cho **Bash trên Linux/macOS hoặc một môi trường Unix thích hợp**. Chúng chỉ tạo file trong **một thư mục tạm riêng** rồi khởi chạy Bash con; không sửa <code>~/.bashrc</code> hay cấu hình hệ thống.

### 7.1. Tạo file startup trong thư mục tạm

~~~bash
lab_dir=$(mktemp -d) || exit 1
init_file="$lab_dir/startup.bash"

cat > "$init_file" <<'BASH_INIT'
# File duoc nap boi BASH_ENV; khong in du lieu nghiep vu ra stdout.
printf 'BASH_ENV loaded: BASHPID=%s\n' "$BASHPID" >&2

lesson_greet() {
    printf 'Hello from lesson_greet\n'
}

LESSON_COLOR='blue'
BASH_INIT

printf 'Startup file: %s\n' "$init_file"
~~~

Chú ý dấu quote trong <code>&lt;&lt;'BASH_INIT'</code>: chúng ngăn shell **đang tạo file** mở rộng <code>$BASHPID</code> hay biến khác trước thời điểm thử. Dòng log nạp startup được gửi sang **stderr**, còn hàm <code>lesson_greet</code> và biến <code>LESSON_COLOR</code> sẽ tồn tại trong Bash **đã nạp file**.

Đường dẫn được tạo từ <code>mktemp -d</code>, nên không cần hardcode thư mục của người khác. Với một số hệ <code>mktemp</code> có tùy chọn khác nhau; ví dụ dùng cách <code>-d</code> phổ biến trong Linux/macOS.

### 7.2. Có BASH_ENV: hàm được nạp

~~~bash
BASH_ENV="$init_file" bash -c '
    lesson_greet
    printf "LESSON_COLOR=%s\n" "$LESSON_COLOR"
'
~~~

Kỳ vọng trên một Bash non-interactive phù hợp:

~~~text
BASH_ENV loaded: BASHPID=<pid-shell-con>
Hello from lesson_greet
LESSON_COLOR=blue
~~~

Thứ tự trên thể hiện **startup file chạy trước** phần <code>-c</code>. PID thực tế sẽ khác trên từng máy. Dòng đầu ở stderr nên khi redirect riêng stdout/stderr, nó không lẫn với dữ liệu chính.

### 7.3. Không truyền BASH_ENV: hàm không tự xuất hiện

Để tránh kế thừa <code>BASH_ENV</code> từ môi trường caller khi so sánh, có thể chỉ định giá trị **rỗng** cho Bash con:

~~~bash
BASH_ENV= bash -c '
    if declare -F lesson_greet >/dev/null; then
        printf "Function exists\n"
    else
        printf "Function missing\n"
    fi
'
~~~

Nếu không có cơ chế khác đã định nghĩa sẵn hàm, Bash sẽ in <code>Function missing</code>. Ví dụ dùng <code>declare -F</code> là builtin Bash, tránh gọi lệnh không tồn tại chỉ để kiểm tra.

**Lưu ý:** khi <code>BASH_ENV=</code>, biến vẫn có thể hiện diện trong environment với **giá trị rỗng**. Đây không hoàn toàn giống <code>unset BASH_ENV</code>, nhưng cả hai thường làm Bash không có startup filename để nạp trong tình huống này.

### 7.4. Dùng bash script.sh cũng nạp file

Tạo script ngắn trong cùng thư mục tạm:

~~~bash
job_file="$lab_dir/job.sh"

cat > "$job_file" <<'BASH_JOB'
#!/usr/bin/env bash
lesson_greet
printf 'SCRIPT_COLOR=%s\n' "$LESSON_COLOR"
BASH_JOB

BASH_ENV="$init_file" bash "$job_file"
~~~

Nếu Bash được khởi chạy không tương tác và đọc <code>BASH_ENV</code>, hàm đã có trước khi script chính gọi tới. Không cần thêm <code>source</code> trong <code>job.sh</code> cho bài thử này.

### 7.5. Dọn file thực hành có chủ đích

Sau khi đã kiểm tra, bạn có thể tự dọn **đúng thư mục tạm vừa tạo**. Không dùng một lệnh xóa đệ quy với biến chưa xác minh. Bài này không yêu cầu chạy lệnh dọn tự động; nếu cần dọn, hãy xác nhận giá trị <code>lab_dir</code> trước và chỉ xóa file do bạn tạo theo chính sách máy thử nghiệm.

## 8. Thứ tự thời điểm: BASH_ENV trước script chính

Giả sử startup file thiết lập <code>LESSON_COLOR=blue</code> và script chính in biến đó. Việc đọc BASH_ENV **xảy ra trong giai đoạn Bash khởi động**, trước khi Bash bắt đầu thực hiện thân lệnh <code>-c</code> hoặc script.

Điều đó giải thích một số tình huống:

- Startup file có <code>exit</code>: Bash có thể kết thúc **trước** khi script chính chạy.
- Startup file gọi external executable bị thiếu: có thể in lỗi ngay ở giai đoạn startup.
- Startup file thay PATH: việc tìm command của script chính chịu PATH đã thay đổi.
- Startup file đặt shell options: script chính có thể chạy dưới điều kiện <code>nounset</code>, <code>errexit</code> hoặc <code>pipefail</code> khác dự kiến.
- Startup file in stdout: output CLI có thể xuất hiện trước JSON/CSV mà script chính muốn tạo.
- Startup file định nghĩa hàm: script chính dùng được hàm trong cùng Bash process.

### 8.1. BASH_ENV không sửa shell cha

Ví dụ startup file:

~~~bash
export LESSON_FEATURE='enabled'
cd /tmp || return 1
~~~

Nếu file này được Bash con nạp, biến và current working directory bị tác động trong **Bash con**; shell gọi bên ngoài **không tự thay cwd**.

Trên Unix, một process con không thể trực tiếp thay đổi environment/cwd của parent chỉ bằng <code>export</code> hoặc <code>cd</code>. Muốn truyền kết quả ngược, phải dùng output, file hoặc IPC có hợp đồng rõ ràng.

**Cảnh báo:** đừng đưa <code>cd /tmp</code> vào BASH_ENV production một cách tùy tiện. Nó khiến script dùng đường dẫn tương đối bị chạy từ thư mục ngoài dự kiến, dễ ghi/đọc nhầm file.

### 8.2. Những biến nào đi tới chương trình con tiếp theo?

Nếu startup file chứa:

~~~bash
UNEXPORTED_FLAG='local-only'
export EXPORTED_FLAG='child-visible'
~~~

thì:

- <code>UNEXPORTED_FLAG</code> có thể được Bash chính đọc, nhưng **không tự được đưa tới environment** của external command.
- <code>EXPORTED_FLAG</code> có thuộc tính export nên được truyền tới những child tạo sau đó (trừ khi launcher lọc/đổi biến).
- Biến shell của Bash cha **không tự đi ngược** từ Bash non-interactive con.

Phân biệt **tồn tại trong shell** với **được export cho process con** rất quan trọng khi thiết lập công cụ build, PATH và credentials.

## 9. Nested Bash: BASH_ENV có thể chạy lặp lại nhiều lần

Giả sử Bash A có <code>BASH_ENV</code> được export và chạy Bash B; rồi Bash B lại chạy Bash C:

~~~mermaid
flowchart TD
    A["Caller có BASH_ENV trong environment"] --> B["Bash B khởi động"]
    B --> BI["B nạp startup file"]
    BI --> C["B chạy bash -c ..."]
    C --> D["Bash C khởi động, thừa hưởng BASH_ENV"]
    D --> DI["C lại nạp startup file"]
    DI --> E["C chạy script chính"]
~~~

Mỗi Bash **khởi động mới** có thể lại đọc BASH_ENV. Không phải cùng Bash process tự nạp mãi một file; vấn đề là **nhiều Bash con kế thừa cùng biến**.

### 9.1. Thí nghiệm đếm số lượt nạp

Thay startup file tạm bằng nội dung:

~~~bash
cat > "$init_file" <<'BASH_INIT'
printf 'startup in BASHPID=%s\n' "$BASHPID" >&2
BASH_INIT

BASH_ENV="$init_file" bash -c '
    printf "outer bash BASHPID=%s\n" "$BASHPID"
    bash -c '\''printf "inner bash BASHPID=%s\n" "$BASHPID"'\''
'
~~~

Bạn sẽ thường thấy hai thông báo startup trên stderr, tương ứng **hai Bash không tương tác khác nhau**. Đoạn quoting <code>'\''</code> dùng để đặt single quote trong một chuỗi single-quoted của shell; nó minh họa vì sao nested <code>bash -c</code> có thể khó đọc.

Nếu thấy khó kiểm soát quoting, dùng **hai file script riêng** trong thư mục thử nghiệm để tránh lỗi parser. Đừng cố khắc phục bằng <code>eval</code> với dữ liệu không tin cậy.

### 9.2. PATH được thêm lặp có thể dài bất thường

Một startup file có dòng:

~~~bash
export PATH="$HOME/my-tools:$PATH"
~~~

khi được nạp qua nhiều Bash lồng nhau có thể thêm cùng một thư mục nhiều lần:

~~~text
/home/user/my-tools:/home/user/my-tools:/usr/bin:/bin
~~~

Điều này không phải lỗi syntax, nhưng làm PATH khó đọc, có thể tác động hiệu năng tìm chương trình và khiến thứ tự ưu tiên executable khó kiểm soát.

Một cách hạn chế trùng lặp khi chỉ cần **một đoạn PATH cụ thể**, có thể kiểm tra ranh giới thành phần trước khi thêm:

~~~bash
tool_dir="$HOME/my-tools"

case ":$PATH:" in
    *":$tool_dir:"*) ;;
    *) PATH="$tool_dir:$PATH" ;;
esac

export PATH
~~~

**Giới hạn:** đoạn trên giả định đường dẫn không chứa dấu <code>:</code>, phù hợp với cách PATH được phân tách trên Unix. Nó không xác minh thư mục có tồn tại hay là nguồn executable đáng tin; cần kiểm soát owner/permission và PATH policy của hệ thống.

### 9.3. Gating bằng biến guard có mặt lợi và giới hạn

Một startup file có thể đặt một biến guard (ví dụ <code>MY_INIT_DONE=1</code>) để tránh lặp **trong cùng shell**. Nhưng nếu export guard, các Bash con cũng kế thừa nó rồi có thể **bỏ qua khởi tạo cần thiết cho chính chúng**.

Vì vậy cần xác định mục tiêu:

- Muốn chạy đúng **một lần mỗi Bash mới**: không dùng guard export khiến child bỏ qua.
- Muốn tránh thao tác có tác dụng phụ lặp: thiết kế bước đó **idempotent** hoặc chỉ chạy trong launcher.
- Muốn có một lần duy nhất cho cả workflow: đặt ở process điều phối ban đầu, không đặt trong mỗi BASH_ENV.

Không có một biến guard đơn giản nào thay thế việc thiết kế rõ **phạm vi khởi tạo**.

## 10. Hàm, alias và các giới hạn của shell non-interactive

Một số người dùng muốn chuyển các alias từ <code>~/.bashrc</code> vào BASH_ENV để script tự nhận lệnh rút gọn. Đây có thể là lựa chọn không ổn định.

### 10.1. Hàm là lựa chọn rõ ràng hơn alias khi viết script

Startup file:

~~~bash
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}
~~~

Script chính:

~~~bash
log_info 'Starting job'
~~~

Hàm Bash có thể được định nghĩa trong BASH_ENV rồi dùng trong cùng Bash process. Tuy nhiên, tên hàm có thể **ghi đè** một hàm cùng tên từ nơi khác; nên đặt tên có namespace/tiền tố phù hợp dự án.

### 10.2. Alias thường không được mở rộng theo mặc định

Trong Bash không tương tác, alias expansion thường **tắt theo mặc định** (kiểm soát bởi <code>expand_aliases</code>):

~~~bash
alias ll='ls -l'
~~~

Dù alias có thể tồn tại trong bảng alias sau khi source, câu lệnh <code>ll</code> trong script không nhất thiết được mở rộng.

Có thể bật:

~~~bash
shopt -s expand_aliases
~~~

Nhưng việc mở rộng alias diễn ra khi Bash **đọc/parse lệnh**, nên định nghĩa và sử dụng alias cùng một câu lệnh phức tạp có thể gây kết quả bất ngờ. Đối với automation, **ưu tiên hàm hoặc đường gọi executable rõ ràng** để tránh phụ thuộc alias expansion.

### 10.3. Thay đổi shell options từ startup cần có hợp đồng

~~~bash
set -o pipefail
set -u
~~~

Những lựa chọn này có thể giúp script phát hiện một số lỗi, nhưng cũng thay đổi hành vi ở script chính và các chặng gọi sau.

Đặc biệt, <code>set -e</code> không phải cơ chế bắt lỗi hoàn chỉnh trong Bash: nó có ngoại lệ với điều kiện <code>if</code>, danh sách lệnh, pipeline và nhiều ngữ cảnh khác. Không nên bật global <code>set -e</code> từ BASH_ENV cho tất cả script của máy nếu chúng chưa được kiểm thử dưới chính sách đó.

**Nguyên tắc thiết kế:** shell options là **hợp đồng của entrypoint/script chính**; BASH_ENV chỉ nên thiết lập các yếu tố thật sự được nhiều script của cùng dự án đồng thuận.

## 11. BASH_ENV là một điểm thực thi mã: bảo mật trước hiệu quả

Điểm khác biệt căn bản giữa <code>BASH_ENV</code> và biến cấu hình dữ liệu như <code>APP_LOCALE</code> là: **file BASH_ENV được Bash thực thi như shell code**. Khi process nhận environment không tin cậy, một giá trị BASH_ENV bị sửa có thể khiến **lệnh ngoài dự kiến chạy trước mã chính**.

### 11.1. Chuỗi nguy cơ cơ bản

~~~mermaid
flowchart TD
    A["Launcher nhận environment"] --> B{"BASH_ENV có giá trị gì?"}
    B --> C["Đường dẫn startup file"]
    C --> D{"File có được sở hữu và bảo vệ đúng?"}
    D -->|Không| E["Mã không tin cậy có thể chạy trước script"]
    D -->|Có| F["Nạp file startup dự kiến"]
    F --> G["Bash chạy lệnh/script chính"]
    E --> H["Rủi ro thay PATH, biến, output và logic"]
~~~

Ví dụ rủi ro theo logic: một job chạy <code>bash -c 'deploy'</code>, nhưng environment được lấy từ một nguồn không tin cậy và <code>BASH_ENV</code> bị trỏ tới một file mà người khác có quyền sửa. Bash có thể đọc và chạy file đó trước khi xử lý <code>deploy</code>.

**Bài học phòng vệ:** không trao quyền kiểm soát <code>BASH_ENV</code> hoặc quyền ghi file startup cho dữ liệu/người dùng không đáng tin, đặc biệt khi caller đang chạy với quyền cao hơn.

### 11.2. Biện pháp kiểm soát đáng áp dụng

- Sử dụng **đường dẫn tuyệt đối** tới file startup cố định và được review trong môi trường tin cậy.
- Kiểm soát **owner và quyền ghi** của file cũng như các thư mục cha trên đường dẫn; file không nên bị sửa bởi user không có thẩm quyền.
- Đừng đặt startup file trong thư mục dự án mà contributor không tin cậy có thể thay bằng symlink hoặc chỉnh sửa trước khi job đặc quyền chạy.
- Chỉ truyền <code>BASH_ENV</code> trong **phạm vi process cần thiết** thay vì export toàn bộ phiên máy hoặc login user khi không có lý do.
- Khi thực thi tác vụ đặc quyền, đảm bảo **environment được làm sạch hoặc giới hạn có chủ đích**, dùng cơ chế được quản trị viên và runtime hỗ trợ.
- Review thay đổi <code>PATH</code>, <code>CDPATH</code>, shell options và biến tương tác với công cụ build; đừng chỉ kiểm tra nội dung script chính.
- Không cho file BASH_ENV tự tải mã từ network hoặc <code>eval</code> dữ liệu chưa tin cậy để “linh hoạt cấu hình”.

### 11.3. Không chỉ PATH mới có thể bị thao túng

Một startup file có thể tạo hàm cùng tên một lệnh, sửa shell options, cài trap, thay <code>IFS</code>, đổi working directory, cấu hình alias hoặc redirect output.

Vì vậy, khi một script có hành vi lạ **chỉ trong một máy/CI runner**, hãy kiểm tra startup file thực tế, không vội sửa mỗi script chính. Một environment được kế thừa khác nhau có thể là nguyên nhân gốc.

### 11.4. sudo và môi trường đặc quyền

<code>sudo</code> có chính sách lọc/giữ environment (ví dụ <code>env_reset</code>, <code>env_keep</code>) tùy cấu hình hệ thống. Đừng giả định <code>BASH_ENV</code> luôn được truyền nguyên vẹn qua <code>sudo</code>, cũng đừng dùng các cách buộc giữ environment để vượt policy.

Khi cần chạy một job đặc quyền, để quản trị viên chọn **startup file và environment rõ ràng** theo quyền của process đích. Nếu job hiện tại bất ngờ nhận BASH_ENV không tin cậy, đó là vấn đề cần giải quyết ở launcher/privilege boundary, không phải chỉ ở log.

### 11.5. Privileged mode của Bash có quy tắc riêng

Bash có chế độ **privileged** và những quy tắc đặc biệt khi effective UID/GID khác real UID/GID. Trong các trường hợp này, Bash có thể **không đọc startup files** như thông thường và bỏ qua một số biến/hàm từ environment để hạn chế rủi ro.

Không dùng BASH_ENV làm cơ chế cấu hình **bắt buộc** cho mọi ngữ cảnh chạy đặc quyền; thay vào đó, dùng cơ chế khởi tạo được thiết kế cho process privileged. Kiểm tra đúng tài liệu Bash của hệ đích và chính sách runner.

## 12. Thiết kế file BASH_ENV tối thiểu và có thể tái lập

Một file khởi tạo dành cho non-interactive Bash nên có các tính chất:

1. **Có chủ đích:** ít dòng và chỉ cấu hình những điều script dựa vào.
2. **Không yêu cầu nhập tay:** không gọi <code>read -p</code>, password prompt, menu hoặc pager.
3. **Không phụ thuộc terminal:** không dùng <code>stty</code>, <code>tput</code> hoặc control sequences nếu thiếu TTY.
4. **Không phát stdout ngoài hợp đồng:** output của script có thể được pipe sang parser JSON/CSV.
5. **Có thể được nạp nhiều lần:** tránh append PATH không giới hạn, tạo file hoặc ghi đè dữ liệu ngoài ý muốn.
6. **Không đổi cwd tùy tiện:** script chính có thể sử dụng đường dẫn tương đối.
7. **Không cài global shell options thiếu kiểm thử:** <code>set -e</code>, <code>set -u</code>, trap, <code>IFS</code> có thể thay hành vi của script.
8. **Có ownership và quyền rõ:** một startup file là mã được thực thi, không phải chú thích vô hại.
9. **Có thể kiểm tra độc lập:** không phụ thuộc network hay trạng thái phiên đăng nhập của người viết.
10. **Ghi chẩn đoán có điều kiện:** stderr chỉ khi bật debug, tránh làm nhiễu log hàng nghìn tác vụ con.

### 12.1. Một mẫu BASH_ENV an toàn hơn

Mẫu file <code>noninteractive-init.bash</code> dưới đây minh họa một file **có ít tác dụng phụ**. Đường dẫn ví dụ cho tool riêng cần được thay bằng đường dẫn thực đã kiểm soát:

~~~bash
# File BASH_ENV cho mot nhom script cua du an.
# Khong prompt, khong in stdout, khong doi cwd.

project_log() {
    printf '[project] %s\n' "$*" >&2
}

# Chi them tool dir khi duong dan da duoc du an tin cay va ton tai.
project_tools="$HOME/.local/project-tools"
if [[ -d $project_tools ]]; then
    case ":$PATH:" in
        *":$project_tools:"*) ;;
        *) PATH="$project_tools:$PATH" ;;
    esac
    export PATH
fi

# Bien cho code trong Bash hien tai; khong export neu khong can.
PROJECT_INIT_VERSION='1'
~~~

**Điều kiện an toàn:** ví dụ giả định <code>$HOME/.local/project-tools</code> thuộc môi trường tin cậy. Chỉ kiểm tra <code>-d</code> **không bảo đảm owner/permission an toàn**; trong môi trường privilege/CI phải kiểm soát từ bên ngoài. Một thư mục đầu PATH có executable không tin cậy có thể chiếm ưu tiên trước tiện ích hệ thống.

### 12.2. Vì sao không nạp nguyên ~/.bashrc trong BASH_ENV?

Có người cấu hình:

~~~bash
export BASH_ENV="$HOME/.bashrc"
~~~

Cách này có thể hoạt động trong một số môi trường, nhưng dễ gây lỗi vì <code>~/.bashrc</code> thường chứa cấu hình cho **prompt tương tác**: alias, completion, màu, terminal size, nvm/conda prompt hooks, <code>stty</code>, <code>return</code> khi non-interactive, hoặc lệnh chậm.

Nếu cần chia sẻ một hàm hay PATH, hãy tách file **cấu hình dùng chung không tương tác** để cả <code>~/.bashrc</code> lẫn BASH_ENV cùng nạp khi thật sự cần. Điều này giảm sự phụ thuộc không mong muốn và làm startup nhanh, dự đoán được hơn.

### 12.3. Tránh startup file tạo output cho máy đọc

Giả sử script chính in JSON:

~~~bash
bash -c 'printf "{\"ok\":true}\n"'
~~~

Nếu BASH_ENV tự in <code>Loaded profile</code> lên stdout trước đó, kết quả không còn là **một JSON document thuần**:

~~~text
Loaded profile
{"ok":true}
~~~

Một JSON parser ở chặng sau có thể báo lỗi dù script chính hợp lệ. Khởi tạo tốt nên **không ghi stdout**; nếu cần debug, hãy ghi stderr có điều kiện và tránh để lộ secret.

## 13. Xử lý PATH và command lookup trong BASH_ENV

<code>BASH_ENV</code> thường được dùng để cấu hình PATH cho build tools. Nhưng đây cũng là chỗ nhiều script trở nên không tái lập.

### 13.1. Thứ tự PATH quyết định chương trình nào được chạy

Khi script dùng:

~~~bash
my_compiler --version
~~~

Bash tìm <code>my_compiler</code> bằng quy tắc command lookup. Nếu PATH được startup file thay đổi, **một executable khác cùng tên** có thể được chọn so với lúc bạn chạy thủ công.

Để chẩn đoán trong Bash:

~~~bash
type -a my_compiler
command -v my_compiler
~~~

Hai lệnh chỉ có ý nghĩa khi chương trình/hàm tồn tại; <code>type -a</code> còn có thể liệt kê alias, function và executable theo khả năng hỗ trợ của Bash.

Khi CI cần một tool phiên bản cụ thể, tốt hơn nên cấu hình **đường dẫn tool rõ ràng** hoặc dùng toolchain manager được kiểm soát, thay vì phụ thuộc <code>~/.bashrc</code> của tài khoản runner.

### 13.2. Không thêm thư mục tương đối vào PATH ở job đặc quyền

Ví dụ:

~~~bash
# Khong nen trong job dac quyen:
PATH=".:$PATH"
~~~

Dấu <code>.</code> trong PATH đưa **working directory hiện tại** vào không gian tìm executable. Nếu thư mục có thể bị người khác ghi file, đây là rủi ro chạy nhầm chương trình.

Dùng đường dẫn tuyệt đối của thư mục tool đã kiểm soát; không tin rằng mỗi thư mục trong PATH là an toàn chỉ vì script không có thao tác <code>eval</code>.

### 13.3. BASH_ENV tự nó không được tìm qua PATH

Hai biến tách biệt:

~~~bash
export PATH='/opt/app/tools:/usr/bin:/bin'
export BASH_ENV='/opt/app/config/noninteractive-init.bash'
~~~

Bash tìm executable bằng PATH, còn BASH_ENV được diễn giải thành **startup filename**. Bổ sung <code>/opt/app/config</code> vào PATH không thay thế việc đặt đường dẫn file ở BASH_ENV.

## 14. Những thiết lập có thể ảnh hưởng tính đúng đắn của script

Không chỉ tốc độ, một startup file có thể làm **thay đổi nghĩa lệnh** của script chính.

| Thiết lập/tác vụ trong BASH_ENV | Hệ quả có thể gặp | Khuyến nghị |
| --- | --- | --- |
| <code>set -e</code> | Script thoát sớm trong một số lỗi; vẫn có ngoại lệ | Để script chính tự chọn và kiểm thử |
| <code>set -u</code> | Truy cập biến unset có thể gây lỗi | Chỉ dùng nếu script đã thiết kế tương thích |
| <code>set -o pipefail</code> | Pipeline phản ánh lỗi các chặng trước | Hữu ích nhưng cần hợp đồng status |
| <code>shopt -s expand_aliases</code> | Alias expansion thay parser behavior | Ưu tiên function/executable |
| <code>trap ... EXIT</code> | Ghi đè cleanup của script/library khác | Để entrypoint quản lý lifecycle |
| <code>IFS=...</code> | Đổi tách từ của một số phép mở rộng/read | Tránh thay toàn cục |
| <code>cd ...</code> | Đường dẫn tương đối của script bị lệch | Không tự đổi cwd |
| <code>export PATH=...</code> | Chọn chương trình/phiên bản khác | Review toolchain và permission |
| <code>umask ...</code> | Quyền file mới khác dự kiến | Đặt tại launcher hoặc script có chủ đích |
| <code>LANG</code>/<code>LC_ALL</code> | Regex, sort, encoding/locale khác | Đặt đồng nhất ở job khi cần |

### 14.1. Case study nhỏ: pipefail thay status

~~~bash
false | true
printf 'Default pipeline status (typical)=%s\n' "$?"
~~~

Nếu startup file bật <code>pipefail</code>, lệnh <code>false | true</code> có thể trả khác 0, trong khi Bash mặc định thường trả 0 vì chặng cuối <code>true</code> thành công.

Đừng nhìn thấy status khác trong CI rồi kết luận một trong hai Bash đã “thực thi sai”. Hãy kiểm tra <code>set -o</code>, cách startup file cài options và phiên bản Bash.

### 14.2. Cẩn trọng với command substitution trong startup

Một startup file có thể chứa:

~~~bash
PROJECT_ROOT=$(some_tool --print-root)
~~~

Câu này khởi chạy external command ở **mỗi lần Bash con startup**, có thể gây độ trễ lớn, lỗi do mạng và thay đổi trạng thái giữa các lần gọi.

Nếu kết quả có thể tính một lần ở launcher tin cậy, hãy tính trước và export một giá trị ổn định, rồi cho Bash con đọc environment. Không biến mọi lời gọi <code>bash -c</code> thành một lần cài đặt toolchain.

### 14.3. Tránh phụ thuộc nguồn dữ liệu chưa tồn tại

BASH_ENV được nạp **trước** script chính. Nếu script chính chịu trách nhiệm tạo file config, mount volume hoặc khởi tạo secrets, thì startup file không thể giả định những tài nguyên đó đã tồn tại.

Đặt bước setup đúng tầng trong workflow: launcher/job setup trước, BASH_ENV chỉ dùng giá trị đã chuẩn bị, script chính thực hiện tác vụ và chịu trách nhiệm kết quả.

## 15. Khi nào BASH_ENV không hoạt động như bạn tưởng?

Có nhiều tình huống người dùng **đặt BASH_ENV nhưng script không thấy cấu hình**. Phần lớn liên quan tới **Bash thực sự được khởi chạy ở mode nào**, không phải lỗi tên biến.

### 15.1. bash -i thay đổi quy tắc startup

~~~bash
BASH_ENV='/trusted/init.bash' bash -i -c 'printf "hello\n"'
~~~

Lời gọi có <code>-i</code> yêu cầu Bash interactive mode. Khi đó việc đọc <code>~/.bashrc</code> theo quy tắc interactive là vấn đề khác với BASH_ENV dành cho non-interactive startup.

Đừng dùng <code>-i</code> trong CI chỉ để “cho script nhận cấu hình”: nó có thể bật prompt và startup tương tác của người dùng, khiến workflow khó tái lập.

### 15.2. bash --noprofile và --norc không tự tắt BASH_ENV

~~~bash
bash --noprofile -c 'printf "hello\n"'
bash --norc -c 'printf "hello\n"'
~~~

<code>--noprofile</code> liên quan profile của Bash login; <code>--norc</code> liên quan <code>~/.bashrc</code> trong ngữ cảnh phù hợp. **Không coi chúng là công tắc chung vô hiệu hóa BASH_ENV.**

Nếu cần tránh nạp BASH_ENV, kiểm soát environment cho child:

~~~bash
BASH_ENV= bash -c 'printf "No BASH_ENV filename\n"'
~~~

Cách này không tự vô hiệu hóa mọi startup mechanism của các chế độ Bash khác, nhưng làm BASH_ENV có giá trị rỗng cho lời gọi đó.

### 15.3. sh khác Bash thông thường

~~~bash
sh -c 'printf "hello\n"'
~~~

Tên <code>sh</code> có thể trỏ tới <code>dash</code>, <code>ash</code> hoặc Bash trong chế độ tương thích. **Không giả định mọi sh đọc BASH_ENV.**

Khi Bash được gọi dưới tên <code>sh</code>, non-interactive <code>sh</code> không dùng BASH_ENV theo cơ chế Bash-mode thường gặp. Với POSIX tương ứng, <code>ENV</code> có vai trò cho **interactive shell**, không phải một cách thay thế chung cho non-interactive Bash.

Nếu script cần Bash, chỉ định **Bash executable hoặc shebang Bash** rõ ràng, không chạy dưới <code>sh</code> chỉ vì lệnh trước đây có vẻ hoạt động.

### 15.4. bash --posix có quy tắc riêng

~~~bash
bash --posix -c 'printf "hello\n"'
~~~

Bash POSIX mode có khác biệt về startup và ngữ nghĩa lệnh. Không lấy kết luận BASH_ENV trong Bash mode thông thường áp đặt nguyên xi. Khi project yêu cầu POSIX sh, nên khởi tạo tại launcher/script chính thay vì dựa vào extension BASH_ENV.

### 15.5. Privileged Bash không theo quy tắc startup thông thường

Bash có quy tắc bảo vệ startup/environment khi chạy trong chế độ **privileged** hoặc effective UID/GID khác real UID/GID. Các trường hợp này có thể không đọc BASH_ENV hay startup file thông thường.

Không dùng BASH_ENV làm cơ chế bắt buộc cho những process đặc quyền. Hãy để launcher/privilege boundary **đã được quản trị** quyết định cấu hình và environment.

### 15.6. Remote Bash có ngoại lệ về .bashrc

Khi Bash non-interactive được khởi động qua một số remote shell daemon, Bash có thể phát hiện môi trường và đọc <code>~/.bashrc</code> theo quy tắc riêng. Điều đó không có nghĩa BASH_ENV biến thành <code>.bashrc</code>; remote environment, login shell, SSH daemon và đường gọi cụ thể đều cần được xem xét.

Khi thấy <code>ssh host 'cmd'</code> khác <code>bash -c</code> local, hãy kiểm chứng shell thực tế và startup files thay vì suy từ một quy tắc đơn.

## 16. CI: đặt BASH_ENV trong phạm vi được kiểm soát

CI runner thường có các bước checkout, cài toolchain, tạo secrets, build/test và thu artifacts. BASH_ENV có thể giúp các Bash con dùng chung một số cấu hình, nhưng cũng có thể làm pipeline phụ thuộc **startup code ẩn**.

~~~text
CI runner (trusted)
  ├── chuẩn bị workspace và cấu hình
  ├── kiểm tra startup file đáng tin
  ├── khởi chạy Bash với BASH_ENV=/absolute/path
  │     ├── Bash nạp init
  │     └── chạy build/test
  └── thu exit status và artifacts
~~~

### 16.1. Scope BASH_ENV cho một bước

~~~bash
init='/absolute/trusted/path/init.bash'

if [[ ! -r $init ]]; then
    printf 'Missing trusted init: %s\n' "$init" >&2
    exit 2
fi

BASH_ENV="$init" bash './scripts/build.sh'
rc=$?

printf 'Build status=%s\n' "$rc"
exit "$rc"
~~~

Đây là ví dụ launcher giả định các file đã tồn tại trong workspace được phép. Lời gọi assignment chỉ truyền BASH_ENV cho **Bash child**. Nếu build script tạo thêm Bash con, biến BASH_ENV có thể tiếp tục được kế thừa.

### 16.2. Không in debug ra stdout

Với script xuất JSON/CSV, startup file không nên tự in progress hoặc banner vào stdout. Nếu cần debug, gửi stderr **có điều kiện**:

~~~bash
if [[ ${PROJECT_INIT_DEBUG:-0} == 1 ]]; then
    printf 'Loaded BASH_ENV in BASHPID=%s\n' "$BASHPID" >&2
fi
~~~

Không bật <code>set -x</code> bừa bãi khi CI có secrets; xtrace có thể ghi những giá trị đã mở rộng vào log.

### 16.3. CI có thể chạy sh hoặc PowerShell, không phải Bash

Một số runner dùng <code>sh</code> hoặc PowerShell. Một số gọi Bash qua wrapper, hay dựng shell bằng options riêng. **BASH_ENV chỉ có ý nghĩa khi process Bash phù hợp thật sự được khởi động**.

Khi debugging, kiểm tra cấu hình shell của job và lệnh khởi chạy chính xác thay vì chỉ nhìn extension <code>.sh</code> của một file.

### 16.4. BASH_ENV không thay thế pin toolchain

Nếu CI cần compiler phiên bản cụ thể, hãy quản lý version và location của công cụ ở bước cài đặt hoặc image. Sửa PATH trong startup file không chứng minh công cụ đúng version.

## 17. Cron, scheduler và service manager

Một scheduler có thể chạy job **không tương tác**, nhưng không phải tất cả đều khởi chạy Bash. Cron trên nhiều hệ dùng <code>/bin/sh</code> theo mặc định; service manager có thể chạy executable **trực tiếp**, không qua shell.

### 17.1. Cron và việc chọn shell

Ví dụ ở mức ý tưởng về cấu hình cron:

~~~text
SHELL=/bin/bash
BASH_ENV=/absolute/trusted/init.bash
0 2 * * * /absolute/path/to/job.sh
~~~

Kết quả phụ thuộc cron implementation, executable thực tế, shebang của <code>job.sh</code>, environment và quyền đọc file. Nếu cron gọi <code>sh</code> không phải Bash, BASH_ENV không tự có hiệu lực cho shell đó.

Nếu cần Bash, hãy chỉ định rõ executable và đảm bảo đường dẫn startup đã chuẩn bị trong môi trường runner. Đừng coi crontab giống một Bash terminal tương tác.

### 17.2. Service manager không mặc định tạo Bash

~~~text
service manager -> my_server (không phải Bash)
~~~

Nếu <code>my_server</code> được khởi chạy trực tiếp, việc có BASH_ENV trong environment **không khiến server đọc file Bash**. Chỉ khi một **process Bash** sau đó được khởi chạy và đủ điều kiện, cơ chế BASH_ENV mới được áp dụng.

### 17.3. Không dùng lệnh terminal trong startup cho cron

~~~bash
# Khong nen dat trong BASH_ENV cua cron:
stty sane
read -r -p 'Continue? ' answer
~~~

Cron/CI thường không có controlling terminal; <code>stty</code> có thể báo lỗi, còn <code>read</code> có thể nhận EOF, đọc nhầm dữ liệu hoặc chờ vô hạn. Mọi đầu vào cần thiết nên được truyền rõ từ scheduler/launcher.

## 18. Docker/container: environment và shell trong image

BASH_ENV không tự có tác dụng chỉ vì container có một biến môi trường:

- Image có thể có <code>/bin/sh</code> nhưng không có Bash.
- Dạng **shell-form** của container command có thể dùng <code>/bin/sh -c</code> theo cấu hình image/platform.
- Dạng **exec-form** khởi chạy executable được chỉ định, không nhất thiết có shell trung gian.
- Path BASH_ENV phải tồn tại **bên trong filesystem của container**, không chỉ ở host.
- Entry point/launcher có thể lọc hoặc thay đổi environment, và Bash còn có những quy tắc startup mode riêng.

Một Dockerfile **chỉ để minh họa**:

~~~dockerfile
# Gia dinh image co Bash va file startup da duoc chuan bi tin cay.
ENV BASH_ENV=/opt/app/config/noninteractive-init.bash
CMD ["/bin/bash", "/opt/app/scripts/serve.sh"]
~~~

Nếu triển khai thật, cần đảm bảo startup file và script được đưa vào image, có owner/quyền phù hợp, không lưu secret trực tiếp trong layer, và xác minh Bash được gọi đúng chế độ. Đây không phải Dockerfile đầy đủ.

### 18.1. ENV trong image có phạm vi rộng

Đặt BASH_ENV trong Dockerfile làm nhiều Bash con của container có thể **kế thừa và nạp cùng file**; kể cả worker hoặc Bash được mở để debug.

Nếu chỉ một bước cần BASH_ENV, cân nhắc đặt tại **launcher của bước đó** thay vì cấu hình toàn image. Điều này tránh những side effects khó nhận ra khi Bash được spawn nhiều lần.

### 18.2. BASH_ENV không giải quyết vấn đề PID 1

BASH_ENV kiểm soát startup file Bash. Nó không tự xử lý SIGTERM forwarding, zombie reaping, restart hoặc health check của container. Khi server là process chính, vẫn cần entrypoint/supervisor được thiết kế đúng.

## 19. Windows, WSL, Git Bash và PowerShell

### 19.1. PowerShell không đọc BASH_ENV như Bash

PowerShell có cơ chế profile riêng. Một process PowerShell **không tự thực thi file BASH_ENV**; nhưng nếu nó khởi chạy Bash và truyền environment, **Bash con** có thể nạp file.

Ví dụ trên host có Bash trong PATH:

~~~powershell
# Chi dung khi biet bien BASH_ENV chua duoc set truoc do.
$env:BASH_ENV = '/absolute/path/visible/to/bash/init.bash'
bash -c 'printf "Bash child started\n"'
Remove-Item Env:BASH_ENV
~~~

Trong một session có cấu hình thật, hãy **lưu và khôi phục giá trị BASH_ENV ban đầu** thay vì xóa. Đường dẫn phải theo cú pháp Bash nhận được, không chỉ cú pháp Windows/PowerShell.

### 19.2. WSL cần đường dẫn theo Linux environment

Khi Bash chạy trong WSL, file startup cần có đường dẫn Bash **trong distribution**:

~~~bash
BASH_ENV='/home/user/project/init.bash' bash -c 'printf "ready\n"'
~~~

Một path <code>C:\...</code> không mặc nhiên dùng được nguyên văn trong Bash WSL. Biến từ Windows host không tự truyền nguyên vẹn qua mọi lớp WSL launcher. Khi cần chắc chắn, thiết lập/kiểm tra BASH_ENV trong chính environment Linux của lệnh Bash.

### 19.3. Git Bash/MSYS có cách xử lý path khác WSL

Git Bash vẫn có cơ chế BASH_ENV của Bash, nhưng lớp tương thích Windows/MSYS có cách phân giải đường dẫn, chương trình native, filesystem permissions và PATH khác WSL. Không copy path của Linux distro vào Git Bash mà không kiểm thử.

### 19.4. Khi PowerShell gọi Bash, hỏi bốn điều

1. Lệnh <code>bash</code> trong PATH đang trỏ tới Git Bash, WSL wrapper hay chương trình nào?
2. BASH_ENV là biến environment trong process launcher hay chỉ một biến PowerShell thông thường?
3. Giá trị BASH_ENV là path **Bash đó** đọc được?
4. Có lớp SSH, WSL, container hoặc runner nào lọc/thay environment không?

BASH_ENV cũng không giải quyết hết khác biệt về argument passing, native quoting và encoding giữa Windows PowerShell 5.1 với PowerShell 7. Những vấn đề đó cần kiểm thử theo runtime.

## 20. Chẩn đoán: vì sao BASH_ENV không được nạp?

### 20.1. Xác minh đúng Bash và mode

~~~bash
bash -c '
    printf "BASH_VERSION=%s\n" "$BASH_VERSION"
    printf "flags=%s\n" "$-"
    printf "BASH_ENV=<%s>\n" "${BASH_ENV-}"
'
~~~

<code>$-</code> chứa <code>i</code> nếu Bash hiện tại interactive. <code>BASH_VERSION</code> giúp kiểm chứng process thật dùng Bash. Nhưng probe chạy **sau** startup; nếu startup file tự đổi BASH_ENV, giá trị in ra có thể khác giá trị ban đầu do launcher truyền.

### 20.2. Kiểm tra export ở launcher

~~~bash
printf 'Shell BASH_ENV=<%s>\n' "${BASH_ENV-}"
export -p | grep 'BASH_ENV'
~~~

Dòng đầu chỉ chứng minh shell có giá trị; dòng sau có thể cho biết biến có được export. Không ghi toàn bộ <code>env</code>/<code>export -p</code> lên CI log có secrets.

### 20.3. Xem file tồn tại và đọc được

~~~bash
init='/absolute/trusted/path/init.bash'

if [[ -f $init && -r $init ]]; then
    printf 'Startup file appears readable\n'
else
    printf 'Missing/unreadable init: %s\n' "$init" >&2
fi
~~~

Kiểm tra <code>-r</code> không xác minh được đầy đủ tính an toàn owner/permission của các thư mục cha, symlink hoặc race. Trong job đặc quyền, file và đường dẫn phải được quản lý từ launcher đáng tin.

### 20.4. Thí nghiệm startup tối thiểu và đối chiếu log

Trong một môi trường thử nghiệm do bạn kiểm soát:

~~~bash
lab_dir=$(mktemp -d) || exit 1

cat > "$lab_dir/init.bash" <<'BASH_INIT'
printf 'Loaded in BASHPID=%s\n' "$BASHPID" >&2
BASH_INIT

BASH_ENV="$lab_dir/init.bash" bash -c 'printf "Main command\n"'
~~~

Nếu thấy <code>Loaded...</code> trên stderr và <code>Main command</code> trên stdout, Bash đã nạp startup trong ca thử. Nếu không, hãy kiểm tra mode, stderr, privileged/sh/POSIX và cách environment đi qua launcher.

### 20.5. Nếu file được nạp nhưng kết quả vẫn sai

Hãy kiểm tra:

- Có <code>return</code> quá sớm hoặc điều kiện chặn non-interactive code?
- Có <code>exit</code>, lỗi parse hoặc <code>set -e</code> làm ngừng giữa startup?
- Hàm/biến được tạo trong nhánh điều kiện không chạy?
- Script chính tự ghi đè biến/hàm được nạp?
- Nested Bash có nạp lại file nhiều lần?
- PATH trỏ tới executable khác tên hoặc đang có alias/function cùng tên?
- Working directory hoặc mount path có khác local?

### 20.6. Chỉ trace trong môi trường an toàn

<code>bash -x</code> hoặc <code>set -x</code> có thể in những lệnh và giá trị đã mở rộng lên stderr, gồm cả credentials. Không kích hoạt xtrace trong CI chứa secrets rồi sao chép log công khai. Dùng dữ liệu thử không nhạy cảm và chỉ lưu phần chẩn đoán cần thiết.
## 21. Bảng lỗi thường gặp: xác định đúng nguyên nhân

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng kiểm tra |
| --- | --- | --- |
| Bash con không thấy hàm định nghĩa trong <code>~/.bashrc</code> | Bash con là non-interactive, không tự nạp .bashrc | Dùng hàm từ BASH_ENV tin cậy hoặc source rõ khi thích hợp |
| Đã set BASH_ENV nhưng Bash con không nạp | Biến chưa export hoặc không được launcher truyền | Kiểm tra assignment/export ở process tạo Bash |
| BASH_ENV chỉ là tên file, không tìm thấy | Tên tương đối và working directory khác; PATH không dùng để tìm file | Dùng đường dẫn tuyệt đối đã xác minh |
| Script chạy dưới <code>sh</code> nhưng BASH_ENV không hoạt động | Shell thật không phải Bash-mode tương ứng | Kiểm tra executable và shebang |
| Lệnh có <code>bash --posix</code> cho kết quả khác | Quy tắc startup/mode khác Bash thông thường | Không phụ thuộc extension BASH_ENV ở chế độ POSIX |
| <code>bash -i</code> đọc config khác <code>bash -c</code> | Interactive startup khác non-interactive | Xem cờ <code>$-</code> và .bashrc/profile |
| Đặt <code>--norc</code> mà vẫn có side effect startup | <code>--norc</code> không phải công tắc tắt BASH_ENV | Kiểm tra environment BASH_ENV riêng |
| CI có log dư trước JSON | Startup file in stdout | Không in stdout từ BASH_ENV; log có điều kiện sang stderr |
| Pipeline có exit status khác local | Startup cài <code>pipefail</code>/<code>set -e</code> | Kiểm tra shell options và lỗi từng chặng |
| Nhiều bản sao thư mục ở đầu PATH | Nested Bash nạp file và prepend PATH liên tục | Dùng kiểm tra component hoặc chuyển setup về launcher |
| Job chậm dù mã chính rất ngắn | Startup chạy external tools, network hoặc logic nặng mỗi Bash con | Đo số lần spawn và chi phí init |
| Hàm có trong init nhưng script vẫn báo command not found | Có nhánh không được thực hiện, lỗi startup, hoặc shell khác | Probe file init tối thiểu, đọc stderr |
| Alias có tồn tại nhưng không được mở rộng | Non-interactive Bash thường tắt <code>expand_aliases</code> | Dùng function/executable thay alias |
| Cron báo <code>stty</code> lỗi | Không có FD terminal | Bỏ cấu hình tương tác khỏi BASH_ENV |
| Remote SSH có hành vi khác local | Remote daemon/login shell và startup files khác | Probe executable/mode/environment phía remote |
| Bash trong container không thấy file | Đường dẫn chỉ có trên host hoặc image dùng sh | Kiểm tra path trong container và shell thực |
| Job sudo không nhận BASH_ENV | Environment filtering/privileged mode | Dùng cấu hình được quản trị viên cho phép |
| Script chạy được nhưng toolchain sai version | PATH trong init ưu tiên executable khác | Dùng <code>type -a</code> và pin toolchain |
| Xtrace làm lộ dữ liệu nhạy cảm | Startup bật <code>set -x</code> | Tắt trace, thu log tối thiểu không secret |
| Cùng PID không đổi dù config “đã chạy” | File init được source trong Bash đang khởi động | Không đòi một process riêng chỉ cho BASH_ENV |

### 21.1. Điều tra theo thứ tự nào?

Một quy trình hiệu quả:

1. **Xác định binary/mode:** ai gọi Bash, có <code>sh</code>, <code>--posix</code>, <code>-i</code>, login hay privileged?
2. **Kiểm tra environment từ parent:** biến đã được export/truyền cho Bash con chưa?
3. **Kiểm tra filename:** file có tồn tại và đọc được tại đúng filesystem/cwd của Bash không?
4. **Đảm bảo file tin cậy:** owner, quyền ghi và đường dẫn không bị kiểm soát bởi bên khác.
5. **Thử startup tối thiểu:** in một dấu mốc vào stderr, không phụ thuộc toolchain hay network.
6. **Kiểm tra script chính:** hàm, biến, PATH, cờ shell và status có như kỳ vọng?
7. **Kiểm tra nested shell:** một script có tạo nhiều Bash con làm init chạy lặp?
8. **Kiểm tra output:** startup có in text làm hỏng JSON/log hay không?
9. **Kiểm tra nền tảng:** container, SSH, WSL, Git Bash và CI runner có cùng environment không?
10. **Chỉ bật trace khi được phép:** không lộ secrets, không sửa dotfiles/cấu hình toàn máy khi chưa rõ nguyên nhân.

## 22. Bài tập tự kiểm tra kèm đáp án định hướng

### Bài 1. BASH_ENV chỉ dùng cho trường hợp nào?

Giả sử bạn khai báo <code>~/.bashrc</code> có một function và sau đó gọi:

~~~bash
bash -c 'my_function'
~~~

**Câu hỏi:** vì sao nó có thể báo <code>command not found</code>? BASH_ENV có thể giúp không?

**Đáp án:** Bash non-interactive thông thường không tự nạp <code>~/.bashrc</code>. Nếu một file BASH_ENV tin cậy định nghĩa hàm, nó có thể được Bash con nạp trước khi chạy <code>-c</code>. Cần chắc chắn BASH_ENV được truyền trong environment.

### Bài 2. Gán biến shell hay export?

~~~bash
BASH_ENV='/trusted/init.bash'
bash -c 'printf "running\n"'
~~~

**Câu hỏi:** liệu Bash con có chắc nhận BASH_ENV không?

**Đáp án:** không. Nếu biến chưa có thuộc tính export, gán trong shell cha không tự đưa nó vào environment của child. Dùng assignment cho đúng một command hoặc <code>export BASH_ENV=...</code> khi chủ ý áp cho các child tiếp theo.

### Bài 3. PATH có tìm BASH_ENV không?

~~~bash
PATH='/opt/tools:/usr/bin:/bin'
BASH_ENV='my-startup.bash' bash -c ':'
~~~

**Câu hỏi:** Bash có tự tìm <code>my-startup.bash</code> trong <code>/opt/tools</code> không?

**Đáp án:** không. Giá trị BASH_ENV là startup filename; Bash không tìm nó qua PATH. Dùng đường dẫn tuyệt đối để rõ ràng và an toàn.

### Bài 4. Startup có được sửa shell cha?

File khởi tạo chứa:

~~~bash
export LESSON_FLAG='yes'
cd /tmp
~~~

**Câu hỏi:** sau khi Bash con hoàn tất, caller có tự đổi <code>PWD</code> thành <code>/tmp</code> hoặc có <code>LESSON_FLAG</code> chưa?

**Đáp án:** không tự động. Các lệnh chạy trong Bash con ảnh hưởng chính môi trường của nó và những child được tạo về sau. Parent không nhận lại environment/cwd từ child.

### Bài 5. Nested Bash có thể nạp mấy lần?

~~~bash
BASH_ENV='/trusted/init.bash' bash -c '
    printf "outer\n"
    bash -c "printf inner"
'
~~~

**Câu hỏi:** nếu cả hai Bash đều chạy non-interactive Bash mode và kế thừa biến, init có thể được nạp bao nhiêu lần?

**Đáp án:** thường **hai lần**: một lần khi Bash ngoài khởi động, một lần khi Bash trong khởi động. Mỗi process Bash mới đọc file theo điều kiện của nó.

### Bài 6. Alias và non-interactive Bash

Startup file có:

~~~bash
alias gs='git status'
~~~

**Câu hỏi:** script chính có chắc chạy <code>gs</code> được không?

**Đáp án:** không. Bash không tương tác thường tắt alias expansion; ngay cả khi bật, còn có các quy tắc parse theo thời điểm. Dùng function hoặc executable rõ ràng trong automation.

### Bài 7. JSON bị lỗi dù script chính hợp lệ

BASH_ENV in:

~~~bash
printf 'Init completed\n'
~~~

Script chính in:

~~~bash
printf '{"ok":true}\n'
~~~

**Câu hỏi:** output tổng có phải một JSON document hợp lệ không?

**Đáp án:** không, nếu cả hai cùng ghi stdout; dòng init xuất hiện trước JSON. BASH_ENV nên im lặng trên stdout. Chỉ ghi chẩn đoán sang stderr khi được yêu cầu.

### Bài 8. Bash --norc có tắt BASH_ENV không?

**Câu hỏi:** có thể coi <code>bash --norc -c ...</code> là chắc chắn không nạp startup file BASH_ENV không?

**Đáp án:** không. <code>--norc</code> điều khiển nạp <code>~/.bashrc</code> trong ngữ cảnh tương ứng, không thay cho việc kiểm soát environment BASH_ENV.

### Bài 9. Cron chạy bằng sh

Cron gọi <code>/bin/sh</code> để thực thi một dòng job, nhưng người viết chỉ đặt biến BASH_ENV.

**Câu hỏi:** tại sao những function Bash không có sẵn?

**Đáp án:** BASH_ENV không phải startup mechanism chung của <code>sh</code>. Cần xác minh shell thực của job và gọi Bash có chủ đích nếu bài toán yêu cầu Bash.

### Bài 10. Một init file không đáng tin

Một job đặc quyền nhận BASH_ENV trỏ tới file trong thư mục contributor có quyền ghi.

**Câu hỏi:** đây chỉ là lỗi PATH hay có vấn đề bảo mật?

**Đáp án:** đó là nguy cơ thực thi **shell code không đáng tin trước script chính**. Cần kiểm soát environment từ launcher, file/dir ownership và privilege boundary, không chỉ thay PATH trong script.

### Bài 11. Cấu hình trong PowerShell có tự áp cho Bash trên WSL không?

**Câu hỏi:** đặt <code>$env:BASH_ENV</code> bằng đường dẫn Windows có đảm bảo Bash WSL sẽ đọc đúng file không?

**Đáp án:** không. WSL có environment và cú pháp path Linux; lớp launcher có quy tắc truyền biến riêng. Thiết lập/kiểm tra trực tiếp trong process Bash đang chạy và dùng đường dẫn mà Bash đó đọc được.

### Bài 12. Cái nào nên nằm trong BASH_ENV?

Phân loại bốn hành động: định nghĩa function ghi log stderr; chạy interactive password prompt; thêm thư mục tool tin cậy vào PATH theo cách không lặp; tải một script mới qua network rồi chạy.

**Đáp án:** function logging và PATH được kiểm soát có thể phù hợp nếu thật sự dùng chung. Prompt tương tác không phù hợp non-interactive startup; tự tải rồi chạy mã network ở mỗi Bash startup là rủi ro bảo mật/độ ổn định.

### Bài 13. Exit status bị đổi bất ngờ

BASH_ENV bật <code>set -o pipefail</code>, còn script chính có:

~~~bash
false | true
printf 'status=%s\n' "$?"
~~~

**Câu hỏi:** vì sao status có thể khác với cùng script không dùng BASH_ENV?

**Đáp án:** <code>pipefail</code> làm pipeline phản ánh lỗi của chặng trước, trong khi mặc định Bash thường lấy status chặng cuối. Script cần biết và kiểm thử shell options mà nó dựa vào.

### Bài 14. Nhầm dấu hiệu có file với quyền sở hữu

**Câu hỏi:** <code>[[ -r $BASH_ENV ]]</code> có đủ đảm bảo file startup an toàn không?

**Đáp án:** không. Khả năng đọc không chứng minh file/đường dẫn được người đáng tin quản lý; cần kiểm tra ownership, quyền ghi, các thư mục cha, symlink và các privilege/race risks ở mức thích hợp.
## 23. Tình huống tổng hợp: cấu hình Bash con cho bước tạo báo cáo CI

Một pipeline cần tạo báo cáo machine-readable. Yêu cầu:

- Script chính cần dùng một function logging dùng chung.
- Không muốn source <code>~/.bashrc</code> của CI runner.
- Không muốn startup file in dòng log vào **stdout** của JSON.
- BASH_ENV chỉ được truyền cho một Bash child trong bước tạo báo cáo.
- Kết quả lỗi cần trở về CI, không bị che bởi các lệnh in log.
- Mã startup và script chính phải nằm trong thư mục kiểm thử kiểm soát được.

### 23.1. Một ví dụ Bash tự chứa để thử nghiệm

~~~bash
#!/usr/bin/env bash

# Thuc hanh tren Linux/macOS co Bash va mktemp -d.
lab_dir=$(mktemp -d) || exit 2
init_file="$lab_dir/init.bash"
main_file="$lab_dir/report.sh"
out_file="$lab_dir/report.json"
err_file="$lab_dir/report.stderr"

cleanup() {
    # Chi xoa cac file do bai thuc hanh nay tao.
    rm -f -- "$init_file" "$main_file" "$out_file" "$err_file"
    rmdir -- "$lab_dir" 2>/dev/null || true
}
trap cleanup EXIT

cat > "$init_file" <<'BASH_INIT'
# Chay trong Bash child, truoc main script.
project_note() {
    printf '[project] %s\n' "$*" >&2
}
PROJECT_REPORT_MODE='demo'
BASH_INIT

cat > "$main_file" <<'BASH_MAIN'
#!/usr/bin/env bash
project_note "Starting report; mode=$PROJECT_REPORT_MODE"

# Chi co du lieu nghiep vu tren stdout.
printf '{"ok":true,"source":"bash"}\n'
BASH_MAIN

# BASH_ENV chi co hieu luc voi Bash child nay va descendants
# neu descendants ke thua environment.
if BASH_ENV="$init_file" bash "$main_file" \
      > "$out_file" 2> "$err_file"; then
    child_rc=0
else
    child_rc=$?
fi

printf 'Child status=%s\n' "$child_rc"
printf '%s\n' '--- stdout (report) ---'
cat "$out_file"
printf '%s\n' '--- stderr (startup log) ---'
cat "$err_file"

if (( child_rc != 0 )); then
    exit "$child_rc"
fi
~~~

Trong trường hợp Bash non-interactive thông thường, output mà script minh họa in ra qua chương trình điều phối có thể giống:

~~~text
Child status=0
--- stdout (report) ---
{"ok":true,"source":"bash"}
--- stderr (startup log) ---
[project] Starting report; mode=demo
~~~

**Đừng nhầm output của launcher với output report:** riêng file <code>report.json</code> chỉ chứa dòng JSON do script chính tạo. Màn hình hiển thị thêm header vì **launcher** đang trình diễn cách tách các stream. Trong CI thật, artifact JSON nên được công bố riêng sau khi có kiểm tra hợp lệ.

### 23.2. Điều gì chứng minh BASH_ENV đã được nạp?

Script chính dùng function <code>project_note</code> và biến <code>PROJECT_REPORT_MODE</code> **mà không tự định nghĩa**. Chúng được tạo trong Bash child khi file BASH_ENV được đọc trước main script.

Để đối chiếu, thử gọi Bash con tương tự với <code>BASH_ENV=</code>; khi không có nguồn định nghĩa khác, function <code>project_note</code> sẽ không tồn tại. Kết quả script có thể in lỗi lên stderr nhưng vẫn trả status 0 nếu câu lệnh cuối cùng <code>printf</code> thành công — minh họa vì sao cần kiểm thử **tính đúng của output** và cách script xử lý lỗi, không chỉ exit status.

### 23.3. Vì sao ví dụ chưa phải một hệ thống CI production?

- <code>mktemp -d</code> tạo thư mục tạm, nhưng ví dụ không áp policy lưu report sau khi script kết thúc: cleanup xóa file tạm như bài thực hành.
- Kết quả JSON chỉ là chuỗi cố định, chưa có **schema validation**.
- File startup chưa được quản trị từ image/repository tin cậy hoặc kiểm tra ownership tại privilege boundary.
- Không có timeout/cancellation/supervision của worker phức tạp.
- Khi có nhiều worker đồng thời, cần thiết kế tên file, lifecycle và output riêng.
- Những chương trình trong startup file có thể tạo side effects hoặc làm log có dữ liệu nhạy cảm nếu không được review.

Đối với CI thật, chuẩn bị file startup tin cậy trước, khởi chạy Bash với phạm vi BASH_ENV tối thiểu, thu status, xác minh artifact rồi mới công bố. Nếu cần chia sẻ chỉ một cấu hình đơn giản, đôi khi **export một biến environment hoặc dùng tham số rõ ràng** dễ hiểu hơn tạo một startup script được tự động source.

## 24. Checklist triển khai BASH_ENV

1. **Xác định Bash thực tế:** process được chạy bằng <code>bash</code>, <code>sh</code>, PowerShell hay một executable không phải shell?
2. **Xác định mode:** non-interactive Bash thông thường, interactive, login, POSIX hoặc privileged?
3. **Biết startup được nạp lúc nào:** trước nội dung <code>-c</code> hoặc script chính, không phải sau khi script đã chạy.
4. **Phân biệt <code>BASH_ENV</code> với <code>~/.bashrc</code>:** file tương tác không được ngầm mang vào CI.
5. **Truyền biến qua environment:** dùng assignment chỉ cho một lệnh hoặc <code>export</code> có chủ đích.
6. **Dùng đường dẫn tuyệt đối tin cậy:** không mong Bash tìm startup file qua PATH.
7. **Kiểm tra ownership và quyền ghi:** file BASH_ENV là **shell code thực thi**.
8. **Giảm phạm vi:** tránh global BASH_ENV trên mọi job nếu chỉ một bước cần.
9. **Không prompt hoặc phụ thuộc TTY:** không để startup chờ input trong cron/CI.
10. **Không ghi stdout:** output dữ liệu chính phải sạch, log chẩn đoán có điều kiện sang stderr.
11. **Không tự đổi cwd:** script chính có thể dùng path tương đối.
12. **Không tự đổi shell options của mọi script:** <code>set -e/-u</code>, <code>pipefail</code> cần hợp đồng rõ.
13. **Hạn chế alias:** function/executable thường dễ kiểm thử hơn trong Bash non-interactive.
14. **Đặt PATH có kiểm soát:** tránh thư mục không tin cậy, tránh prepend trùng lặp.
15. **Không tự tải/chạy mã network khi startup:** giảm rủi ro supply chain.
16. **Dự phòng nested Bash:** nhiều process có thể nạp startup file nhiều lần.
17. **Hiểu những khác biệt OS:** cron, SSH, container, WSL, Git Bash và PowerShell không có cùng startup environment.
18. **Không dựa BASH_ENV trong privilege boundary không cho phép:** để launcher tin cậy chọn startup file.
19. **Kiểm tra version và options:** <code>BASH_VERSION</code>, <code>$-</code>, <code>shopt</code>, <code>set -o</code> khi cần.
20. **Test ca không có file/mất quyền đọc:** cần thông báo lỗi và status phù hợp, không mặc định im lặng.
21. **Test ca không có BASH_ENV:** script có hành vi dự kiến khi biến unset/rỗng.
22. **Test stdout/stderr riêng:** không để banner/debug làm hỏng JSON/CSV.
23. **Kiểm tra exit code của script chính:** không để log/cleanup che mã lỗi.
24. **Không log secrets:** xtrace, dump env và status report đều cần kiểm soát.
25. **Ưu tiên cấu hình tường minh nếu đơn giản hơn:** BASH_ENV hữu ích nhưng không phải lựa chọn mặc định cho mọi script.

---

**Ghi nhớ:** <code>BASH_ENV</code> là cơ chế startup **đặc thù của Bash ở những chế độ không tương tác phù hợp**. Khi biến này được truyền qua environment, Bash có thể đọc và thực thi file được chỉ định **trước** <code>bash -c</code> hoặc script chính; nó **không tìm file qua PATH**. Những lệnh trong file khởi tạo làm thay đổi **môi trường của Bash mới**, không tự sửa shell cha, và có thể chạy lại ở **mỗi Bash con** kế thừa biến. Đừng nhầm BASH_ENV với <code>~/.bashrc</code>, <code>ENV</code> của shell tương thích POSIX, hoặc profile PowerShell. Trong automation/CI, hãy dùng một file ngắn, không tương tác, không ghi stdout, có đường dẫn và quyền sở hữu tin cậy; chủ động quản lý PATH, shell options, phạm vi biến và mã thoát. Khi hành vi local và CI khác nhau, xác định **đúng process, mode, environment và startup file** trước khi chỉnh script chính.