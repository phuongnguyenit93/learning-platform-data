# Biến, mảng, số học và phạm vi biến trong Bash

Một script quản trị thường cần lưu đường dẫn, giữ một danh sách tệp, cộng dung lượng hoặc truyền cấu hình cho một chương trình con. Các việc đó dùng những cơ chế khác nhau trong Bash. Một chuỗi chứa nhiều tên không tự là mảng; một biến đã gán không tự trở thành biến môi trường; một phép tính cho kết quả 0 cũng không đồng nghĩa lệnh số học trả mã thành công.

Bài thuộc chương Script Bash, thực hành bằng **Bash trên Ubuntu**. Người học sẽ gán và mở rộng biến, giữ ranh giới phần tử trong mảng, tính số nguyên và kiểm soát phạm vi biến trong hàm hoặc shell con. Ví dụ tổng hợp tính nhu cầu RAM của một kế hoạch giả lập; không cài dịch vụ, không cấp phát RAM thật và không sửa cấu hình máy.

Các cấu trúc mảng, `local`, `[[ ... ]]` và `(( ... ))` trong bài dành cho Bash. Nếu lưu thành script, chạy bằng Bash; không dùng `sh script.sh` rồi giả định `/bin/sh` trên Ubuntu cũng hiểu toàn bộ cú pháp này.

## 1. Biến là tên gắn với giá trị và có thể có thuộc tính

Gán biến:

```bash
lab_name='Ubuntu Server'
lab_port=2222
lab_empty=''
```

Không có dấu cách quanh dấu `=`. Dòng `lab_port = 2222` là một cách phân tích từ khác, thường khiến shell tìm lệnh có tên `lab_port`, không phải phép gán mong muốn.

Tên biến thông thường bắt đầu bằng chữ hoặc underscore, sau đó có thể có chữ, số và underscore. Tên phân biệt hoa/thường: `lab_port` khác `LAB_PORT`.

Dùng tiền tố `lab_` giúp dữ liệu thử không đè lên biến môi trường và biến đặc biệt như PATH, HOME, IFS, RANDOM hoặc các biến Bash quản lý. Không lấy tên hệ thống đó để chứa số đếm hay đường dẫn của bài.

Bash không buộc mọi biến phải được khai báo trước. Giá trị thường được xử lý như chuỗi, nhưng biến còn có thể mang thuộc tính integer, readonly, export hoặc là mảng. Cách dùng và thuộc tính quyết định việc gán có được đánh giá theo số học hay không.

Ví dụ:

```bash
lab_expression='2+3'
printf '%s\n' "$lab_expression"
```

In `2+3`, chưa phải số 5. Đến khi dùng trong ngữ cảnh số học, Bash mới có thể đánh giá biểu thức đó. Phân biệt giá trị dữ liệu với việc đánh giá biểu thức là nền tảng để xử lý đầu vào đúng.

Có thể xem cách Bash đang lưu một biến:

```bash
declare -p lab_name lab_port lab_empty
```

Đầu ra có cú pháp do Bash chọn để thể hiện giá trị và thuộc tính. Lệnh này hữu ích để chẩn đoán dữ liệu lab; không in hàng loạt biến môi trường thật có thể chứa bí mật chỉ để xem “mọi thứ trong shell”.

## 2. Mở rộng biến và giữ nguyên một đối số

```bash
printf 'Ten: %s\n' "$lab_name"
printf 'Tep: %s\n' "${lab_name}_notes.txt"
```

`${lab_name}` xác định ranh giới tên trước hậu tố. Nếu viết `$lab_name_notes`, Bash sẽ tìm biến có tên `lab_name_notes`, không ghép `lab_name` với `_notes`.

Ngoặc nhọn không thay dấu quote. Khi dùng giá trị làm một đối số thông thường, dạng `"$lab_name"` hoặc `"${lab_name}"` giữ dấu cách và tránh splitting/globbing ngoài ý muốn.

So sánh bằng hàm quan sát chỉ in đối số:

```bash
lab_args() {
    printf 'argc=%s\n' "$#"
    local lab_arg
    for lab_arg in "$@"; do
        printf '<%s>\n' "$lab_arg"
    done
}

lab_name='Ubuntu Server'
lab_args $lab_name
lab_args "$lab_name"
```

Trong Bash có cấu hình splitting thông thường, lời gọi đầu nhận hai đối số Ubuntu và Server; lời gọi sau nhận một đối số có dấu cách. Không dùng lệnh ghi/xóa thật để thử tác động của việc thiếu quote.

Phép gán đơn giản có quy tắc riêng, không chịu word splitting/pathname expansion như một đối số lệnh thông thường. Dù vậy, quote rõ giá trị có dấu cách giúp người đọc hiểu ý định và vẫn cần quote khi sử dụng giá trị đó ở chỗ khác.

Dấu nháy đơn giữ literal, nháy kép cho mở rộng biến:

```bash
lab_args '$lab_name'
lab_args "$lab_name"
```

Dòng đầu gửi ký tự `$lab_name`; dòng sau gửi giá trị của biến. Dấu nháy được viết như cú pháp shell không trở thành một phần của đối số.

## 3. Chưa đặt khác chuỗi rỗng

```bash
unset lab_optional
printf '<%s>\n' "${lab_optional-chua_dat}"
printf '<%s>\n' "${lab_optional:-chua_dat_hoac_rong}"

lab_optional=''
printf '<%s>\n' "${lab_optional-chua_dat}"
printf '<%s>\n' "${lab_optional:-chua_dat_hoac_rong}"
```

Quy tắc:

| Dạng | Khi nào dùng từ thay thế? |
| --- | --- |
| `${bien-tu_thay_the}` | Biến chưa đặt |
| `${bien:-tu_thay_the}` | Biến chưa đặt hoặc giá trị rỗng |
| `${bien:=tu_thay_the}` | Chưa đặt hoặc rỗng; đồng thời gán giá trị thay thế |
| `${bien:?thong_bao}` | Chưa đặt hoặc rỗng; báo lỗi theo ngữ cảnh shell |

Hai ví dụ đầu không tự gán từ thay thế vào biến. Dạng `:=` có tác dụng ghi trạng thái, nên không hoán đổi các ký hiệu chỉ vì chúng đều in được một giá trị mặc định.

Có thể xem một biến scalar được đặt hay chưa mà không cần đọc giá trị trực tiếp:

```bash
if [[ ${lab_optional+x} == x ]]; then
    printf '%s\n' 'Bien da duoc dat, co the van rong'
else
    printf '%s\n' 'Bien chua duoc dat'
fi
```

Còn `[[ -n $lab_optional ]]` trả lời câu hỏi chuỗi có khác rỗng không trong điều kiện biến đã được dùng phù hợp với các tùy chọn shell hiện tại. Khi script bật `set -u`, tham chiếu biến chưa đặt có thể gây lỗi; các dạng mở rộng có giá trị thay thế giúp diễn đạt trường hợp đó tường minh.

Không chọn một đường dẫn mặc định nguy hiểm chỉ để tránh biến rỗng. Với thao tác quản trị, có giá trị khác rỗng chưa chứng minh nó đúng đích hay đủ quyền.

## 4. Các thuộc tính: readonly, integer và export

### Readonly cho giá trị không muốn thay trong lần chạy

Thử trong shell con:

```bash
(
    readonly lab_unit='MiB'
    printf 'Don vi: %s\n' "$lab_unit"
)
```

Readonly ngăn gán lại hoặc unset biến theo quy tắc của Bash. Nó không bảo vệ nội dung một tệp được đường dẫn đó trỏ tới, không mã hóa dữ liệu và không làm tệp cấu hình thành chỉ đọc.

Thử readonly trong subshell giúp không để lại biến readonly của bài trong phiên tương tác chính.

### Thuộc tính integer có thể đánh giá lúc gán

```bash
(
    declare -i lab_number
    lab_number='2+3'
    printf '%s\n' "$lab_number"
)
```

Kết quả là 5. Đây là khác biệt so với scalar chuỗi `lab_expression='2+3'` ở phần đầu.

`declare -i` không phải bộ xác minh rằng đầu vào chỉ gồm chữ số thập phân. Ngược lại, nó đưa giá trị vào cơ chế số học. Không gán dữ liệu tùy ý vào biến integer rồi xem đó là cách làm sạch dữ liệu.

### Export chọn dữ liệu được truyền cho chương trình con

Biến shell thông thường không tự được truyền cho một tiến trình mới như biến môi trường. Dùng export khi chương trình con cần đọc tên đó.

```bash
(
    unset lab_env_value
    lab_env_value='from-parent'

    bash -c 'printf "before export=<%s>\n" "${lab_env_value-unset}"'

    export lab_env_value
    bash -c 'printf "after export=<%s>\n" "$lab_env_value"'

    bash -c 'lab_env_value=from-child'
    printf 'parent still=<%s>\n' "$lab_env_value"
)
```

Kết quả là unset trước export, from-parent sau export, và shell cha vẫn giữ from-parent sau khi shell con gán giá trị khác.

Export truyền một giá trị trong môi trường khi gọi chương trình; không tạo vùng nhớ chia sẻ hai chiều. Truyền bí mật bằng môi trường cũng không tự bảo đảm bí mật không thể bị tiến trình/công cụ thích hợp quan sát.

Mảng Bash không được truyền cho tiến trình con dưới dạng mảng native chỉ bằng export. Khi cần trao nhiều giá trị qua ranh giới tiến trình, chọn đối số hoặc một định dạng dữ liệu rõ ràng.

## 5. Gán tạm cho một lệnh và phạm vi ảnh hưởng

Với một chương trình ngoài như env, có thể chọn giá trị chỉ cho lần gọi đó:

```bash
(
    unset lab_mode
    lab_mode='parent'
    lab_mode='child-only' env | grep '^lab_mode='
    printf 'Trong shell: %s\n' "$lab_mode"
)
```

Env nhận `lab_mode=child-only`; shell bên ngoài lời gọi vẫn có parent. Ví dụ chủ đích dùng chương trình ngoài, không tổng quát hóa mọi chi tiết của phép gán tiền tố cho mọi builtin hoặc chế độ POSIX.

Không cần export một biến chỉ dùng để cộng số trong nội bộ script. Export quá nhiều tên làm môi trường lớn và dễ tạo ảnh hưởng ngoài ý muốn tới lệnh con.

Một hàm được gọi bình thường trong Bash không tự là tiến trình con mới. Nó nhìn thấy nhiều biến của shell gọi theo quy tắc phạm vi của Bash, kể cả các biến chưa export. Vì thế “hàm con đọc được” không chứng minh biến đó là biến môi trường.

Đây là hai câu hỏi riêng:

- **Phạm vi trong shell:** đoạn mã nào nhìn thấy tên đang được gán?
- **Kế thừa qua tiến trình:** giá trị nào được truyền cho lệnh ngoài khi khởi chạy?

Chọn local để kiểm soát biến của hàm và export để truyền môi trường; một cơ chế không thay cơ chế còn lại.

## 6. Mảng chỉ số giữ ranh giới từng giá trị

Khai báo và gán:

```bash
declare -a lab_files=('kernel notes.txt' 'apt.log' '*.conf' '')
```

Mảng có bốn phần tử, chỉ số 0 đến 3. Phần tử 0 có dấu cách, phần tử 2 có dấu `*` literal và phần tử cuối là chuỗi rỗng.

Đọc một phần tử và đếm:

```bash
printf 'first=<%s>\n' "${lab_files[0]}"
printf 'elements=%s\n' "${#lab_files[@]}"
printf 'chars in first=%s\n' "${#lab_files[0]}"
```

`${#lab_files[@]}` đếm phần tử đã được đặt; `${#lab_files[0]}` là độ dài giá trị phần tử 0 theo quy tắc ký tự của môi trường Bash, không phải đếm phần tử.

Truyền tất cả phần tử như các đối số riêng:

```bash
lab_args "${lab_files[@]}"
```

Kết quả argc bằng 4. Dấu cách không tách kernel notes.txt; chuỗi `*.conf` không mở glob trong cách gọi có quote; phần tử rỗng được giữ như một đối số rỗng.

Dạng cần dùng cho danh sách đối số là `"${mang[@]}"`, không phải `$mang` hoặc một chuỗi tự ghép bằng dấu cách.

### @ khác * khi ở trong quote

```bash
lab_args "${lab_files[*]}"
```

Dạng `[*]` có quote ghép phần tử thành một từ theo ký tự phân cách của IFS, không giữ bốn đối số riêng. Không thể đáng tin khôi phục lại mọi ranh giới, đặc biệt phần tử có dấu cách và phần tử rỗng, chỉ bằng tách chuỗi đã ghép.

Các dạng khai báo, mở rộng và chỉ số được mô tả trong [Bash manual về arrays](https://www.gnu.org/software/bash/manual/html_node/Arrays.html). Bài chỉ dùng chỉ số không âm để cách đọc rõ; không cần các quy tắc chỉ số âm cho các yêu cầu thực hành.

## 7. Duyệt, thêm, xóa và mảng có khoảng trống

Duyệt giá trị:

```bash
for lab_file in "${lab_files[@]}"; do
    printf 'file=<%s>\n' "$lab_file"
done
```

Thêm một phần tử:

```bash
lab_files+=('new report.txt')
```

Xóa một phần tử theo tên tham số được quote:

```bash
unset 'lab_files[1]'
```

Quote ngăn shell coi dấu ngoặc vuông như một glob trong ngữ cảnh đối số của unset. Phần tử apt.log ở chỉ số 1 bị bỏ; các chỉ số còn lại không tự được dồn lại.

Xem các chỉ số đang có:

```bash
for lab_index in "${!lab_files[@]}"; do
    printf '[%s]=<%s>\n' "$lab_index" "${lab_files[$lab_index]}"
done
```

Sau khi thêm rồi bỏ như trên, có bốn phần tử tại 0, 2, 3, 4. Số phần tử bằng 4 nhưng chỉ số lớn nhất là 4, không phải 3.

Vì vậy một vòng lặp từ 0 đến nhỏ hơn `${#lab_files[@]}` không tổng quát cho mọi mảng chỉ số có khoảng trống. Duyệt giá trị hoặc các chỉ số thực có phù hợp hơn khi mảng đã bị xóa/chỉ định rải rác.

Có thể chủ động đánh chỉ số:

```bash
declare -a lab_sparse=([2]='web' [7]='api')
printf 'count=%s\n' "${#lab_sparse[@]}"
printf 'indices: %s\n' "${!lab_sparse[*]}"
```

Mảng có hai phần tử, không phải tám. Tham chiếu một chỉ số chưa được đặt và `set -u` là những tình huống cần chọn cách mở rộng phù hợp; dùng `${lab_sparse[3]-khong_co}` nếu cần một giá trị thay thế cho phần tử chưa có.

Không dùng `lab_files=($(some_command))` để giữ các dòng bất kỳ: command substitution, word splitting và globbing có thể làm mất ranh giới dữ liệu. Với việc đọc dòng, dùng cơ chế như read/mapfile theo yêu cầu và hỗ trợ phiên bản; không biến danh sách tên tùy ý thành một chuỗi rồi phân tích lại.

## 8. Mảng kết hợp ánh xạ tên sang giá trị

Khi khóa mang ý nghĩa tên dịch vụ, mảng kết hợp dễ đọc hơn quy ước “web là chỉ số 0”:

```bash
declare -A lab_ram_mib=(
    [web]=128
    [api]=256
    [worker]=192
)

printf 'api needs %s MiB per instance\n' "${lab_ram_mib[api]}"
```

`declare -A` tạo associative array, khác `declare -a` tạo indexed array. Không bỏ khai báo rồi kỳ vọng một khóa chuỗi sẽ được tự xử lý như mảng kết hợp; chỉ số của mảng số được đánh giá theo số học.

Khóa không được là chuỗi rỗng. Với các khóa cố định của lab, đọc trực tiếp theo tên là rõ nhất. Không đem chuỗi tùy ý làm chỉ số/syntax rồi giả định mọi phiên bản Bash đều diễn giải mọi lớp mở rộng giống nhau.

### Giá trị rỗng khác khóa chưa có

```bash
lab_ram_mib[optional]=''
printf 'optional=<%s>\n' "${lab_ram_mib[optional]-missing}"
printf 'unknown=<%s>\n' "${lab_ram_mib[unknown]-missing}"
```

optional được đặt nhưng rỗng, nên dạng `-missing` giữ rỗng. unknown chưa có nên dùng missing. Nếu dùng `:-missing`, cả rỗng cũng bị thay, tương tự cơ chế scalar.

### Thứ tự khóa không được coi là thứ tự kế hoạch

```bash
for lab_service in "${!lab_ram_mib[@]}"; do
    printf '%s=<%s>\n' "$lab_service" "${lab_ram_mib[$lab_service]}"
done
```

Vòng lặp in các khóa nhưng không bảo đảm thứ tự alphabet hoặc thứ tự gán. Khi báo cáo cần web, api, worker theo một thứ tự định sẵn, giữ thêm mảng chỉ số:

```bash
lab_service_order=(web api worker)
for lab_service in "${lab_service_order[@]}"; do
    printf '%s %s MiB\n' "$lab_service" "${lab_ram_mib[$lab_service]}"
done
```

Mảng chỉ số quản lý thứ tự; mảng kết hợp quản lý tra giá trị theo tên. Không dùng mảng kết hợp như một cơ sở dữ liệu bền vững: dữ liệu chỉ tồn tại trong ngữ cảnh shell cho tới khi được xuất/lưu theo định dạng riêng.

## 9. Số học số nguyên: $((...)) và ((...))

Mở rộng số học tạo một giá trị dùng trong phép gán hoặc đối số:

```bash
lab_instances=3
lab_per_instance_mib=256
lab_total_mib=$((lab_instances * lab_per_instance_mib))
printf 'total=%s MiB\n' "$lab_total_mib"
```

Kết quả 768 MiB. Bên trong biểu thức, biến có thể được gọi theo tên không cần `$`; dùng ngoặc tròn để thể hiện thứ tự rõ:

```bash
lab_a=$((2 + 3 * 4))
lab_b=$(((2 + 3) * 4))
printf '%s %s\n' "$lab_a" "$lab_b"
```

Hai kết quả là 14 và 20. Các toán tử quen thuộc gồm `+`, `-`, `*`, `/`, `%`, `**`, so sánh và các phép gán kết hợp.

Cấu trúc lệnh số học có thể sửa biến:

```bash
lab_done=0
((lab_done += 2))
printf '%s\n' "$lab_done"
```

Không viết `lab_total=3*256` rồi kỳ vọng một scalar thông thường tự tính 768; chuỗi đó chưa qua ngữ cảnh số học.

### Chia nguyên và phần dư

```bash
lab_total=7
lab_groups=3
printf 'quotient=%s remainder=%s\n' \
  "$((lab_total / lab_groups))" "$((lab_total % lab_groups))"
```

Kết quả là thương 2 và dư 1. Bash không thực hiện số thực thập phân tổng quát; `7 / 3` không trả 2.3333. Nếu cần trung bình có phần lẻ, chọn awk, bc hoặc công cụ số phù hợp rồi kiểm soát định dạng/locale của nó.

Kiểm tra mẫu số trước khi chia. Bash phát hiện chia cho 0 nhưng không tự sửa dữ liệu hay chọn kết quả thay thế đúng nghiệp vụ.

Số học dùng số nguyên độ rộng cố định và không kiểm tra tràn như một hệ tính toán độ chính xác tùy ý. Những số nhỏ của lab phù hợp; không dùng biểu thức dung lượng cực lớn mà không kiểm tra giới hạn.

## 10. Mã kết thúc của ((...)) không phải kết quả phép tính

Một lệnh `(( bieu_thuc ))` trả status 0 nếu giá trị biểu thức khác 0; trả status 1 nếu giá trị biểu thức bằng 0. Đây là cách nó dùng được trong điều kiện:

```bash
lab_remaining=0
if (( lab_remaining > 0 )); then
    printf '%s\n' 'Con dung luong'
else
    printf '%s\n' 'Khong con dung luong duong'
fi
```

Biểu thức điều kiện bằng 0 không có nghĩa cú pháp số học hỏng; đó là false theo mục đích kiểm tra.

Quan sát hậu tăng:

```bash
lab_count=0
((lab_count++))
lab_status=$?
printf 'count=%s status=%s\n' "$lab_count" "$lab_status"
```

Biến đã thành 1 nhưng status là 1 vì giá trị biểu thức hậu tăng là giá trị cũ 0. Nếu phiên/script đang bật `set -e`, đặt một lệnh như vậy ở vị trí chịu tác động của errexit có thể làm luồng chạy dừng sớm.

Khi mục đích chỉ là cập nhật một biến từ dữ liệu hợp lệ, có thể viết rõ phép gán:

```bash
lab_count=$((lab_count + 1))
```

Không xem việc đổi hậu tăng thành tiền tăng là cách loại bỏ mọi ảnh hưởng status: bất kỳ biểu thức lệnh số học nào cho kết quả 0 vẫn có quy tắc true/false đó.

Mặt khác, `return 768` trong một hàm không phải cách gửi kết quả tính 768 cho người gọi. Return/exit dùng mã trạng thái hữu hạn, không phải kênh dữ liệu số tùy ý. Trả dữ liệu qua stdout hoặc cơ chế biến có hợp đồng rõ, rồi giữ riêng status cho thành công/thất bại.

## 11. Số có zero đầu và dữ liệu từ bên ngoài

Trong số học Bash, hằng có zero đầu có thể được hiểu theo cơ số 8:

```bash
printf '%s\n' "$((010))"
```

Kết quả là 8. Chuỗi `08` không phải một hằng bát phân hợp lệ. Đối với đầu vào đã biết phải là số thập phân, có thể chỉ rõ cơ số 10 **sau khi xác minh chuỗi**.

Ví dụ chỉ chấp nhận 1 đến 6 chữ số, rồi xét miền 1–3600:

```bash
lab_raw_seconds='0008'
if [[ $lab_raw_seconds =~ ^[0-9]{1,6}$ ]]; then
    lab_seconds=$((10#$lab_raw_seconds))
    if (( lab_seconds >= 1 && lab_seconds <= 3600 )); then
        printf 'seconds=%s\n' "$lab_seconds"
    else
        printf '%s\n' 'Gia tri nam ngoai 1..3600' >&2
    fi
else
    printf '%s\n' 'Can 1..6 chu so thap phan' >&2
fi
```

Kết quả là seconds=8. Giới hạn chiều dài ngăn chuỗi số tùy ý quá lớn đi vào phép tính mẫu; kiểm tra miền còn xác nhận ý nghĩa thời gian được phép.

`10#` ở đây giải quyết cách hiểu cơ số của chuỗi chữ số không âm. Nó không phải bộ lọc nhận mọi chuỗi như dấu âm, ký hiệu đơn vị hoặc biểu thức tùy ý. Nếu yêu cầu có số âm, phải thiết kế quy tắc dấu và cơ số tương ứng riêng.

Đặc biệt, giá trị biến trong ngữ cảnh số học có thể được Bash đánh giá tiếp như **biểu thức**, không chỉ đọc như một chuỗi chữ số. Dữ liệu tên biến, biểu thức hoặc chỉ số mảng có thể tạo tác dụng ngoài ý định; không đưa đầu vào chưa kiểm soát vào `$((...))`, `((...))`, `let`, `declare -i` hoặc chỉ số mảng số.

Những quy tắc cơ số, đánh giá giá trị biến và tràn số được nêu trong [Bash manual về Shell Arithmetic](https://www.gnu.org/software/bash/manual/html_node/Shell-Arithmetic.html). Quote ở bên ngoài không thay thế việc kiểm tra định dạng số và miền giá trị.

## 12. Hàm chia sẻ trạng thái nếu không khai báo local

Ví dụ:

```bash
lab_mode='global'
lab_change_mode() {
    lab_mode='changed'
}
lab_change_mode
printf '%s\n' "$lab_mode"
```

Kết quả là changed. Hàm gọi bình thường chạy trong shell hiện tại; phép gán không khai báo local có thể thay biến mà người gọi đang dùng.

Dùng local để tạo giá trị thuộc lần gọi hàm:

```bash
lab_mode='global'
lab_show_mode() {
    local lab_mode='inside-function'
    printf 'inside=%s\n' "$lab_mode"
}
lab_show_mode
printf 'outside=%s\n' "$lab_mode"
```

Bên trong thấy inside-function; sau khi hàm trở về, bên ngoài vẫn là global. Tên local che tên cùng tên ở phạm vi gọi trong thời gian hàm hoạt động.

### Phạm vi động của Bash

Một hàm được gọi bên trong có thể nhìn thấy local của hàm gọi nó:

```bash
lab_report_label() {
    printf 'helper sees=%s\n' "$lab_label"
}

lab_outer() {
    local lab_label='local-of-outer'
    lab_report_label
}

lab_label='global-label'
lab_outer
printf 'outside=%s\n' "$lab_label"
```

Helper thấy local-of-outer. Sau đó ngoài hàm vẫn là global-label. Đây là **dynamic scoping**: đường gọi hàm ảnh hưởng giá trị được nhìn thấy, không chỉ vị trí chữ của định nghĩa hàm trong tệp.

Nếu helper gán `lab_label=...` mà không có local riêng, nó có thể tác động local của outer đang được nhìn thấy. Vì thế dùng tên tạm local ở mỗi hàm và truyền dữ liệu tường minh giúp giảm phụ thuộc ngầm.

Quy tắc phạm vi và che biến được mô tả trong [Bash manual về Shell Functions](https://www.gnu.org/software/bash/manual/html_node/Shell-Functions.html). Không gán cho local một nghĩa block scope giống mọi ngôn ngữ khác.

## 13. Local có phạm vi hàm, không phải từng cặp ngoặc nhọn

```bash
lab_scope_demo() {
    if true; then
        local lab_note='created-in-if'
    fi
    printf 'still visible=%s\n' "$lab_note"
}
lab_scope_demo
```

Local vẫn có hiệu lực sau if trong cùng lần gọi hàm. Một khối `{ ...; }` cũng không tự tạo một phạm vi local mới.

`local` dùng bên ngoài hàm là sai ngữ cảnh. Ngược lại, `declare` bên trong hàm thông thường tạo biến local trừ khi chọn cơ chế riêng; vì vậy không suy một mảng declare trong hàm sẽ tồn tại ở ngoài sau khi hàm kết thúc.

Khai báo mảng local rõ ràng:

```bash
lab_list_services() {
    local -a lab_services=(web api worker)
    local lab_service
    for lab_service in "${lab_services[@]}"; do
        printf '%s\n' "$lab_service"
    done
}
lab_list_services
```

Các giá trị thuộc lần gọi hàm. Nếu chương trình cần đưa danh sách ra ngoài, thiết kế kênh truyền dữ liệu; đừng vô tình dùng biến global như một vùng lưu chung cho mọi hàm.

### Tách khai báo và lệnh có thể thất bại

Trong hàm có command substitution, nên tách:

```bash
lab_capture_message() {
    local lab_message
    lab_message=$(printf '%s' 'Ubuntu lab') || return
    printf '%s\n' "$lab_message"
}
```

Nếu gộp `local lab_message=$(some_command)`, mã thấy được ở cấp lời gọi có thể là mã của builtin local, làm che trạng thái lệnh substitution. Tách phép gán giúp kiểm tra thất bại tại đúng nơi.

Ví dụ dùng printf vô hại để minh họa cú pháp. Với lệnh thật, nếu cần thêm chẩn đoán trước return, phải lưu status ngay trước khi một lệnh khác thay `$?`.

## 14. Shell con, command substitution và source

### Ngoặc tròn tạo môi trường con

```bash
lab_state='parent'
(
    lab_state='subshell'
    printf 'inside=%s\n' "$lab_state"
)
printf 'outside=%s\n' "$lab_state"
```

Bên ngoài vẫn parent. Shell con bắt đầu với trạng thái được kế thừa nhưng thay đổi biến ở trong không cập nhật ngược shell cha.

Khối ngoặc nhọn là khác:

```bash
{ lab_state='same-shell'; }
printf '%s\n' "$lab_state"
```

Kết quả là same-shell vì khối này chạy trong shell hiện tại ở cách gọi thông thường, không qua pipeline hay ngữ cảnh tạo môi trường con khác.

### Command substitution giữ đầu ra, không giữ các phép gán bên trong

```bash
lab_state='parent'
lab_captured=$(lab_state='child'; printf '%s' "$lab_state")
printf 'captured=%s state=%s\n' "$lab_captured" "$lab_state"
```

captured là child, còn state vẫn parent. Dạng `$(...)` đang dùng có môi trường thực thi riêng; dữ liệu chuyển về qua stdout. Nó loại newline cuối và không phù hợp làm kênh chuyên chở mọi byte nhị phân có NUL.

Tương tự, các chặng pipeline trong Bash thường chạy ở môi trường con, có ngoại lệ theo tùy chọn như lastpipe. Không xây thuật toán dựa trên giả định một biến được gán bởi `read` phía phải pipe luôn cập nhật được shell cha.

### Chạy script khác source

- `bash script.sh`: khởi chạy Bash mới để đọc script; biến trong nó không tự gán ngược shell gọi.
- `source script.sh` hoặc `. script.sh`: đọc lệnh vào shell hiện tại, có thể đổi biến, thư mục, tùy chọn và định nghĩa hàm của phiên đó.

Không source một tệp chỉ để “cho biến còn lại sau chạy” mà chưa xem toàn bộ tác dụng của tệp. Khi một script vốn dùng exit được source, nó có thể kết thúc shell hiện tại. Chọn hợp đồng của thư viện nguồn và chương trình chạy độc lập rõ ràng.

## 15. Ví dụ tổng hợp: tính kế hoạch RAM bằng mảng và local

### Dữ kiện

Kế hoạch giả lập có:

| Dịch vụ | Số instance | MiB cho một instance | Tổng MiB |
| --- | ---: | ---: | ---: |
| web | 2 | 128 | 256 |
| api | 3 | 256 | 768 |
| worker | 1 | 192 | 192 |
| Tổng | 6 | — | 1216 |

Ngân sách mặc định là 2048 MiB, còn 832 MiB sau kế hoạch. Đây là tổng định mức tĩnh, không bao gồm RAM cho hệ điều hành, cache, đỉnh tải hoặc overhead; không dùng kết quả để kết luận máy thật đủ tài nguyên triển khai.

### Lưu và chạy script lab

Tạo thư mục mới:

```bash
lab_script_dir=$(mktemp -d) &&
  printf 'Thu muc script lab: %s\n' "$lab_script_dir"
```

Chỉ tiếp tục khi thành công. Tạo tệp trong lab:

```bash
cat > "$lab_script_dir/resource-plan.sh" <<'BASH_SCRIPT'
#!/bin/bash

lab_plan() {
    local lab_budget_input=$1
    local lab_budget_mib

    if [[ ! $lab_budget_input =~ ^[0-9]{1,7}$ ]]; then
        printf '%s\n' 'Ngan sach phai gom 1..7 chu so thap phan' >&2
        return 2
    fi

    lab_budget_mib=$((10#$lab_budget_input))
    if (( lab_budget_mib < 1 )); then
        printf '%s\n' 'Ngan sach phai lon hon 0 MiB' >&2
        return 2
    fi

    local -a lab_services=(web api worker)
    local -A lab_instances=([web]=2 [api]=3 [worker]=1)
    local -A lab_mib_each=([web]=128 [api]=256 [worker]=192)
    local lab_service
    local lab_count
    local lab_each
    local lab_subtotal
    local lab_total_mib=0
    local lab_total_instances=0
    local lab_remaining_mib

    printf '%-10s %9s %12s %12s\n' \
        'service' 'instances' 'MiB_each' 'MiB_total'

    for lab_service in "${lab_services[@]}"; do
        lab_count=${lab_instances[$lab_service]}
        lab_each=${lab_mib_each[$lab_service]}
        lab_subtotal=$((lab_count * lab_each))
        lab_total_mib=$((lab_total_mib + lab_subtotal))
        lab_total_instances=$((lab_total_instances + lab_count))
        printf '%-10s %9d %12d %12d\n' \
            "$lab_service" "$lab_count" "$lab_each" "$lab_subtotal"
    done

    printf 'instances=%d total_mib=%d budget_mib=%d\n' \
        "$lab_total_instances" "$lab_total_mib" "$lab_budget_mib"

    if (( lab_total_mib > lab_budget_mib )); then
        printf '%s\n' 'Ke hoach vuot ngan sach mau' >&2
        return 1
    fi

    lab_remaining_mib=$((lab_budget_mib - lab_total_mib))
    printf 'remaining_mib=%d\n' "$lab_remaining_mib"
    return 0
}

if (( $# > 1 )); then
    printf 'Cach dung: bash %s [budget_mib]\n' "$0" >&2
    exit 2
fi

lab_plan "${1-2048}"
BASH_SCRIPT
```

Script nhận tối đa một đối số. `${1-2048}` dùng mặc định khi chưa có đối số; một đối số được truyền rõ là chuỗi rỗng không tự thành 2048 mà bị phần xác minh từ chối.

Mảng số liệu là các giá trị tin cậy cố định trong mã. Chỉ ngân sách đến từ đối số và được kiểm tra trước phép số học. Nếu sau này tải cả các mảng từ tệp ngoài, cũng cần kiểm tra số đếm và định mức trước khi tính; không xem phần kiểm tra ngân sách là đã kiểm tra mọi nguồn dữ liệu.

Kiểm tra cú pháp rồi chạy:

```bash
bash -n "$lab_script_dir/resource-plan.sh" &&
  bash "$lab_script_dir/resource-plan.sh"
```

Không cần chmod vì đang gọi Bash đọc tệp. `bash -n` kiểm tra cú pháp, không chứng minh số liệu hay mọi hành vi lúc chạy đúng; lần chạy với dữ liệu biết trước mới cho phép đối chiếu kết quả cụ thể.

### Các lần thử có kết quả dự kiến

```bash
bash "$lab_script_dir/resource-plan.sh" 2048
bash "$lab_script_dir/resource-plan.sh" 1216
bash "$lab_script_dir/resource-plan.sh" 1000
bash "$lab_script_dir/resource-plan.sh" '2+2'
```

| Đầu vào | Dữ liệu kết quả chính | Status |
| --- | --- | ---: |
| 2048 | Tổng 1216, còn 832 MiB | 0 |
| 1216 | Tổng 1216, còn 0 MiB | 0 |
| 1000 | Kế hoạch vượt ngân sách, không báo remaining thành công | 1 |
| `2+2` | Từ chối vì không phải chuỗi chữ số theo hợp đồng | 2 |

Lưu `$?` ngay sau **từng** lần chạy nếu cần xác nhận status. Các mã 1 và 2 do script này chọn theo hợp đồng, không phải quy tắc tự động cho mọi chương trình Bash.

Ngân sách bằng đúng tổng là một kết quả thành công với 0 MiB còn lại. Script dùng if và return rõ thay vì để một lệnh `((lab_remaining_mib = ...))` vô tình quyết định status từ giá trị 0.

Dữ liệu bảng được in ra stdout; thông báo lỗi đi stderr. Một bảng đã được in trước thông báo vượt ngân sách không có nghĩa cả lệnh thành công. Người gọi phải xem status để hiểu kết quả kiểm tra kế hoạch.

## 16. Lỗi thường gặp và cách nhận biết

| Dấu hiệu | Nguyên nhân cần kiểm tra |
| --- | --- |
| Gán biến lại báo command not found | Có dấu cách quanh `=` hay đang viết nhầm thành lệnh không? |
| Đường dẫn có dấu cách thành nhiều đối số | Phép mở rộng khi sử dụng có thiếu quote không? |
| Hàm ghi đè giá trị người gọi | Biến tạm có thiếu local không; có va tên do phạm vi động không? |
| Biến của script không tồn tại sau chạy | Script chạy trong Bash mới; có đang nhầm với source không? |
| Chương trình con không thấy giá trị | Biến đã được export hoặc truyền như đối số chưa? |
| Export mảng không giữ danh sách ở con | Môi trường không mang mảng Bash native theo cách đó |
| Duyệt mảng bỏ sót phần tử | Có dùng số phần tử như giới hạn chỉ số cho mảng rải rác không? |
| Tên khóa chuỗi biến thành chỉ số lạ | Mảng đã được khai báo -A hay đang là mảng số? |
| `08` báo lỗi số | Zero đầu bị hiểu theo cơ số; dữ liệu đã xác minh là thập phân chưa? |
| 7/3 chỉ cho 2 | Bash đang làm số học nguyên |
| Bộ đếm tăng nhưng status khác 0 | Biểu thức hậu tăng hoặc biểu thức có giá trị 0 |
| Local chứa đầu ra nhưng lỗi lệnh bị che | Có gộp local và command substitution trong một lệnh không? |

Khi kiểm tra dữ liệu, chỉ in các tên lab cụ thể bằng declare -p hoặc printf. Một biến rỗng, một phần tử rỗng và một tên chưa được đặt có thể nhìn giống nhau nếu chỉ echo mà không có dấu bao hoặc phép kiểm tra phù hợp.

Không thêm eval để “giải thích lại” một chuỗi thành mảng hay số. Nếu ranh giới dữ liệu đã mất do ghép chuỗi, sửa cách biểu diễn và truyền đối số ở nguồn sẽ rõ hơn tạo thêm tầng phân tích shell.

## 17. Bài thực hành và hướng đối chiếu

### Đề bài

1. Tạo biến `lab_title='Ubuntu Server'`; dùng hàm lab_args chứng minh một lần có quote giữ được một đối số. In thêm hậu tố `_notes` bằng ngoặc nhọn đúng tên.
2. Tạo mảng gồm `Ubuntu Server`, `apt.log` và chuỗi rỗng. Nêu số đối số khác nhau khi truyền bằng `"${mang[@]}"` và `"${mang[*]}"`.
3. Tạo mảng chỉ có chỉ số 2 và 7. Xác định số phần tử và giải thích vì sao không nên duyệt từ 0 đến nhỏ hơn số phần tử.
4. Với tổng 7 việc chia cho 3 nhóm, tính thương nguyên và phần dư. Có được coi thương 2 là trung bình thập phân chính xác không?
5. Giải thích vì sao `((lab_count++))` khi count bắt đầu bằng 0 có thể trả status 1 dù biến đã tăng.
6. Viết một hàm dùng local che biến global, rồi gọi một helper nhìn thấy giá trị local đó. Giải thích phạm vi động.
7. Chạy script kế hoạch với 2048, 1216 và 1000. Ghi cả tổng, phần dư hoặc thông báo vượt và status ngay sau mỗi lần.
8. Vì sao cần từ chối `2+2` trước số học khi hợp đồng đầu vào chỉ cho số thập phân không âm?

### Hướng đối chiếu

**Câu 1:** Quote phép mở rộng giữ một đối số; `${lab_title}_notes` có quote quanh toàn từ cho giá trị `Ubuntu Server_notes`. Ngoặc nhọn xác định tên, không tự thay quote.

**Câu 2:** Với @ có quote, hàm nhận ba đối số, gồm một đối số rỗng. Với * có quote, nó nhận một chuỗi ghép; ranh giới ban đầu không còn được giữ thành ba đối số.

**Câu 3:** Có hai phần tử. Chỉ số không phải 0 và 1; duyệt các giá trị hoặc các chỉ số qua `${!mang[@]}` để lấy đúng những mục tồn tại.

**Câu 4:** Thương là 2, dư là 1. Số học nguyên không trả phần thập phân của 7/3; cần công cụ phù hợp khi đầu ra yêu cầu 2.333... hoặc một định dạng thập phân cụ thể.

**Câu 5:** Giá trị biểu thức hậu tăng là giá trị cũ 0. Lệnh số học xem 0 là false nên trả 1; việc cập nhật biến và quy tắc status là hai thông tin khác nhau.

**Câu 6:** Helper gọi từ outer thấy biến local của outer nếu nó không có local cùng tên che tiếp. Sau khi outer trở về, biến global lộ lại và không đổi trong ví dụ chỉ đọc.

**Câu 7:** Tổng luôn 1216 MiB cho dữ liệu cố định. Ngân sách 2048 còn 832/status 0; 1216 còn 0/status 0; 1000 vượt/status 1. Đây chỉ là kế hoạch định mức mẫu, không đo bộ nhớ thực.

**Câu 8:** Bash có thể đánh giá biểu thức, còn hợp đồng yêu cầu một giá trị số được biểu diễn bằng chữ số. Chấp nhận biểu thức làm thay ngôn ngữ đầu vào và có thể mở thêm các lớp diễn giải không mong muốn; xác minh chuỗi và miền số trước khi tính.

### Tiêu chí hoàn thành

Người học chọn được scalar hay mảng theo ranh giới dữ liệu, dùng quote khi mở rộng và truyền biến qua tiến trình có chủ đích. Các phép tính có đơn vị, giới hạn và dữ liệu đã xác minh; hàm dùng local cho trạng thái tạm và trả status tách khỏi dữ liệu kết quả.

Khi viết script Ubuntu, mỗi biến cần có vai trò rõ: giá trị cấu hình, phần tử danh sách, số đếm hay tham số cho lệnh con. Kiểm soát cách biểu diễn cùng phạm vi của những giá trị đó giúp script có hành vi có thể dự đoán trước khi đưa vào công việc quản trị thật.