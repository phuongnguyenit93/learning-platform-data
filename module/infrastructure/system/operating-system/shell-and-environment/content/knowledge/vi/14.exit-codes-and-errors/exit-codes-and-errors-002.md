# Phân biệt dữ liệu trên stderr và trạng thái thất bại

## 1. Một chương trình ghi stderr có nhất thiết đã thất bại?

Không. Đây là một trong những nhầm lẫn phổ biến nhất khi viết shell script và pipeline tự động hóa.

Thử hai lệnh trong **Bash**:

~~~bash
bash -c 'printf "Canh bao: dung cau hinh mac dinh\n" >&2; exit 0'
printf 'Ma thoat cua lenh tren: %s\n' "$?"

bash -c 'exit 7'
printf 'Ma thoat cua lenh tren: %s\n' "$?"
~~~

Lệnh đầu **ghi thông báo vào stderr nhưng trả mã thoát 0**; lệnh thứ hai **không ghi gì nhưng trả mã thoát 7**. Như vậy:

- **Stderr** là một kênh dữ liệu/chẩn đoán.
- **Exit code** (mã thoát) là giá trị trạng thái kết thúc.
- Hai tín hiệu có liên quan trong nhiều công cụ, nhưng **không suy ra được tín hiệu này chỉ từ tín hiệu kia**.

Bài học thuộc chương **Mã thoát và lỗi** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, nơi bạn học làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và sự khác biệt giữa Bash với PowerShell. Hiểu đúng hai tín hiệu này giúp script phân loại cảnh báo/lỗi nghiệp vụ, ghi log sạch, trả trạng thái đúng cho CI và tránh kết luận sai rằng “có dòng đỏ là hỏng” hoặc “không thấy lỗi là thành công”.

Sau bài này, bạn có thể:

1. Phân biệt stdout, stderr và exit status ở cấp tiến trình.
2. Giải thích vì sao chương trình có thể ghi stderr khi thành công hoặc im lặng khi thất bại.
3. Chuyển hướng, lưu và kiểm tra ba tín hiệu mà không làm mất ranh giới dữ liệu.
4. Hiểu các tình huống đặc biệt của pipeline Bash, <code>PIPESTATUS</code> và <code>pipefail</code>.
5. Phân biệt <code>$?</code>/<code>$LASTEXITCODE</code>, native stderr và PowerShell error stream.
6. Viết wrapper Bash/PowerShell trả kết quả đáng tin cậy và tự kiểm tra bằng các ca thử có chủ đích.

## 2. Ba tín hiệu khác nhau của một lệnh

Trên hệ điều hành thông dụng, tiến trình làm việc với những file descriptor/luồng tiêu chuẩn:

| Tín hiệu | Định danh phổ biến trên Unix | Vai trò | Có phải “thất bại” không? |
| --- | --- | --- | --- |
| **stdin** | File descriptor 0 | Nguồn dữ liệu đầu vào | Không |
| **stdout** | File descriptor 1 | Đầu ra thông thường | Không |
| **stderr** | File descriptor 2 | Đầu ra chẩn đoán, lỗi, cảnh báo hoặc tiến độ | **Không nhất thiết** |
| **Exit status** | Giá trị kết thúc tiến trình | Báo kết quả theo hợp đồng của chương trình | **Phải đọc và diễn giải riêng** |

~~~mermaid
flowchart LR
    I["stdin / fd 0"] --> P["Chương trình đang chạy"]
    P --> O["stdout / fd 1: dữ liệu"]
    P --> E["stderr / fd 2: chẩn đoán"]
    P --> S["Exit status: mã khi kết thúc"]
    O --> D["File / pipeline / terminal"]
    E --> L["Terminal / log lỗi"]
    S --> C["Shell / caller / CI"]
~~~

**Không nên lẫn lộn** một luồng byte được ghi trong khi chương trình chạy với một giá trị trạng thái được nhận khi chương trình đã kết thúc.

Một tiến trình có thể tạo nhiều kilobyte stderr, nhưng status vẫn bằng 0. Ngược lại, một chương trình có thể hoàn thành với mã 1, 2 hoặc 7 mà không ghi bất kỳ byte nào ra stderr.

### 2.1. Stderr là “chẩn đoán”, không phải bộ phân loại tuyệt đối

Các lý do hợp lệ khiến chương trình ghi stderr nhưng vẫn thành công:

- Thông báo **warning** về tính năng sắp ngừng hỗ trợ.
- Thông báo tiến độ khi tải dữ liệu, giải nén, build hoặc chuyển đổi định dạng.
- Thông tin phiên bản, debug hoặc log chi tiết theo quy ước riêng của chương trình.
- Một lỗi của phần tử không bắt buộc nhưng chương trình có thể khôi phục, và chính sách kết quả vẫn là thành công.
- Công cụ lựa chọn stderr nhằm giữ **stdout sạch để máy khác parse**.

Ngược lại, mã thoát khác 0 nhưng stderr rỗng có thể là do chương trình:

- Được viết theo hợp đồng “mã 1 = không tìm thấy kết quả”.
- Báo trạng thái qua exit code mà không có thông điệp.
- Gặp lỗi trước khi in thông báo.
- Đã redirect stderr sang file khác hoặc <code>/dev/null</code>.
- Bị hệ điều hành dừng bởi tín hiệu hay bị hủy bên ngoài, tùy nền tảng và chương trình.

### 2.2. Một bảng chân trị để không kết luận vội

| Có dữ liệu stderr? | Exit code | Diễn giải hợp lý |
| --- | --- | --- |
| Không | 0 | Thường thành công theo hợp đồng của chương trình |
| Có | 0 | Thành công **có thông báo chẩn đoán/cảnh báo**, hoặc công cụ có quy ước khác |
| Không | Khác 0 | Thất bại hoặc trạng thái đặc biệt theo hợp đồng, dù không thấy thông báo |
| Có | Khác 0 | Có chẩn đoán và trạng thái khác 0; cần xem **nghĩa của mã** |

Bảng này không quyết định **nghiệp vụ** đã thành công hay chưa. Ví dụ một lệnh tìm kiếm trả 1 khi không có kết quả có thể là kết quả hợp lệ của một câu hỏi, nhưng lại là thất bại nếu pipeline yêu cầu phải có ít nhất một kết quả.

## 3. Exit code là một hợp đồng, không phải phép đo từ stderr

Theo quy ước thường gặp ở Unix và nhiều ứng dụng dòng lệnh:

- Mã **0** biểu thị thành công.
- Mã **khác 0** biểu thị không thành công hoặc trạng thái cần xử lý.
- **Ý nghĩa cụ thể** của mã 1, 2, 3… do chương trình quy định.

Ví dụ một ứng dụng có thể phân loại:

| Mã giả định | Ý nghĩa do ứng dụng tự đặt |
| --- | --- |
| 0 | Tác vụ thành công |
| 1 | Không tìm thấy dữ liệu |
| 2 | Dữ liệu đầu vào không hợp lệ |
| 3 | Không thể kết nối dịch vụ |

Đây chỉ là **ví dụ về hợp đồng**, không phải bảng mã thống nhất cho mọi chương trình.

Trong Bash, mã thoát của tiến trình thường được quan sát trong phạm vi 0–255; shell có quy tắc chuyển đổi khi một chương trình kết thúc bằng tín hiệu. Với các tín hiệu trên Unix, Bash thường báo giá trị lớn hơn 128, nhưng không nên suy luận một giá trị cố định mà không biết nền tảng và cách shell biểu diễn.

Trong PowerShell, một native process có thể trả mã thoát riêng và thường được kiểm tra qua <code>$LASTEXITCODE</code>. Khi có một giao thức exit code dành cho CI, hãy theo hợp đồng ứng dụng thay vì tìm chữ “ERROR” trong text.

## 4. Bash: chứng minh bốn trường hợp độc lập

Ví dụ tự chứa dưới đây không cần tạo file hay cài chương trình ngoài Bash. Chạy trong Bash; các dấu nháy đơn giữ đoạn mã của Bash con khỏi bị Bash cha nội suy.

~~~bash
printf 'Case A: khong stderr, exit=0\n'
bash -c 'exit 0'
printf 'status=%s\n\n' "$?"

printf 'Case B: co stderr, exit=0\n'
bash -c 'printf "warning only\n" >&2; exit 0'
printf 'status=%s\n\n' "$?"

printf 'Case C: khong stderr, exit=9\n'
bash -c 'exit 9'
printf 'status=%s\n\n' "$?"

printf 'Case D: co stderr, exit=9\n'
bash -c 'printf "fatal problem\n" >&2; exit 9'
printf 'status=%s\n' "$?"
~~~

Kết quả trạng thái là **0, 0, 9, 9** theo thứ tự; dữ liệu stderr chỉ xuất hiện ở case B và D. Bất kể terminal tô màu các dòng ra sao, màu sắc không định nghĩa exit status.

### 4.1. Vì sao không nên “grep ERROR trong stderr” để quyết định thành công?

Một script kiểu sau có thể sai:

~~~bash
# Mau thiet ke khong nen ap dung:
# some_tool 2> errors.log
# if [[ -s errors.log ]]; then
#   printf 'Failed\n'
# fi
~~~

Vì file stderr không rỗng có thể chỉ chứa thông báo progress hoặc warning. Ngược lại, một lỗi xảy ra không kèm thông báo sẽ bị bỏ lọt.

Cách đúng hơn là **ghi nhận status riêng**, giữ stderr làm ngữ cảnh chẩn đoán và áp chính sách nghiệp vụ cụ thể:

~~~bash
if some_tool --input './data.txt' 2> './tool.stderr.log'; then
    printf 'Tool returned success\n'
else
    rc=$?
    printf 'Tool exited with code %s\n' "$rc" >&2
fi
~~~

<code>some_tool</code> là chương trình minh họa. Lệnh thực tế chỉ chạy khi chương trình và file có tồn tại; thư mục chứa log phải ghi được.

## 5. Chuyển hướng trong Bash: tách kênh trước khi đánh giá

Các ký hiệu redirection trong Bash làm việc với file descriptor. Chúng **không đổi nghĩa của exit code** chỉ vì bạn đổi nơi ghi dữ liệu.

| Cú pháp | Tác dụng thông thường |
| --- | --- |
| <code>cmd > output.txt</code> | Ghi stdout sang file (ghi mới/ghi đè) |
| <code>cmd 2> error.txt</code> | Ghi stderr sang file |
| <code>cmd >> output.txt</code> | Nối thêm stdout |
| <code>cmd 2>> error.txt</code> | Nối thêm stderr |
| <code>cmd > output.txt 2> error.txt</code> | Ghi hai kênh vào hai file |
| <code>cmd > combined.txt 2>&1</code> | Ghi stdout vào file, rồi nối stderr tới cùng đích hiện tại |
| <code>cmd 2>/dev/null</code> | Bỏ dữ liệu stderr trên Unix; **không** tự xóa trạng thái lỗi |
| <code>cmd 2>&1 | consumer</code> | Gộp stderr của cmd vào stdout rồi truyền cả hai vào pipe |

Ví dụ thực nghiệm với file log ở thư mục hiện tại:

~~~bash
bash -c '
    printf "RESULT=42\n"
    printf "warning: fallback used\n" >&2
    exit 0
' > './stdout.log' 2> './stderr.log'

rc=$?
printf 'Exit code=%s\n' "$rc"
printf 'Stdout:\n'
cat -- './stdout.log'
printf 'Stderr:\n'
cat -- './stderr.log'
~~~

Kết quả: file <code>stdout.log</code> chứa <code>RESULT=42</code>, file <code>stderr.log</code> chứa dòng cảnh báo, và <code>rc</code> bằng 0. Đây là ví dụ có tác dụng ghi đè hai file; hãy chạy trong thư mục thử nghiệm, tránh dùng tên trùng với file cần giữ.

### 5.1. Thứ tự redirection có ý nghĩa

Hai lệnh Bash sau **không tương đương**:

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > './all.log' 2>&1
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > './only-stdout.log'
~~~

Ở lệnh đầu, Bash chuyển stdout tới <code>all.log</code>, rồi trỏ stderr tới **đích hiện tại** của stdout: cả hai kênh vào file.

Ở lệnh sau, Bash trỏ stderr tới **stdout ban đầu** (thường terminal), rồi mới chuyển stdout vào file. Vì vậy stderr vẫn có thể hiện ra terminal, trong khi file chỉ nhận stdout.

Thứ tự này liên quan cách Bash **sao chép file descriptor**, không liên quan việc chương trình trả mã thoát nào.

### 5.2. Redirect có thể thất bại trước khi lệnh chạy

Một điểm đặc biệt: nếu shell không thể mở file redirection, ví dụ đường dẫn output không tồn tại hoặc thiếu quyền ghi, lệnh có thể không được khởi chạy. Chính shell có thể in lỗi ra stderr và trả trạng thái khác 0.

Do đó, khi chẩn đoán, cũng cần xác định **lỗi do chương trình** hay **lỗi từ shell khi thiết lập luồng**. Quoting đường dẫn và kiểm tra quyền/thư mục đích là một phần của quy trình.

### 5.3. Không che lỗi bằng cách bỏ stderr

~~~bash
bash -c 'exit 7' 2>/dev/null
rc=$?
printf 'Still failed: %s\n' "$rc"
~~~

Ở Unix, lệnh này không in chẩn đoán, nhưng <code>rc</code> vẫn là 7. Cắt stderr chỉ thay đổi **khả năng quan sát**, không sửa kết quả tác vụ.

Việc bỏ hẳn stderr có thể phù hợp trong một số trường hợp được xác định, nhưng trong production nên cân nhắc giữ chẩn đoán ở log có chính sách bảo mật và vòng đời lưu trữ rõ ràng.

## 6. Pipeline: stdout đi qua dấu pipe, stderr thường đi riêng

Trong Bash:

~~~bash
producer | consumer
~~~

Về cơ bản, shell nối **stdout của producer** vào **stdin của consumer**. Stderr của producer thường **không tự vào pipe**, mà tiếp tục đi tới đích stderr của shell, trừ khi bạn chuyển hướng.

Ví dụ:

~~~bash
bash -c '
    printf "DATA\n"
    printf "WARNING\n" >&2
' | wc -l
~~~

<code>wc -l</code> đếm dòng trong stdout, nên thường in **1**. Dòng <code>WARNING</code> có thể hiện riêng ở terminal vì nó nằm trên stderr.

Khi thật sự muốn gộp hai kênh làm dữ liệu đầu vào:

~~~bash
bash -c '
    printf "DATA\n"
    printf "WARNING\n" >&2
' 2>&1 | wc -l
~~~

Lúc này <code>wc -l</code> thường đếm **2** dòng.

**Cảnh báo về dữ liệu:** sau khi gộp stdout/stderr, consumer không còn phân biệt được byte nào là dữ liệu nghiệp vụ, byte nào là chẩn đoán nếu giao thức không mang nhãn. Với CSV, JSON hoặc stream nhị phân, điều này có thể phá hỏng đầu ra.

### 6.1. Toán tử |& của Bash

Trong Bash, cú pháp:

~~~bash
producer |& consumer
~~~

là cách viết ngắn tương đương với việc nối **stdout và stderr** của producer sang pipe bằng cơ chế <code>2>&1</code> thích hợp. Nhưng phải chú ý thứ tự các redirection riêng có thể làm thay đổi kênh nào đến consumer.

Đừng dùng <code>|&</code> chỉ vì muốn phát hiện thất bại. Nó thay đổi **luồng dữ liệu**, không thay thế chính sách kiểm tra exit status.

### 6.2. Trộn hai kênh không bảo đảm thứ tự thông báo

Nếu stdout được buffer còn stderr được flush sớm, khi gộp cả hai vào một file/pipe bạn có thể thấy stderr xuất hiện trước stdout dù câu lệnh trong mã nguồn gọi ghi stdout trước.

Không lấy **thứ tự xuất hiện trên terminal hoặc log** làm bằng chứng chắc chắn về thứ tự sự kiện nếu hai kênh được ghi và buffer độc lập. Khi cần audit chính xác, nên gắn timestamp, sequence ID hoặc dùng logger tập trung có hợp đồng rõ.

## 7. Bash: lấy exit status ngay sau lệnh

Biến đặc biệt <code>$?</code> chứa trạng thái của lệnh hoặc pipeline **vừa hoàn tất** trong Bash. Nó được cập nhật khi shell thực hiện những lệnh kế tiếp.

~~~bash
bash -c 'exit 17'
rc=$?
printf 'Ma thoat: %s\n' "$rc"
~~~

Kết quả là 17.

**Lỗi thường gặp:**

~~~bash
bash -c 'exit 17'
printf 'Dang kiem tra...\n'
printf 'Status muon: %s\n' "$?"
~~~

Dòng cuối thường in 0 vì đang đọc trạng thái của <code>printf</code> trước đó, không còn là trạng thái của Bash con trả 17.

### 7.1. Dùng if để kiểm tra thành công và giữ mã lỗi

~~~bash
if bash -c 'exit 8'; then
    printf 'Success\n'
else
    rc=$?
    printf 'Failed with %s\n' "$rc" >&2
fi
~~~

Trong nhánh <code>else</code>, <code>$?</code> phản ánh trạng thái của điều kiện vừa thất bại nếu chưa có lệnh nào thay đổi nó.

### 7.2. Tránh lấy mã lỗi sau toán tử !

Cú pháp <code>!</code> đảo trạng thái logic của pipeline. Vì thế:

~~~bash
if ! bash -c 'exit 8'; then
    printf 'Not successful\n'
    # $? o day la trang thai da bi dao, khong phai 8.
fi
~~~

Khi muốn lấy **mã nguyên bản** của chương trình, hãy dùng dạng <code>if command; then ... else rc=$?; ... fi</code> hoặc lưu <code>rc</code> trực tiếp trước khi thực hiện phép đảo điều kiện.

### 7.3. exit và return

- <code>exit N</code> yêu cầu shell/script hoặc tiến trình thích hợp kết thúc với trạng thái N.
- <code>return N</code> dùng trong function hoặc một số ngữ cảnh sourced code để trả trạng thái cho caller.
- Một function Bash thường trả trạng thái của lệnh cuối nếu không có <code>return</code> tường minh.

~~~bash
check_item() {
    if [[ -z $1 ]]; then
        printf 'Missing item\n' >&2
        return 2
    fi

    printf 'Accepted: %s\n' "$1"
    return 0
}

if check_item 'demo'; then
    printf 'OK\n'
else
    rc=$?
    printf 'Reject: %s\n' "$rc" >&2
fi
~~~

Function có thể ghi stderr và trả 0 hoặc ghi stderr và trả mã lỗi, tùy hợp đồng. Trong ví dụ, thông điệp <code>Missing item</code> đi cùng trạng thái 2 do tác giả **chủ động lựa chọn**, chứ không phải vì ghi stderr khiến Bash tự đổi status.

## 8. Mã 1 không phải lúc nào cũng là “hệ thống hỏng”

Nhiều công cụ phân biệt **không có kết quả** với **lỗi kỹ thuật**.

Ví dụ <code>grep</code> phổ biến trên Unix:

| Exit status | Nghĩa thường gặp |
| --- | --- |
| 0 | Có ít nhất một dòng khớp |
| 1 | Không có dòng nào khớp |
| 2 hoặc mã lớn hơn tùy triển khai | Có lỗi đọc, cú pháp hoặc xử lý |

~~~bash
if grep -qF -- 'ERROR' './app.log'; then
    printf 'Tim thay ERROR\n'
else
    rc=$?
    if [[ $rc -eq 1 ]]; then
        printf 'Khong co dong ERROR\n'
    else
        printf 'grep loi: %s\n' "$rc" >&2
        exit "$rc"
    fi
fi
~~~

Lệnh này giả định file <code>app.log</code> tồn tại và tiện ích grep hỗ trợ <code>-q</code>, <code>-F</code>, <code>--</code>. Với chương trình khác, cần tham khảo hợp đồng mã thoát riêng.

**Điểm cần học:** nếu nhiệm vụ của bạn là “xem có lỗi trong log hay không”, việc <code>grep</code> trả 1 có thể có nghĩa “không có lỗi được ghi”, một tình huống **mong muốn**. Nếu nhiệm vụ là “phải tìm thấy ít nhất một kết quả”, mã 1 lại có thể làm job không đáp ứng yêu cầu.

Một công cụ khác như <code>diff</code> thường có quy ước “file giống nhau”, “file khác nhau” và “gặp lỗi” bằng các mã khác nhau. Đừng diễn giải tất cả mã khác 0 theo cùng một câu chữ.

## 9. Pipeline Bash có thể che lỗi của chặng trước

Trong Bash mặc định, exit status của pipeline thường là **mã thoát của chặng cuối** khi không bật <code>pipefail</code>.

~~~bash
false | true
printf 'Pipeline status mac dinh: %s\n' "$?"
~~~

Kết quả thông thường là 0 vì chặng cuối <code>true</code> thành công. Chặng đầu <code>false</code> đã thất bại mà pipeline vẫn báo 0.

### 9.1. Xem từng chặng với PIPESTATUS

Bash có mảng đặc biệt <code>PIPESTATUS</code> cho trạng thái các chặng của foreground pipeline gần nhất:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Stage 1: %s\n' "${codes[0]}"
printf 'Stage 2: %s\n' "${codes[1]}"
~~~

Kết quả thường là 1 và 0.

**Phải sao chép <code>PIPESTATUS</code> ngay** sau pipeline; nếu bạn chạy <code>echo</code>, <code>printf</code> hoặc một phép gán khác trước khi lưu, mảng trạng thái sẽ thay đổi.

### 9.2. Bật pipefail để chọn lỗi từ chặng thất bại

~~~bash
(
    set -o pipefail

    false | true
    rc=$?

    printf 'Pipefail status: %s\n' "$rc"
)
~~~

Với <code>pipefail</code>, pipeline trả **mã lỗi khác 0 của chặng thất bại nằm ngoài cùng bên phải**; nếu tất cả chặng trả 0, pipeline trả 0. Trong ví dụ trên, trạng thái là 1.

Với nhiều lỗi:

~~~bash
(
    set -o pipefail
    bash -c 'exit 3' | bash -c 'exit 5' | true
    rc=$?
    printf 'Pipefail status: %s\n' "$rc"
)
~~~

Kết quả thường là 5, **không** phải tổng 8 và cũng không mặc định là lỗi đầu tiên.

### 9.3. SIGPIPE: lỗi mã thoát có thể bắt nguồn từ consumer dừng sớm

~~~bash
(
    set -o pipefail
    yes | head -n 3
    rc=$?
    printf 'Pipeline status: %s\n' "$rc"
)
~~~

Trên Unix có <code>yes</code>, <code>head</code>, <code>head</code> chỉ cần ba dòng rồi ngừng đọc. Producer <code>yes</code> có thể bị SIGPIPE khi ghi vào pipe không còn reader. Bash thường biểu diễn SIGPIPE thành trạng thái 141 trong những tình huống thích hợp, và <code>pipefail</code> có thể khiến toàn pipeline trả khác 0 dù ba dòng đã được in đầy đủ.

Không chạy <code>yes</code> một mình để thử nghiệm vì nó liên tục tạo dữ liệu. **Kết luận nghiệp vụ** tùy bạn: dừng sớm có thể được chấp nhận, nhưng mã khác 0 của producer vẫn cần được nhận diện chứ không bị bỏ qua vô điều kiện.

## 10. set -e không thay thế việc kiểm tra từng trạng thái

Trong Bash, <code>set -e</code> (*errexit*) có thể khiến shell thoát khi gặp trạng thái lỗi ở một số ngữ cảnh. Nhưng có **nhiều ngoại lệ cú pháp**, đặc biệt với điều kiện <code>if</code>, vòng lặp, các danh sách <code>&amp;&amp;</code>/<code>||</code> và những chặng của pipeline.

~~~bash
(
    set -e

    false | true
    printf 'Dong nay thuong van duoc chay\n'
)
~~~

Khi <code>pipefail</code> chưa bật, pipeline ở đây có trạng thái chung 0 nên <code>set -e</code> không coi nó là thất bại.

~~~bash
(
    set -e
    set -o pipefail

    false | true
    printf 'Dong nay thuong khong duoc chay\n'
)
~~~

Khi <code>pipefail</code> được bật, pipeline trả trạng thái khác 0 và subshell thường thoát trước khi in dòng tiếp theo.

**Giới hạn:** ngay cả khi dùng cả <code>set -e</code> và <code>pipefail</code>, một biểu thức trong điều kiện <code>if</code> hoặc danh sách điều kiện có thể được Bash xử lý khác so với lệnh độc lập. Vì vậy, hãy dùng **kiểm tra trạng thái tường minh** với các thao tác quan trọng.

~~~bash
(
    set -o pipefail

    if false | true; then
        printf 'Pipeline success\n'
    else
        rc=$?
        printf 'Pipeline failure: %s\n' "$rc" >&2
    fi
)
~~~

Ở đây script xử lý cả hai nhánh có chủ đích thay vì chỉ trông chờ shell tự kết thúc.

### 10.1. Dấu &&, || và ; quyết định thời điểm chạy lệnh

~~~bash
false && printf 'Khong duoc in\n'
false || printf 'Nhanh du phong\n'
false; printf 'Van chay sau dau cham phay\n'
~~~

- <code>A && B</code>: B chỉ chạy nếu A trả 0.
- <code>A || B</code>: B chỉ chạy nếu A trả khác 0.
- <code>A ; B</code>: B chạy sau A bất kể trạng thái của A, trừ khi shell đã kết thúc.

Các toán tử này dựa trên **exit status**, không dựa trên việc A có ghi stderr hay không.

Nếu một lệnh ghi cảnh báo ra stderr nhưng trả 0, nhánh sau <code>&amp;&amp;</code> vẫn được chạy. Nếu một lệnh im lặng và trả 1, nhánh sau <code>||</code> có thể được chạy.

## 11. Command substitution có thể che mã lỗi của lệnh bên trong

Trong Bash, <code>$(...)</code> thay phần cú pháp bằng **stdout** của lệnh bên trong (và loại bỏ newline ở cuối). Nhưng trạng thái của command substitution và trạng thái của lệnh **bao ngoài** không phải lúc nào cũng trùng nhau.

Ví dụ:

~~~bash
result=$(bash -c 'exit 6')
rc=$?
printf 'Assignment status: %s\n' "$rc"
~~~

Khi phép gán đơn giản chỉ chứa command substitution như trên, status thường là status của substitution đó: 6.

So sánh:

~~~bash
printf 'Value=<%s>\n' "$(bash -c 'exit 6')"
rc=$?
printf 'Printf status: %s\n' "$rc"
~~~

Ở đây <code>printf</code> thường trả 0 dù Bash con bên trong substitution trả 6. Trạng thái của **lệnh bao ngoài** có thể che thất bại bên trong.

### 11.1. Kiểm tra trực tiếp ở đúng cấp

~~~bash
if result=$(some_tool --version); then
    printf 'Received: %s\n' "$result"
else
    rc=$?
    printf 'some_tool failed: %s\n' "$rc" >&2
fi
~~~

<code>some_tool</code> chỉ là tên minh họa. Mục đích là kiểm tra **lời gọi tạo ra dữ liệu**, không vô tình chỉ kiểm tra câu lệnh <code>printf</code> dùng để hiển thị kết quả.

Đồng thời, command substitution không phải giao diện truyền **dữ liệu nhị phân có NUL** hoặc một cách hoàn hảo để giữ mọi newline cuối. Nếu xử lý bytes hoặc cần log chính xác, hãy dùng file hoặc pipe có giao thức rõ ràng.

## 12. Thiết kế log: dữ liệu và chẩn đoán nên có hợp đồng riêng

Một pattern hữu ích trong automation là giữ:

- **stdout:** dữ liệu mà chương trình khác hoặc parser cần nhận.
- **stderr:** thông báo dành cho người vận hành/log.
- **exit code:** kết quả mà caller/CI dùng để chọn bước tiếp theo.

Ví dụ một CLI giả định:

~~~text
stdout: {"records": 124, "status": "ok"}
stderr: warning: cache was stale; refreshed successfully
exit:   0
~~~

Một job chỉ cần biết thao tác có thành công không nên dựa trên **mã thoát**. Một job cần mức độ chất lượng chặt hơn (ví dụ “không chấp nhận warning”) có thể áp chính sách bổ sung **trên loại warning được định nghĩa**, không phải quy tắc thô “mọi byte stderr đều là lỗi”.

### 12.1. Lưu hai luồng và mã thoát cùng nhau

~~~bash
bash -c '
    printf "RESULT=ok\n"
    printf "warning: cache refreshed\n" >&2
    exit 0
' > './result.txt' 2> './diagnostics.txt'

rc=$?
printf 'Status=%s\n' "$rc"
~~~

Các file được ghi đè; hãy chạy trong thư mục thử nghiệm. Với chương trình thực tế, nên lưu thêm thời gian chạy, phiên bản công cụ và đường dẫn log để có thể truy vết.

Nếu cần giữ file output ổn định, phải tính tới trường hợp chương trình chỉ viết **một phần kết quả** rồi trả mã khác 0. Việc redirect stdout vào file không tự đảm bảo output hoàn chỉnh. Một thiết kế tin cậy có thể ghi vào file tạm do job quản lý, xác minh dữ liệu và chỉ công bố đầu ra khi status cùng kiểm tra nội dung đều đạt.

### 12.2. Dùng tee để quan sát dữ liệu, nhưng đừng làm mất status

~~~bash
(
    set -o pipefail
    bash -c 'printf "DATA\n"; exit 4' | tee './data.log'
    rc=$?
    printf 'Pipeline exit=%s\n' "$rc"
)
~~~

Trong Bash thông thường, <code>tee</code> có thể ghi dữ liệu ra cả terminal và file, nhưng chính nó có thể trả 0 dù chặng trước trả 4. <code>pipefail</code> giúp tránh che lỗi producer.

Nếu muốn biết **từng mã**:

~~~bash
bash -c 'exit 4' | tee './data.log'
codes=("${PIPESTATUS[@]}")

printf 'Producer=%s; tee=%s\n' "${codes[0]}" "${codes[1]}"
~~~

Không chèn lệnh in/log ở giữa pipeline và thao tác lưu <code>PIPESTATUS</code>.

### 12.3. Không để dữ liệu nhạy cảm bị sao chép vào log

Stderr có thể chứa đường dẫn nội bộ, tham số lệnh, token trong URL hoặc những thông tin chẩn đoán nhạy cảm do chương trình phát ra. Khi lưu hoặc gửi log tới hệ thống tập trung, áp chính sách lọc dữ liệu nhạy cảm, phân quyền truy cập và thời hạn lưu phù hợp.

Việc muốn giữ thông báo để chẩn đoán không đồng nghĩa với việc luôn được phép in nguyên toàn bộ input hoặc thông tin xác thực.

## 13. PowerShell: stderr của native command khác error stream và exit code như thế nào?

PowerShell có **nhiều luồng thông tin** và mô hình lỗi cho cmdlet, đồng thời vẫn có thể gọi **chương trình native**. Đây là nơi dễ nhầm giữa một dòng thông báo màu đỏ, một **error record** và mã thoát của tiến trình ngoài.

### 13.1. Native executable: đọc $LASTEXITCODE

Nếu máy có PowerShell 7 (<code>pwsh</code>), hãy chạy:

~~~powershell
pwsh -NoProfile -Command '[Console]::Error.WriteLine("warning only"); exit 0'
$exitCode = $LASTEXITCODE
Write-Output "Exit code with stderr: $exitCode"

pwsh -NoProfile -Command 'exit 9'
$exitCode = $LASTEXITCODE
Write-Output "Exit code without stderr: $exitCode"
~~~

Lệnh đầu tạo **stderr nhưng trả 0**. Lệnh sau trả **9 mà không yêu cầu in thông báo**.

Trên Windows chỉ có Windows PowerShell 5.1, có thể dùng chương trình <code>powershell.exe</code> thích hợp làm shell con, nhưng cần kiểm tra phiên bản và quoting của host đang sử dụng. Không giả định một môi trường bất kỳ đều đã cài <code>pwsh</code> hoặc rằng đường dẫn tới executable luôn giống nhau.

<code>$LASTEXITCODE</code> chủ yếu dùng để kiểm tra mã thoát **native process hoặc script PowerShell theo những cách gọi phù hợp**. Sau khi gọi một native command, nên **lưu giá trị này ngay** trước khi một native command khác thay đổi nó.

### 13.2. $? là Boolean, không phải mã native

PowerShell cũng có biến tự động <code>$?</code>. Nó thể hiện trạng thái thành công của thao tác PowerShell gần nhất theo ngữ nghĩa của shell và thường chỉ có giá trị **True/False**.

Ví dụ:

~~~powershell
pwsh -NoProfile -Command 'exit 7'

$lastSucceeded = $?
$numericCode = $LASTEXITCODE

Write-Output "Numeric exit code: $numericCode"
Write-Output "PowerShell success indicator: $lastSucceeded"
~~~

Một mã 7 không thể được biểu diễn đầy đủ chỉ bằng Boolean; dùng <code>$LASTEXITCODE</code> nếu job cần phân biệt các mã lỗi khác nhau.

**Lưu ý phiên bản/ngữ cảnh:** tương tác giữa <code>$?</code>, subexpression, error stream và native process đã có thay đổi theo phiên bản PowerShell. Đừng dựa vào các giả định từ Windows PowerShell 5.1 cho mọi phiên bản PowerShell 7; hãy kiểm tra trong đúng host đang chạy.

### 13.3. Cmdlet Write-Warning không giống native stderr

PowerShell có các lệnh tạo thông báo theo từng luồng logic:

~~~powershell
Write-Warning 'Canh bao: su dung cache cu'
Write-Output 'RESULT=ok'
~~~

<code>Write-Warning</code> dùng **warning stream** của PowerShell, không phải một lệnh native tự ghi file descriptor 2. Một cmdlet có thể phát cảnh báo mà không được xem là thất bại.

Với <code>Write-Error</code>:

~~~powershell
Write-Error 'Khong xu ly duoc mot item'
$success = $?
Write-Output "Recent command succeeded: $success"
~~~

Theo cấu hình thông thường, <code>Write-Error</code> có thể phát **non-terminating error**: ghi một error record nhưng không buộc toàn bộ script kết thúc ngay. Trạng thái <code>$?</code> của thao tác có thể phản ánh lỗi, nhưng **<code>$LASTEXITCODE</code> không phải mã lỗi của cmdlet**.

Khi muốn một lỗi PowerShell được xử lý bởi <code>try/catch</code>, cần hiểu khác nhau giữa **terminating** và **non-terminating errors**:

~~~powershell
try {
    Get-Content -LiteralPath './missing-file.txt' -ErrorAction Stop
}
catch {
    Write-Output "Bat duoc loi: $($_.Exception.Message)"
}
~~~

Ví dụ giả định file thực sự không tồn tại. Tùy chọn <code>-ErrorAction Stop</code> yêu cầu cmdlet chuyển lỗi phù hợp thành lỗi kết thúc, để <code>catch</code> có thể xử lý.

Không suy ra rằng <code>-ErrorAction Stop</code> luôn biến **mọi exit code khác 0 của mọi chương trình native** thành exception trên mọi phiên bản PowerShell. Cần phân biệt mô hình lỗi của PowerShell cmdlet và kết quả native process.

## 14. Các stream PowerShell và vị trí của native stderr

PowerShell hiện đại có các stream logic thường gặp:

| Luồng PowerShell | Số stream | Ví dụ nguồn |
| --- | --- | --- |
| Success/output | 1 | <code>Write-Output</code>, đối tượng từ cmdlet |
| Error | 2 | <code>Write-Error</code>, error records |
| Warning | 3 | <code>Write-Warning</code> |
| Verbose | 4 | <code>Write-Verbose</code> khi được bật |
| Debug | 5 | <code>Write-Debug</code> khi được bật |
| Information | 6 | <code>Write-Information</code> |

Các stream này **không phải sáu file descriptor POSIX** và không đồng nhất với stdout/stderr của một chương trình native. PowerShell quản lý các stream logic, đối tượng và chính sách lỗi riêng.

Ví dụ chuyển hướng stream trong PowerShell:

~~~powershell
Write-Warning 'Warning stream' 3> './warning.log'
Write-Error 'Error stream' 2> './error.log'
~~~

Đoạn mã ghi đè các file trong thư mục thử nghiệm. Khác với Bash thuần, dữ liệu trên PowerShell error stream có thể là **error record** được định dạng thành văn bản khi redirect; không nên coi nó luôn là byte stderr nguyên gốc từ một native process.

### 14.1. Native stderr khi đi qua PowerShell

Khi PowerShell gọi một native process, nó có thể thu và xử lý dữ liệu từ stderr của tiến trình đó. Cách biểu diễn, định dạng và chuyển hướng đã thay đổi giữa một số phiên bản PowerShell, nhất là khi redirect hoặc pipe.

Vì vậy:

- **Có byte trên stderr native** chưa chứng minh mã thoát khác 0.
- **Có PowerShell error record** chưa chứng minh đó là một lỗi kết thúc của script.
- **Có màu đỏ trên terminal** chưa cho biết chương trình trả mã nào.
- Với script cần chuẩn byte/log, cần xác nhận hành vi redirect của **phiên bản PowerShell mục tiêu**.

Khi kiểm tra native command, giữ **mã thoát cụ thể** và stderr riêng. Nếu xử lý byte chính xác là yêu cầu, tránh giả định mọi phiên bản PowerShell redirection sẽ giữ nguyên từng byte.

### 14.2. Tùy chọn xử lý lỗi native ở các phiên bản mới

Một số phiên bản PowerShell hiện đại hỗ trợ biến <code>$PSNativeCommandUseErrorActionPreference</code> để cho phép các native command có exit code khác 0 tham gia vào cơ chế lỗi PowerShell theo chính sách được cấu hình.

Ví dụ kiểm tra khả năng hỗ trợ:

~~~powershell
$variable = Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue

if ($null -ne $variable) {
    Write-Output "Native error preference supported: $($variable.Value)"
}
else {
    Write-Output 'Khong gia dinh co tuy chon native error preference.'
}
~~~

Khi tùy chọn phù hợp được bật, PowerShell có thể tạo error record cho **mã thoát native khác 0**; cách tiếp tục hay kết thúc còn phụ thuộc chính sách lỗi. Đây là **cơ chế bổ sung cho exit status**, không phải một quy tắc “stderr không rỗng = thất bại”.

Đừng tự thay đổi preference toàn cục trong một script dùng chung nếu chưa biết tác động tới caller và các lệnh khác. Nếu phải thay đổi cấu hình theo phạm vi, hãy ghi rõ yêu cầu phiên bản và khôi phục trạng thái khi kết thúc.

## 15. Một wrapper Bash kiểm tra kết quả thay vì đoán từ stderr

Function sau chạy chương trình nhận qua các đối số, giữ nguyên ranh giới bằng <code>"$@"</code> và kiểm tra exit code. Nó không bỏ qua stderr nhưng cũng **không xem mọi stderr là lỗi**:

~~~bash
run_checked() {
    local label=$1
    shift

    if "$@"; then
        printf 'OK: %s\n' "$label" >&2
        return 0
    else
        local rc=$?
        printf 'FAILED: %s (exit %s)\n' "$label" "$rc" >&2
        return "$rc"
    fi
}

run_checked 'example success with warning' \
    bash -c 'printf "warning: fallback\n" >&2; exit 0'

run_checked 'example silent failure' \
    bash -c 'exit 7'
~~~

Hành vi:

- Lời gọi thứ nhất ghi warning nhưng function trả 0.
- Lời gọi thứ hai không tự in chẩn đoán từ chương trình con, nhưng function ghi <code>FAILED</code> và trả 7.
- Các đối số của chương trình được chuyển tiếp nguyên vẹn bằng <code>"$@"</code>.

Hàm ví dụ yêu cầu ít nhất một tên label và một chương trình sau <code>shift</code>; trong thư viện dùng chung cần bổ sung kiểm tra số tham số và hợp đồng mã lỗi. Khi dùng dưới <code>set -e</code>, cách gọi function trong điều kiện hoặc ở top-level có thể ảnh hưởng thời điểm script thoát; wrapper nên được caller xử lý trạng thái rõ ràng.

### 15.1. Nếu công cụ có mã “không có dữ liệu” hợp lệ

Một wrapper chuyên biệt có thể chấp nhận **mã 1 từ grep** là trạng thái nghiệp vụ bình thường, nhưng vẫn báo lỗi khi grep trả mã chỉ lỗi kỹ thuật:

~~~bash
check_for_marker() {
    local file=$1

    if grep -qF -- 'READY' "$file"; then
        printf 'READY found\n'
        return 0
    else
        local rc=$?
        if [[ $rc -eq 1 ]]; then
            printf 'READY not found\n'
            return 0
        fi

        printf 'grep failed with exit %s\n' "$rc" >&2
        return "$rc"
    fi
}
~~~

Việc chuyển mã 1 thành 0 ở đây là **quyết định nghiệp vụ được ghi rõ**. Không nên biến mọi mã khác 0 thành 0 theo cách tổng quát, vì như vậy sẽ che lỗi đọc file hoặc lỗi quyền truy cập.

## 16. Một wrapper PowerShell cho native executable

Một function PowerShell đơn giản có thể nhận đường dẫn chương trình và mảng đối số:

~~~powershell
function Invoke-NativeChecked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [string[]]$ArgumentList = @()
    )

    & $FilePath @ArgumentList
    $exitCode = $LASTEXITCODE

    if ($exitCode -ne 0) {
        throw "Native command failed: exit code $exitCode"
    }
}
~~~

Cách gọi minh họa:

~~~powershell
Invoke-NativeChecked -FilePath 'git' -ArgumentList @('--version')
~~~

Chỉ chạy được khi Git đã được cài và có trên PATH. Nếu muốn xử lý “không có kết quả” như thành công, nên viết một policy riêng hoặc thêm danh sách mã được phép theo hợp đồng **của chính ứng dụng đích**, không dùng một quy tắc bao quát mọi chương trình.

**Giới hạn của wrapper:** nếu chương trình không tồn tại hoặc không thể khởi chạy, PowerShell có thể báo lỗi ngay ở bước gọi, và <code>$LASTEXITCODE</code> chưa chắc biểu diễn lỗi launch theo cách mong muốn. Trong production, hãy xác minh file thực thi/command lookup, kiểm soát hành vi lỗi của phiên bản PowerShell, và xử lý các lỗi launch riêng. Việc dùng mảng cũng không loại bỏ hết khác biệt truyền tham số native giữa Windows PowerShell 5.1 và PowerShell 7.3+.

### 16.1. Trường hợp native vẫn thành công nhưng có warning

Nếu máy có <code>pwsh</code>:

~~~powershell
pwsh -NoProfile -Command '[Console]::Error.WriteLine("warning: old cache"); exit 0'
$exitCode = $LASTEXITCODE

if ($exitCode -eq 0) {
    Write-Output 'Native command completed successfully.'
}
~~~

Ở đây **có warning trên stderr nhưng mã native bằng 0**, nên wrapper theo hợp đồng thông thường vẫn coi lệnh thành công. Nếu dự án muốn cảnh báo làm fail build, cần xác định rõ loại cảnh báo nào bị cấm và áp logic kiểm tra riêng.

## 17. Chẩn đoán: khi gặp “lệnh báo lỗi nhưng status bằng 0”

Hãy phân tích lần lượt các lớp:

1. **Nguồn dữ liệu stderr:** từ executable native, từ shell, từ cmdlet PowerShell hay từ một wrapper?
2. **Mã thoát nào đang được đọc?** <code>$?</code> của Bash, <code>PIPESTATUS</code>, <code>$LASTEXITCODE</code> của PowerShell hay mã của một lệnh in/log chạy sau đó?
3. **Có pipeline không?** Trạng thái có thể là mã chặng cuối thay vì chặng lỗi trước.
4. **Có command substitution không?** Một lệnh bao ngoài thành công có thể che lỗi của substitution.
5. **Có lớp shell khác không?** <code>bash -c</code>, <code>pwsh -Command</code> hoặc wrapper CMD có thể tự quyết định mã trả ra.
6. **Có redirect/tee không?** Có thể đang nhìn log của chặng khác hoặc đã trộn stdout/stderr.
7. **Thông điệp có chỉ là warning không?** Đọc hợp đồng của công cụ, đừng chỉ grep chữ “ERROR”.
8. **Có mã trạng thái đặc biệt không?** Ví dụ grep không tìm thấy kết quả trả 1.
9. **Có bị lỗi redirect hoặc thiếu quyền truy cập không?** Lỗi có thể phát sinh từ shell trước khi chạy chương trình.
10. **Có cần coi warning là lỗi nghiệp vụ không?** Nếu có, viết chính sách theo loại warning hoặc kiểm tra output cụ thể.

| Triệu chứng | Khả năng thường gặp | Kiểm tra ngay |
| --- | --- | --- |
| Stderr có dòng warning nhưng job trả 0 | Chương trình thành công và thông báo chẩn đoán | In/lưu exit code ngay sau lệnh |
| Không thấy stderr nhưng job trả khác 0 | Chương trình thất bại im lặng, stderr đã redirect hoặc có mã đặc biệt | Kiểm tra stderr ở file riêng và hợp đồng exit code |
| Pipeline có lỗi chặng đầu nhưng trả 0 | Bash mặc định dùng mã chặng cuối | Lưu <code>PIPESTATUS</code>, bật <code>pipefail</code> nếu thích hợp |
| <code>yes &#124; head</code> trả khác 0 với pipefail | Producer gặp SIGPIPE do consumer dừng sớm | Xét mục đích dừng sớm và mã từng chặng |
| Trạng thái sau lệnh lỗi bỗng thành 0 | Một lệnh khác đã thay đổi <code>$?</code> | Lưu status ngay sau lời gọi |
| Error record PowerShell xuất hiện, script vẫn chạy | Lỗi không kết thúc (*non-terminating*) | Kiểm tra <code>-ErrorAction</code>, <code>$ErrorActionPreference</code> |
| Native PowerShell ghi stderr nhưng mã 0 | Stderr không tự đồng nghĩa thất bại | Kiểm tra <code>$LASTEXITCODE</code> |
| Log có đầu ra nhưng file kết quả hỏng | Chương trình có thể đã ghi output một phần rồi fail | Kiểm tra status, validate output, công bố file sau khi hoàn chỉnh |

## 18. Thực hành và đáp án định hướng

### Bài 1. Bốn tổ hợp stderr và exit code

Chạy trong Bash:

~~~bash
for mode in A B C D; do
    case "$mode" in
        A) bash -c 'exit 0' ;;
        B) bash -c 'printf "warning\n" >&2; exit 0' ;;
        C) bash -c 'exit 5' ;;
        D) bash -c 'printf "fatal\n" >&2; exit 5' ;;
    esac
    rc=$?
    printf 'Mode=%s, exit=%s\n' "$mode" "$rc"
done
~~~

**Câu hỏi:** mode nào có stderr nhưng thành công? Mode nào thất bại dù không có stderr?

**Đáp án:** B có stderr và mã 0; C không stderr nhưng mã 5. A và D lần lượt là thành công im lặng và thất bại có chẩn đoán.

### Bài 2. Đọc riêng hai luồng

~~~bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2; exit 0' \
    > './out.txt' 2> './err.txt'
rc=$?

printf 'Exit: %s\n' "$rc"
cat -- './out.txt'
cat -- './err.txt'
~~~

**Câu hỏi:** file nào chứa <code>DATA</code>, file nào chứa <code>WARN</code>? Có phải <code>err.txt</code> không rỗng thì <code>rc</code> khác 0?

**Đáp án:** <code>out.txt</code> chứa DATA, <code>err.txt</code> chứa WARN, nhưng <code>rc</code> vẫn là 0. Hãy dùng thư mục thực hành vì hai file được ghi đè.

### Bài 3. Thứ tự redirection

Dự đoán khác biệt giữa hai dòng:

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > './combined.txt' 2>&1
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > './only-out.txt'
~~~

**Đáp án:** dòng đầu đưa cả hai kênh vào <code>combined.txt</code>; dòng sau thường đưa stderr tới stdout ban đầu (terminal), còn stdout vào <code>only-out.txt</code>.

### Bài 4. Pipeline và pipefail

~~~bash
(
    false | true
    printf 'Default: %s\n' "$?"

    set -o pipefail
    false | true
    printf 'Pipefail: %s\n' "$?"
)
~~~

**Kỳ vọng:** 0 rồi 1 trong Bash thông thường. Giải thích vì sao có sự khác biệt dù cả hai lần <code>false</code> đều thất bại.

### Bài 5. Đọc PIPESTATUS đúng lúc

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'First=%s Last=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Kỳ vọng:** <code>First=1 Last=0</code>. Thử cố ý thêm <code>printf 'log\n'</code> giữa pipeline và phép gán để thấy vì sao không được đọc trạng thái quá muộn.

### Bài 6. grep không có kết quả khác lỗi đọc file

Trên hệ Unix có grep:

~~~bash
printf 'INFO\n' | grep -qF 'ERROR'
rc=$?
printf 'No match: exit=%s\n' "$rc"
~~~

**Kỳ vọng:** <code>rc</code> thường bằng 1 dù không có lỗi thiết bị. Giải thích khi nào mã này nên được coi là thành công nghiệp vụ, và khi nào nên khiến job dừng.

### Bài 7. PowerShell native và $LASTEXITCODE

Nếu có <code>pwsh</code>:

~~~powershell
pwsh -NoProfile -Command '[Console]::Error.WriteLine("warning"); exit 0'
$firstCode = $LASTEXITCODE

pwsh -NoProfile -Command 'exit 3'
$secondCode = $LASTEXITCODE

Write-Output "First=$firstCode Second=$secondCode"
~~~

**Kỳ vọng:** <code>First=0 Second=3</code>. Nêu vì sao nhìn stderr hoặc trạng thái Boolean <code>$?</code> không thay thế việc lưu mã cụ thể.

### Bài 8. Thiết kế chính sách CI

Một công cụ trả các kết quả sau:

| Trường hợp | Stderr | Exit |
| --- | --- | --- |
| Tài liệu được tạo, có cảnh báo font | <code>warning: fallback font</code> | 0 |
| Tài liệu không thể tạo | Trống | 5 |
| Kiểm tra dữ liệu không thấy bản ghi | Trống | 1 |
| Tài liệu được tạo hoàn chỉnh | Trống | 0 |

**Nhiệm vụ:** xác định cách CI nên đánh giá từng trường hợp khi yêu cầu là “tạo tài liệu thành công, cảnh báo font được phép; nhưng không thể tạo file phải thất bại”. Đối với trường hợp “không thấy bản ghi”, cần hỏi/định nghĩa gì?

**Đáp án định hướng:** font warning với exit 0 được phép; exit 5 phải báo lỗi; exit 0 không stderr là thành công. Mã 1 phải được diễn giải theo **hợp đồng của bước kiểm tra dữ liệu**: không thấy bản ghi có được phép hay vi phạm điều kiện đầu ra?

## 19. Checklist thực tế trước khi kết luận “lệnh đã lỗi”

1. **Bạn đang nhìn dữ liệu ở stdout hay stderr?** Đừng suy luận từ màu terminal.
2. **Có đọc exit code ngay sau lệnh không?** Trong Bash lưu <code>$?</code>; trong PowerShell native lưu <code>$LASTEXITCODE</code>.
3. **Mã khác 0 nghĩa gì với công cụ cụ thể?** Xem hợp đồng, không áp một bảng mã chung cho tất cả.
4. **Đang chạy qua pipeline không?** Kiểm tra mã của chặng cần thiết, không chỉ chặng cuối.
5. **Có bật pipefail phù hợp không?** Xét cả các ca SIGPIPE hoặc consumer dừng sớm.
6. **Có dùng set -e không?** Nhớ các ngoại lệ cú pháp; logic quan trọng nên kiểm tra tường minh.
7. **Có command substitution không?** Kiểm tra xem trạng thái có bị lệnh bao ngoài che không.
8. **Có redirect/tee không?** Kiểm tra luồng nào đang được lưu và có thông tin bị trộn không.
9. **Có warning được phép không?** Định nghĩa policy riêng nếu nghiệp vụ muốn nâng mức warning thành lỗi.
10. **Có file output được tạo một phần không?** Xác thực kết quả và tránh công bố dữ liệu chưa hoàn chỉnh.
11. **Đang ở Bash hay PowerShell?** PowerShell error stream, warning stream, <code>$?</code> và <code>$LASTEXITCODE</code> không có cùng ngữ nghĩa với Bash.
12. **Đã thử các ca ranh giới chưa?** Stderr không rỗng + exit 0; stderr rỗng + exit khác 0; không có kết quả; lỗi chặng đầu; lỗi redirection; người đọc pipe dừng sớm.

---

**Ghi nhớ:** **Stderr cho biết chương trình đã ghi gì vào kênh chẩn đoán; exit status cho biết chương trình kết thúc theo mã nào. Hai tín hiệu độc lập về mặt cơ chế.** Khi Bash ghép lệnh hoặc pipeline, còn phải hiểu <code>$?</code>, <code>PIPESTATUS</code> và <code>pipefail</code> để tránh che lỗi. Trong PowerShell, hãy phân biệt native stderr với PowerShell error/warning stream, và dùng <code>$LASTEXITCODE</code> khi cần mã native cụ thể. Automation đáng tin cậy cần **ghi nhận riêng luồng dữ liệu, luồng chẩn đoán và trạng thái**, rồi áp chính sách nghiệp vụ được xác định rõ.
