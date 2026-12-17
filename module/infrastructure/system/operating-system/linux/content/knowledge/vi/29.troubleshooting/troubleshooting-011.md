# Đối chiếu cấu hình trước và sau thay đổi, hoàn tác và kiểm chứng

## Mục tiêu

Sau bài này, bạn có thể:

- Lập một mốc cấu hình đã hoạt động tốt trước khi chỉnh sửa hệ thống Linux.
- Đọc khác biệt giữa hai phiên bản và tìm đúng phần thay đổi liên quan đến triệu chứng.
- Hoàn tác trong phạm vi cần thiết, không ghi đè công việc của người khác.
- Chứng minh dịch vụ đã phục hồi bằng cấu hình, trạng thái chạy và kết quả sử dụng thực tế.

Môi trường thực hành là Ubuntu dùng systemd. Ví dụ chính sử dụng một website Nginx chỉ nghe trên loopback trong máy ảo. Các nguyên tắc áp dụng được cho máy trạm và máy chủ; tên dịch vụ, vị trí cấu hình và công cụ nạp lại có thể khác giữa các bản phân phối.

> Chỉ thực hành trên máy bạn sở hữu hoặc được phép quản trị. Những lệnh ghi vào `/etc`, nạp lại dịch vụ và tạo lỗi trong bài dành cho máy ảo thử nghiệm, không dành cho máy chủ đang phục vụ người dùng.

## 1. Ba câu hỏi khác nhau cần trả lời

Một thay đổi có thể đúng trên đĩa nhưng chưa có hiệu lực, hoặc đã có hiệu lực nhưng gây kết quả sai. Vì vậy, hãy tách ba lớp kiểm tra:

| Lớp | Câu hỏi | Bằng chứng điển hình |
|---|---|---|
| Cấu hình lưu trữ | Tệp, quyền truy cập, liên kết và các tệp được include đã trở về trạng thái nào? | Bản sao, `diff`, checksum, `stat`, đích symlink |
| Cấu hình và trạng thái chạy | Tiến trình nào đang chạy, cấu hình nào được nạp, cổng nào đang lắng nghe? | Đường dẫn cấu hình của tiến trình, thời điểm reload, trạng thái unit, socket và nhật ký |
| Hành vi thực tế | Tác vụ người dùng cần đã hoạt động đúng chưa? | Mã HTTP và nội dung, đăng nhập mới, phân giải DNS, một thao tác nghiệp vụ thử nghiệm |

**Baseline** là mốc tham chiếu trước thay đổi. **Last known good** là mốc đã có bằng chứng hoạt động tốt. Một tệp có tên `backup.conf` chưa chắc là last known good: nó có thể được chép sau khi lỗi đã xuất hiện.

Một kết luận tốt cần chỉ rõ:

1. Baseline được lấy khi nào, trên máy nào, ở phiên bản phần mềm nào?
2. Giữa baseline và lúc phát sinh lỗi đã có những thay đổi gì?
3. Hoàn tác phần nào, bằng cơ chế nào?
4. Phép thử nào chứng minh trạng thái phục hồi?

Nếu không có baseline, trước tiên giữ lại hiện trạng và dựng dòng thời gian từ hệ thống quản lý cấu hình, lịch sử triển khai, nhật ký và bản sao lưu đã có. Không thể suy ra chính xác cấu hình cũ chỉ từ một thông báo lỗi.

## 2. Chuẩn bị trước khi thay đổi

### 2.1. Chốt phạm vi và điều kiện dừng

Trước khi sửa, ghi một phiếu thay đổi ngắn:

```text
Mã: CHG-LAB-ROOT
Phạm vi: một tệp cấu hình website thử nghiệm
Mục đích: thử thay đổi đường dẫn tài liệu
Không thay đổi: phiên bản Nginx, unit systemd, nội dung bản v1
Thành công: HTTP 200 và đúng nội dung đã dự kiến
Phải hoàn tác: cấu hình không hợp lệ hoặc phép thử chức năng thất bại
Bản phục hồi: tệp cấu hình trước thay đổi đã được đối chiếu
Người thực hiện: người quản trị máy ảo
```

Trên hệ thống thật, bổ sung người phụ trách, thời gian bảo trì, tác động dự kiến, thời hạn thử sửa tiếp và kênh truy cập cứu hộ. Không thay mạng, tường lửa hoặc SSH từ xa khi chỉ có duy nhất một phiên SSH mà không có đường khôi phục phù hợp.

Nếu nhiều người hoặc công cụ tự động cùng sửa cấu hình, thống nhất khoảng thời gian không có thay đổi cạnh tranh. Khi thấy khác biệt ngoài dự kiến, dừng và xác minh trước khi chép baseline trở lại. Một bản sao cũ có thể xóa mất thay đổi hợp lệ vừa được triển khai.

### 2.2. Lưu đủ dữ kiện, không chỉ nội dung tệp

| Dữ kiện cần giữ | Vì sao cần |
|---|---|
| Tệp chính và các include/drop-in trong phạm vi | Sửa một tệp không bảo đảm nó là nguồn cấu hình cuối cùng |
| Tệp đã tồn tại hay được tạo mới | Hoàn tác tệp mới thường là gỡ đúng tệp mới, không phải khôi phục một tệp rỗng |
| Loại tệp và đích symlink | Chép nhầm qua symlink có thể sửa một đích ngoài dự kiến |
| Owner, group, mode; ACL/xattr nếu có | Nội dung đúng nhưng quyền sai vẫn có thể làm dịch vụ lỗi |
| Phiên bản ứng dụng, gói và nhân đang chạy | Cùng cấu hình nhưng phần mềm khác phiên bản có thể xử lý khác |
| Bằng chứng hành vi trước thay đổi | Có cơ sở định lượng để so sánh sau thay đổi và sau hoàn tác |
| Thời điểm, múi giờ và lệnh áp dụng | Liên hệ được thao tác với nhật ký và triệu chứng |

Ví dụ lệnh chỉ đọc để ghi nhận bối cảnh Ubuntu:

```bash
date -Is
cat /etc/os-release
uname -r
dpkg-query -W nginx nginx-common
```

Khi dùng các lệnh mẫu, thay tên gói bằng đúng gói liên quan trên máy. Không cần thu thập toàn bộ máy để xử lý một thay đổi nhỏ.

Lưu bản sao ngoài thư mục mà ứng dụng tự động quét cấu hình. Ví dụ, không đặt bản sao đuôi `.conf` vào một thư mục đang được include theo mẫu `*.conf`. Bản sao đó có thể vô tình trở thành cấu hình thứ hai.

Tệp cấu hình, bản dump và diff có thể chứa khóa, mật khẩu hoặc địa chỉ nội bộ. Lưu chúng trong thư mục riêng có quyền hạn chế; chỉ trích phần cần thiết và che bí mật trước khi chia sẻ.

### 2.3. Giới hạn của các loại bản sao

- Một bản sao tệp chỉ giúp phục hồi phạm vi tệp đó.
- Checksum xác nhận nội dung byte giống nhau, không chứng minh dịch vụ hoạt động tốt và không kiểm tra owner hay mode.
- Sao chép cấu hình không khôi phục các giao dịch đã ghi vào cơ sở dữ liệu.
- Snapshot máy ảo có thể hữu ích, nhưng khôi phục snapshot cũ có thể làm mất dữ liệu mới; phải hiểu phạm vi ổ đĩa và tính nhất quán của ứng dụng.
- Git thuận tiện để xem lịch sử nội dung văn bản, nhưng không thay thế bản sao đầy đủ của metadata hay dữ liệu ứng dụng. Không đưa bí mật lên kho không phù hợp.

## 3. Đọc và diễn giải khác biệt

### 3.1. Dùng unified diff

Quy ước đặt bản trước ở bên trái, bản sau ở bên phải:

```bash
diff -u -- /duong-dan/before.conf /duong-dan/after.conf
```

Ví dụ:

```diff
--- before.conf
+++ after.conf
@@ -1,4 +1,4 @@
 server {
     listen 127.0.0.1:8088;
-    root /srv/www/rollback-lab/v1;
+    root /srv/www/rollback-lab/missing;
 }
```

Cách đọc:

- `---` chỉ tệp trước, `+++` chỉ tệp sau.
- Dòng bắt đầu bằng `-` đã bị bỏ hoặc thay thế.
- Dòng bắt đầu bằng `+` đã được thêm.
- Dòng bắt đầu bằng khoảng trắng là ngữ cảnh giữ nguyên.
- `@@` mô tả vị trí và số dòng của từng vùng khác biệt, không phải thông báo lỗi.

GNU `diff` trả về `0` khi không khác, `1` khi có khác biệt và `2` khi gặp lỗi so sánh. Vì vậy, mã `1` không có nghĩa là tệp bị hỏng. [Tài liệu GNU Diffutils](https://www.gnu.org/software/diffutils/manual/diffutils.pdf)

Khi ghi nhận kết quả trong Bash:

```bash
rc=0
diff -u -- "$BEFORE" "$AFTER" > "$DIFF_REPORT" || rc=$?
case "$rc" in
    0) printf 'Hai tệp giống nhau\n' ;;
    1) printf 'Có khác biệt, hãy đọc báo cáo\n' ;;
    *) printf 'So sánh thất bại, mã=%s\n' "$rc" ;;
esac
```

Các biến trên là tên đại diện, phải được gán trước. Cách bắt mã này cũng tránh việc một script dùng `set -e` dừng ngoài ý muốn khi `diff` tìm thấy khác biệt.

### 3.2. So sánh có ý nghĩa với ứng dụng

Đừng chỉ đếm số dòng khác. Hãy hỏi:

1. Dòng đó có nằm trong tệp được ứng dụng đọc không?
2. Có nguồn khác ghi đè giá trị đó không?
3. Khác biệt là dự kiến hay là thay đổi ngoài phạm vi?
4. Giá trị mới có giải thích được triệu chứng không?
5. Cấu hình trên đĩa đã được nạp chưa?

Không mặc định bỏ toàn bộ khoảng trắng hoặc chú thích trước khi so sánh. Khoảng trắng có ý nghĩa trong YAML; việc chuẩn hóa quá mạnh còn có thể che mất dấu vết cần thiết.

Ngoài nội dung, kiểm tra metadata của đúng đường dẫn:

```bash
stat -c '%F %a %U:%G %n' -- /duong-dan/cau-hinh
readlink -- /duong-dan/cau-hinh
```

`readlink` chỉ hữu ích khi đường dẫn là symlink; tệp thường có thể khiến lệnh trả mã khác không. Khi có ACL hoặc thuộc tính mở rộng, kiểm tra thêm bằng công cụ tương ứng đã có trên máy.

### 3.3. Phân biệt bản dump từ đĩa với trạng thái đã nạp

Nginx có `nginx -t` để kiểm tra cấu hình và `nginx -T` để kiểm tra rồi in các tệp cấu hình. Bản dump này giúp tìm include, nhưng không phải bản chụp cấu hình đang nằm trong bộ nhớ của tiến trình đang chạy. [Tham số dòng lệnh Nginx](https://nginx.org/en/docs/switches.html)

Với systemd, `systemctl cat` in tệp unit và drop-in trên đĩa; chúng có thể chưa khớp với trạng thái manager đã đọc. `daemon-reload` đọc lại unit, còn `reload` yêu cầu dịch vụ đọc lại cấu hình riêng. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html)

Bởi vậy, không thể kết luận “đã áp dụng” chỉ vì `grep` thấy giá trị mới trong một tệp. Cần thêm bằng chứng nạp cấu hình và phép thử chức năng.

## 4. Thiết kế và thực hiện hoàn tác

### 4.1. Hoàn tác nhỏ nhất có thể kiểm soát

Quy trình tổng quát:

```text
Giữ hiện trạng lỗi
    ↓
Đối chiếu baseline và các thay đổi cạnh tranh
    ↓
Chọn tập tệp/thành phần tối thiểu cần phục hồi
    ↓
Phục hồi nội dung và metadata phù hợp
    ↓
Kiểm tra cấu hình trước khi kích hoạt
    ↓
Nạp lại theo cơ chế của thành phần
    ↓
Kiểm chứng hành vi và theo dõi lỗi mới
```

Trước khi phục hồi, giữ bản cấu hình lỗi và nhật ký cần thiết. Nếu chỉ có một thay đổi được thử nghiệm, việc đưa đúng thay đổi đó về baseline giúp kiểm tra giả thuyết nguyên nhân rõ hơn. Nếu có nhiều thay đổi đồng thời, phải xem quan hệ phụ thuộc; không hoàn tác một nửa bộ cấu hình bắt buộc đi cùng nhau.

Nếu kiểm tra cấu hình sau phục hồi thất bại, không tiếp tục reload hoặc restart một cách máy móc. Có thể baseline thiếu include, binary đã khác phiên bản hoặc có thay đổi ngoài phạm vi chưa được ghi nhận.

### 4.2. Không dùng một cơ chế hoàn tác cho mọi loại thay đổi

| Loại thay đổi | Phạm vi cần suy xét |
|---|---|
| Một tệp cấu hình ứng dụng | Tệp, include liên quan, metadata và thao tác nạp lại |
| Unit systemd/drop-in | Đúng tệp unit hoặc drop-in đã thay đổi, cấu hình manager và cách khởi động dịch vụ |
| Mạng với Netplan | Các nguồn YAML liên quan, cấu hình mạng thực tế và đường truy cập cứu hộ |
| Gói APT hoặc ứng dụng Snap | Phiên bản phần mềm cùng dữ liệu/cấu hình tương thích, không chỉ một tệp trong `/etc` |
| Nhân Linux hoặc nâng cấp Ubuntu LTS | Kế hoạch khởi động/phục hồi hệ thống và dữ liệu, không phải thao tác chép trả cấu hình đơn lẻ |
| Thay đổi schema hoặc dữ liệu | Quy trình phục hồi riêng có đánh giá mất dữ liệu và tương thích ứng dụng |

Bài này không cung cấp lệnh hạ cấp hệ điều hành hoặc hoàn tác dữ liệu. Việc khôi phục cấu hình thành công không chứng minh một nâng cấp gói, nhân hay LTS đã được đảo ngược.

Một lưu ý với systemd: `systemctl revert` đưa unit về bản của nhà cung cấp và có thể xóa nhiều drop-in tùy biến. Nó không có nghĩa “hoàn tác đúng lần sửa gần nhất”. Muốn bỏ một thay đổi nhỏ, hãy xác định chính xác tệp liên quan trước. [Phần revert trong systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html#revert%20UNIT%E2%80%A6)

## 5. Ví dụ xuyên suốt: cấu hình hợp lệ nhưng website trả sai

### 5.1. Tình huống và tiêu chí

Trong máy ảo Ubuntu thử nghiệm:

- Nginx và `curl` đã được cài; Nginx đang hoạt động bình thường.
- Cấu hình Nginx chuẩn của máy có include `/etc/nginx/conf.d/*.conf` trong khối `http`.
- Cổng TCP `8088` chưa được sử dụng.
- Chưa có tệp `/etc/nginx/conf.d/rollback-lab.conf` và thư mục `/srv/www/rollback-lab`.
- Chỉ người thực hành đang sửa cấu hình, không có hệ thống tự động triển khai đè lên nó.

Nếu chưa có Nginx, chuẩn bị máy ảo trước theo [hướng dẫn cài Nginx của Ubuntu](https://documentation.ubuntu.com/server/how-to/web-services/install-nginx/). Không ghép bước cài hoặc nâng cấp gói vào lần thử hoàn tác này.

Mục tiêu là quan sát ba trạng thái:

| Giai đoạn | Cấu hình root | Kết quả yêu cầu `/health.txt` |
|---|---|---|
| Trước thay đổi | Thư mục `v1` có dữ liệu | HTTP 200, nội dung `release=v1` |
| Sau thay đổi lỗi | Thư mục `missing` không tồn tại | HTTP 404 |
| Sau hoàn tác | Trở lại thư mục `v1` | HTTP 200, nội dung giống baseline |

Các kết quả dưới đây là kết quả dự kiến của bài lab, không phải nhật ký đo trên máy của bạn.

### 5.2. Tạo môi trường và baseline tốt

Mở một shell quản trị trên máy ảo:

```bash
sudo -i
```

Các khối lệnh còn lại trong ví dụ chạy **trong cùng shell Bash quản trị**. Dừng khi một điều kiện kiểm tra không đạt. Những lệnh `exit 1` dưới đây thoát shell quản trị để tránh đi tiếp vào bước ghi.

```bash
umask 077
CFG=/etc/nginx/conf.d/rollback-lab.conf
SITE=/srv/www/rollback-lab
URL=http://127.0.0.1:8088/health.txt

if [ -e "$CFG" ] || [ -L "$CFG" ] ||
   [ -e "$SITE" ] || [ -L "$SITE" ]; then
    printf 'Tên tài nguyên lab đã được dùng, dừng lại\n'
    exit 1
fi

command -v nginx >/dev/null || exit 1
command -v curl >/dev/null || exit 1
nginx -t || exit 1
systemctl is-active --quiet nginx || exit 1

ss -ltnp 'sport = :8088'
```

Lệnh cuối chỉ quan sát cổng. Nếu xuất hiện dòng socket đang lắng nghe ở `8088`, dừng bài lab; không dừng tiến trình đang chiếm cổng để lấy chỗ.

Kiểm tra include của cấu hình máy ảo:

```bash
nginx -T 2>&1 | less
```

Tìm include `/etc/nginx/conf.d/*.conf` nằm trong `http`. Nếu máy có bố cục khác, dừng và chuẩn bị đúng môi trường; không tự thêm include vào cấu hình hệ thống ngoài phạm vi bài.

Tạo thư mục bằng chứng riêng và dữ liệu tĩnh:

```bash
WORK=$(mktemp -d /root/linux-change-lab.XXXXXX) || exit 1
printf 'Thư mục bằng chứng: %s\n' "$WORK"

install -d -m 0755 "$SITE/v1" || exit 1
printf 'release=v1\n' > "$SITE/v1/health.txt"
chmod 0644 "$SITE/v1/health.txt" || exit 1

cat > "$CFG" <<'EOF'
server {
    listen 127.0.0.1:8088;
    server_name localhost;
    root /srv/www/rollback-lab/v1;

    location = /health.txt {
        try_files $uri =404;
    }
}
EOF
chmod 0644 "$CFG" || exit 1

nginx -t || exit 1
systemctl reload nginx || exit 1
curl --noproxy '*' -fsS --max-time 5 "$URL" || exit 1
```

Kỳ vọng nhận được:

```text
release=v1
```

Cấu hình chỉ nghe tại `127.0.0.1`. Việc gắn URI vào `root` khiến `/health.txt` trỏ tới `/srv/www/rollback-lab/v1/health.txt`; `try_files` chọn trả `404` nếu không tìm thấy tệp. [Tài liệu root và try_files của Nginx](https://nginx.org/en/docs/http/ngx_http_core_module.html#root)

Xác nhận nội dung đúng rồi mới lưu baseline:

```bash
printf 'release=v1\n' > "$WORK/health.expected.txt"
curl --noproxy '*' -fsS --max-time 5 "$URL" \
    > "$WORK/health.before.txt" || exit 1
cmp -s "$WORK/health.expected.txt" "$WORK/health.before.txt" || exit 1

cp -a -- "$CFG" "$WORK/before.conf" || exit 1
sha256sum -- "$CFG" > "$WORK/before.sha256"
stat -c '%a %U:%G %n' -- "$CFG" > "$WORK/metadata.before.txt"
nginx -T > "$WORK/nginx.before.txt" 2>&1 || exit 1
date -Is > "$WORK/time.before.txt"
nginx -v > "$WORK/version.txt" 2>&1
```

Bản sao nằm dưới `/root`, không bị include trở lại vào Nginx. Lệnh `cp -a` giữ các thuộc tính tệp có thể giữ được trong phạm vi ví dụ; những hệ thống cần ACL/xattr hoặc chính sách bảo mật bổ sung phải kiểm tra chúng riêng.

### 5.3. Thay đúng một giá trị rồi đo kết quả

Chủ động đổi đường dẫn sang một thư mục không có dữ liệu. Đây là bước tạo lỗi của bài lab:

```bash
test ! -e "$SITE/missing" || exit 1

sed -i 's|root /srv/www/rollback-lab/v1;|root /srv/www/rollback-lab/missing;|' "$CFG"

diff -u -- "$WORK/before.conf" "$CFG"
```

Phần khác biệt cần thấy:

```diff
-    root /srv/www/rollback-lab/v1;
+    root /srv/www/rollback-lab/missing;
```

Nếu không thấy đúng một thay đổi này, dừng, đọc lại tệp và không áp dụng tiếp.

```bash
nginx -t || exit 1
systemctl reload nginx || exit 1

curl --noproxy '*' -sS --max-time 5 \
    -o "$WORK/health.failed.body" \
    -w '%{http_code}\n' "$URL" > "$WORK/health.failed.code"
cat "$WORK/health.failed.code"
systemctl is-active nginx
nginx -T > "$WORK/nginx.failed.txt" 2>&1
```

Kỳ vọng: cấu hình được chấp nhận, unit vẫn `active`, nhưng mã HTTP là `404`. Ở phép đo này không dùng `-f` để còn giữ nội dung phản hồi lỗi; phải đọc mã HTTP, không dựa riêng vào việc `curl` kết thúc được.

Lỗi nằm ở ngữ nghĩa của giá trị: đường dẫn tài liệu mới không chứa tệp yêu cầu. Không có cơ sở để sửa tường lửa, khởi động lại máy hay nâng cấp Nginx.

Khi reload, Nginx có thể tiếp tục với cấu hình cũ nếu không áp dụng được cấu hình mới; điều đó không bảo vệ khỏi một cấu hình hợp lệ nhưng phục vụ sai nội dung. [Cơ chế thay đổi cấu hình Nginx](https://nginx.org/en/docs/control.html#reconfiguration)

### 5.4. Giữ hiện trạng lỗi và hoàn tác đúng tệp

Trước khi chép trả, xác nhận không có thay đổi cạnh tranh. Trong bài lab, chỉ một tệp và một giá trị đã đổi; bản `v1` vẫn nguyên vẹn.

```bash
RESTORE_START=$(date -Is)
cp -a -- "$CFG" "$WORK/failed.conf" || exit 1

cp -a -- "$WORK/before.conf" "$CFG" || exit 1
cmp -s "$WORK/before.conf" "$CFG" || exit 1
nginx -t || exit 1
systemctl reload nginx || exit 1
```

Chưa được tuyên bố hoàn tất ở đây. `cmp` mới xác nhận byte của tệp, còn reload mới là thao tác yêu cầu ứng dụng sử dụng cấu hình.

### 5.5. Kiểm chứng cấu hình, metadata và hành vi

Trước tiên, kiểm tra trạng thái lưu trữ:

```bash
sha256sum -c "$WORK/before.sha256" || exit 1

stat -c '%a %U:%G %n' -- "$CFG" > "$WORK/metadata.restored.txt"
diff -u -- "$WORK/metadata.before.txt" "$WORK/metadata.restored.txt"

nginx -T > "$WORK/nginx.restored.txt" 2>&1 || exit 1
systemctl is-active nginx
```

Kỳ vọng checksum báo `OK`, diff metadata không in khác biệt và dịch vụ `active`. Trong lab này, owner/group/mode là bộ metadata cần đối chiếu; mốc thời gian sửa tệp không phải tiêu chí chức năng.

Sau đó kiểm tra năm yêu cầu mới, yêu cầu nào cũng phải nhận đúng mã và đúng nội dung:

```bash
ok=1
for i in 1 2 3 4 5; do
    code=$(curl --noproxy '*' -sS --max-time 5 \
        -o "$WORK/health.restored.$i.txt" \
        -w '%{http_code}' "$URL") || {
            printf 'Lỗi truyền tải ở lượt %s\n' "$i"
            ok=0
            break
        }

    if [ "$code" != 200 ] ||
       ! cmp -s "$WORK/health.before.txt" "$WORK/health.restored.$i.txt"; then
        printf 'FAIL lượt %s, HTTP %s hoặc nội dung không khớp\n' "$i" "$code"
        ok=0
        break
    fi
done

if [ "$ok" -eq 1 ]; then
    printf 'PASS: 5/5 yêu cầu đúng mã và nội dung baseline\n'
else
    printf 'Chưa phục hồi được chức năng, giữ bằng chứng để điều tra\n'
fi
```

Đối chiếu thêm nhật ký từ lúc bắt đầu phục hồi:

```bash
journalctl -u nginx --since "$RESTORE_START" --no-pager
```

Nhật ký unit giúp xem thao tác quản lý dịch vụ. Lỗi yêu cầu HTTP có thể ở tệp error log do cấu hình Nginx chỉ định, không nhất thiết xuất hiện trong journal. Chỉ xem log của đúng phạm vi và khoảng thời gian cần thiết.

Một vòng thử ngắn không bảo đảm không có lỗi về sau. Với hệ thống thật, tiếp tục theo dõi trong khoảng phù hợp với chu kỳ tải, tác vụ nền và mục tiêu vận hành đã thống nhất.

### 5.6. Kết luận của ví dụ

Báo cáo ngắn nên phân biệt bằng chứng với suy luận:

```text
Thay đổi: root của website lab từ v1 sang missing.
Quan sát: sau reload, HTTP 404 trong khi unit vẫn active.
Hoàn tác: khôi phục đúng tệp trước thay đổi, kiểm tra rồi reload.
Kiểm chứng: checksum và metadata khớp; 5/5 yêu cầu trả 200,
nội dung trùng baseline.
Suy luận trong điều kiện lab: đường dẫn root mới gây lỗi chức năng.
Giới hạn: chỉ kiểm tra website loopback, không chứng minh đường đi
qua DNS, proxy hoặc cân bằng tải của một hệ thống bên ngoài.
```

Sau khi kết thúc, dùng `exit` để rời shell quản trị. Giữ thư mục bằng chứng cho tới khi hoàn tất việc đối chiếu. Các tài nguyên lab còn tồn tại; chỉ dọn đúng tài nguyên đã tạo khi bạn không còn cần dùng, không xóa toàn bộ `/etc/nginx`.

## 6. Áp dụng cho Netplan và cấu hình hệ thống

### 6.1. Netplan: tệp YAML chưa phải toàn bộ trạng thái mạng

Ở máy Ubuntu đã có cấu hình mạng:

1. Ghi nhận các nguồn cấu hình liên quan và trạng thái interface, địa chỉ, route, DNS.
2. Giữ bản cấu hình tốt cùng phương án truy cập console.
3. Chỉnh trong phạm vi đã thống nhất; không sửa đồng thời SSH hoặc tường lửa.
4. Kiểm tra trước khi thử áp dụng.
5. Xác nhận lại cấu hình trên đĩa lẫn kết nối mới sau khi thử hoặc hoàn tác.

`netplan generate` sinh cấu hình backend; khi chạy thông thường trên hệ thống đã khởi động, nó không áp dụng cấu hình mạng. Nó không chứng minh gateway hay DNS hoạt động. [Tài liệu netplan generate](https://netplan.readthedocs.io/en/stable/netplan-generate/)

Có thể dùng `sudo netplan try --timeout 120` trong kế hoạch có cứu hộ. Công cụ yêu cầu xác nhận trong thời hạn, nhưng tài liệu cảnh báo phải kiểm tra việc hoàn tác thực tế sau timeout hoặc hủy; không xem đây là bảo đảm tuyệt đối. [Tài liệu netplan try](https://netplan.readthedocs.io/en/stable/netplan-try/)

Ví dụ dữ kiện cần đối chiếu, không phải một kịch bản tự sửa mạng:

```bash
ip -br address
ip route
resolvectl status
```

`resolvectl` phù hợp khi máy dùng systemd-resolved; nếu không, xem cơ chế DNS thực tế của máy. Kiểm tra thêm route IPv6 khi hệ thống dùng IPv6. Một phiên SSH cũ còn sống không chứng minh kết nối quản trị mới mở được.

Nếu đã thêm một YAML mới gây ghi đè cấu hình, chỉ chép trả tệp YAML cũ có thể chưa đủ. Phải xử lý đúng tệp mới đã thêm và kiểm tra tập cấu hình còn lại. Không xóa các YAML khác theo phỏng đoán.

### 6.2. Unit systemd: giữ các tùy biến hợp lệ

Trước khi hoàn tác unit, xác định đúng các nguồn:

```bash
systemctl cat ten-dich-vu.service
systemctl show ten-dich-vu.service \
    -p FragmentPath -p DropInPaths -p ExecStart
```

`ten-dich-vu.service` là tên đại diện. Chỉ phục hồi hoặc gỡ đúng tệp thuộc thay đổi đang xử lý, rồi thực hiện quy trình nạp và khởi động phù hợp với dịch vụ. Đừng xóa cả thư mục drop-in để bỏ một giá trị mới: những giới hạn tài nguyên hoặc tùy biến bảo mật trước đó vẫn có thể cần thiết.

## 7. Ma trận kiểm chứng trước khi đóng sự cố

| Nhóm | Câu hỏi phải có đáp án | Chưa đủ nếu chỉ có |
|---|---|---|
| Phạm vi | Đã phục hồi đúng thay đổi và không mất thay đổi hợp lệ khác? | “Đã chép thư mục backup” |
| Tệp | Nội dung, include, owner/mode và symlink đã đúng? | Chỉ checksum một tệp |
| Nạp cấu hình | Kiểm tra hợp lệ và thao tác nạp lại đã thành công? | Chỉ thấy dòng cấu hình cũ trong trình soạn thảo |
| Chạy | Tiến trình/socket đúng, không lặp khởi động lại? | Chỉ một ảnh chụp `active` |
| Chức năng | Đúng kết quả từ điểm truy cập đại diện? | Có kết nối TCP hoặc trang health bất kỳ |
| Độ ổn định | Không có lỗi mới trong khoảng quan sát phù hợp? | Một yêu cầu thành công |
| Bền vững | Nguồn cấu hình quản lý đã thống nhất, không tự bị ghi đè lại? | Sửa tay trên máy nhưng bản triển khai vẫn sai |

Không cần reboot chỉ để “thử xem đã hết chưa”. Nếu thay đổi thực sự yêu cầu kiểm tra qua khởi động lại, làm trong cửa sổ bảo trì đã thống nhất, có cứu hộ và chạy lại phép thử sau khi máy lên.

Hoàn tác giúp giảm tác động nhưng chưa luôn giải thích trọn nguyên nhân. Trên hệ thống thật, biến động phụ thuộc hoặc tải có thể trùng thời điểm. Ghi rõ mức chắc chắn và lên kế hoạch thử lại an toàn, thay vì tái tạo sự cố trên máy đang phục vụ.

## 8. Bài tự kiểm tra

### Đề bài

1. Tệp đã khớp checksum baseline, nhưng website vẫn trả `404`. Bạn cần kiểm tra lớp nào tiếp theo?
2. `diff` trả mã `1`. Có nên coi đó là lỗi khiến phải hoàn tác ngay không?
3. Một người khác vừa thêm tùy biến hợp lệ vào cùng tệp. Vì sao chép nguyên baseline cũ có thể không an toàn?
4. Trong lab, `nginx -t` thành công và unit `active`. Vì sao vẫn quyết định hoàn tác?
5. `netplan try` hết thời gian chờ và phiên SSH cũ vẫn còn. Đã đủ chứng minh mạng trở lại tốt chưa?

### Gợi ý đối chiếu

1. Kiểm tra tệp đó có thực sự là nguồn được dùng, cấu hình đã được nạp chưa, include hoặc bản triển khai có ghi đè không; sau đó thử đúng host/đường dẫn. Checksum chỉ giải quyết lớp lưu trữ.
2. Không. Với GNU `diff`, mã `1` báo có khác biệt. Đọc nội dung khác biệt và so với mục tiêu thay đổi.
3. Bản baseline không chứa thay đổi mới hợp lệ. Cần đối chiếu cả phần thay đổi cạnh tranh và tạo bản phục hồi chỉ đảo phần gây lỗi.
4. Tiêu chí chức năng là HTTP `200` với nội dung đúng. Đường dẫn mới hợp lệ về cú pháp nhưng làm phép thử nhận `404`.
5. Chưa. Cần kiểm tra cấu hình trên đĩa, địa chỉ/route/DNS hiện tại, phép thử sử dụng cần thiết và kết nối quản trị mới qua đường đã được phép.

## 9. Ghi nhớ

Một quy trình đáng tin cậy có chuỗi bằng chứng rõ ràng: **baseline tốt → khác biệt có chủ đích → kích hoạt có kiểm soát → phép thử chức năng → hoàn tác có phạm vi → kiểm chứng lại**.

Đóng sự cố khi có thể trả lời “đã trở lại trạng thái nào, bằng bằng chứng gì”, không chỉ “đã chạy lệnh hoàn tác”.

