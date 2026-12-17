# Lập biên bản thay đổi, kiểm thử ứng dụng và xác nhận hoàn tất bảo trì

## 1. Mục tiêu và phạm vi

Một lần cập nhật không kết thúc ở dòng “cài đặt thành công”. Người vận hành còn phải chứng minh hệ thống đang chạy đúng trạng thái mong muốn, ứng dụng vẫn phục vụ được người dùng và các việc tạm thời trong cửa sổ bảo trì đã được xử lý.

Sau bài này, bạn có thể:

- Lập biên bản đủ để người trực ca sau hiểu đã thay đổi gì, trên máy nào, vì sao và với kết quả nào.
- Tách bằng chứng về gói đã cài, tiến trình đang chạy và chức năng ứng dụng.
- Thực hiện kiểm thử có tiêu chí đạt rõ ràng, lưu bằng chứng và ra quyết định đóng hoặc chưa đóng bảo trì.
- Ghi nhận phần chưa hoàn tất mà không biến một phép thử chưa chạy thành kết quả đạt.

Bối cảnh thực hành là **Ubuntu Server 24.04 LTS trên máy ảo có systemd**, dùng APT và nginx để phục vụ một trang tĩnh nội bộ. Các lệnh trong ví dụ chỉ thu thập bằng chứng, kiểm tra cấu hình và gửi yêu cầu HTTP đọc dữ liệu; chúng không cài gói, khởi động lại máy hay tự sửa lỗi.

Đây không phải hướng dẫn thực hiện nâng cấp bản phân phối. Cập nhật gói trong một bản Ubuntu và nâng cấp sang bản Ubuntu khác có phạm vi khác nhau. Với nâng cấp bản phát hành, Ubuntu yêu cầu khởi động lại để hoàn tất; cần kiểm thử lại sau lần khởi động ấy. [Hướng dẫn nâng cấp Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/)

### Ranh giới phiên bản và môi trường

- Các tùy chọn systemd được đối chiếu với tài liệu **systemd 255**, không mặc định mọi tùy chọn trong tài liệu mới nhất đều có trên máy cũ.
- Các trường truy vấn dpkg dùng trong ví dụ đã có từ trước Ubuntu 24.04. Tuy vậy, phải ghi phiên bản gói thực tế trên máy; không lấy số phiên bản trong một bài học làm đích cập nhật.
- Với Ubuntu Desktop, bổ sung phép thử đăng nhập đồ họa và ứng dụng làm việc thực tế. Với WSL, container, hệ thống không chạy systemd hoặc bản phân phối khác, không áp dụng nguyên trạng kiểm tra boot và dịch vụ của ví dụ.
- Nếu phần mềm được cài bằng Snap, APT không đại diện cho trạng thái phần mềm đó. Ghi tên snap, revision, kênh và giao dịch tương ứng. Không suy revision Snap từ phiên bản gói deb. [Quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/)

## 2. Bốn câu hỏi phải trả lời trước khi đóng bảo trì

| Câu hỏi | Bằng chứng thích hợp | Chưa chứng minh được điều gì? |
|---|---|---|
| Thay đổi đã được áp dụng chưa? | Giao dịch gói hoàn tất, phiên bản trước/sau, quyết định với tệp cấu hình | Tiến trình đang chạy đã dùng toàn bộ thành phần mới hay chưa |
| Hệ điều hành và dịch vụ đã ổn định chưa? | Boot, nhân đang chạy, dịch vụ quan trọng, dung lượng và lỗi mới so với trước bảo trì | Người dùng thực hiện được nghiệp vụ hay chưa |
| Ứng dụng còn hoạt động đúng không? | Các ca thử với đầu vào, kết quả mong đợi và kết quả thực tế | Những chức năng chưa thử cũng hoạt động |
| Có thể bàn giao lại chưa? | Kết quả quan sát, rủi ro còn lại, việc phục hồi giám sát và người chấp nhận | Hệ thống sẽ không phát sinh lỗi trong tương lai |

Ví dụ, dịch vụ ở trạng thái `active` nhưng máy khách nhận nhầm trang mặc định vẫn là lỗi ứng dụng. Ngược lại, một dòng cảnh báo cũ đã có từ trước bảo trì không tự chứng minh bản cập nhật gây lỗi. Cần liên hệ thời điểm, phạm vi và kết quả đối chiếu.

Phân biệt các trạng thái công việc:

- **Đã áp dụng, đang xác minh:** thao tác thay đổi đã xong nhưng còn phép thử hoặc thời gian quan sát.
- **Hoàn tất:** đạt toàn bộ điều kiện đóng đã thống nhất và có người chấp nhận.
- **Chưa hoàn tất / bị chặn:** còn lỗi, thiếu bằng chứng hoặc thiếu kiểm thử bắt buộc.
- **Hoàn nguyên:** đã quay lại trạng thái được chọn theo kế hoạch; vẫn phải xác minh trạng thái phục hồi.
- **Hoàn tất có ngoại lệ:** chỉ dùng nếu quy trình cho phép, với ngoại lệ, người chấp nhận rủi ro, người xử lý và hạn xử lý cụ thể. Không dùng để bỏ qua lỗi nghiêm trọng.

Các nhãn này là quy ước vận hành của bài học, không phải trạng thái do APT hoặc systemd tự cấp.

## 3. Chuẩn bị biên bản và tiêu chí thử trước cửa sổ bảo trì

Không chờ đến khi gặp sự cố mới quyết định “thế nào là hoạt động tốt”. Trước khi thay đổi, chốt:

1. **Định danh:** mã thay đổi, hostname, vai trò máy, môi trường, bản Ubuntu, ứng dụng và người phụ trách.
2. **Phạm vi được duyệt:** gói hoặc bản phát hành nào, dịch vụ nào có thể gián đoạn, có đổi cấu hình hoặc dữ liệu không.
3. **Điểm xuất phát:** phiên bản, trạng thái dịch vụ, lỗi đã tồn tại và kết quả các phép thử trước bảo trì.
4. **Điều kiện thành công:** chức năng bắt buộc, mã trả về, nội dung kiểm tra, ngưỡng hiệu năng và thời gian quan sát.
5. **Điều kiện dừng:** lỗi nào phải ngừng triển khai hoặc xem xét hoàn nguyên; thời điểm cuối còn đủ thời gian phục hồi.
6. **Khả năng phục hồi:** bản sao/snapshot nào, phạm vi dữ liệu được bảo vệ, bằng chứng kiểm tra phục hồi và người có quyền quyết định.
7. **Người nghiệm thu:** ai xác nhận phần hạ tầng, ai xác nhận chức năng và ai quyết định đóng.

Snapshot máy ảo không tự thay thế bản sao dữ liệu nhất quán của mọi ứng dụng. Nếu có cơ sở dữ liệu, phải xét dữ liệu ghi sau snapshot và khả năng tương thích lược đồ khi phục hồi.

### Thiết kế một ca kiểm thử có thể lặp lại

Mỗi ca nên ghi:

| Trường | Nội dung cần ghi |
|---|---|
| Mã ca và mục đích | Kiểm tra điều gì, liên quan thành phần nào vừa đổi |
| Điểm thực hiện | Trên máy chủ, từ mạng người dùng hay qua cân bằng tải |
| Tiền điều kiện | Tài khoản thử, dữ liệu giả lập, DNS, quyền truy cập |
| Thao tác | Lệnh hoặc bước giao diện chính xác |
| Mong đợi | Nội dung, trạng thái, giới hạn thời gian đã thống nhất |
| Thực tế | Giá trị quan sát, thời điểm, phiên bản đang kiểm tra |
| Kết luận | PASS, FAIL, BLOCKED hoặc NOT RUN |
| Bằng chứng | Tệp kết quả hoặc tham chiếu được bảo vệ phù hợp |

**BLOCKED** là không thể chạy vì thiếu điều kiện; **NOT RUN** là chưa chạy. Cả hai đều không phải PASS.

Với ứng dụng có dữ liệu, chỉ thử luồng ghi bằng tài khoản và bản ghi thử được cho phép. Không tạo đơn hàng, gửi email thật, tính phí hay xóa dữ liệu thật để “kiểm tra nhanh”. Nếu chưa được phép thử ghi, ghi rõ phần chưa được xác minh và lấy quyết định từ người phụ trách.

## 4. Biên bản thay đổi cần ghi gì?

Một biên bản tốt vừa có bản tóm tắt dễ đọc, vừa dẫn tới bằng chứng gốc. Không chỉ đính kèm hàng nghìn dòng log rồi để người nhận tự suy luận.

### 4.1. Nội dung tối thiểu

- **Mục đích và phê duyệt:** lý do bảo trì, mã yêu cầu, phạm vi và người duyệt.
- **Đích thực hiện:** máy, môi trường, hệ điều hành, ứng dụng; tránh nhầm máy thử với máy sản xuất.
- **Mốc thời gian:** bắt đầu, hoàn thành thao tác, khởi động lại, xác minh và đóng; luôn có múi giờ.
- **Thực tế đã thay đổi:** danh sách gói và phiên bản cũ/mới, gói thêm/bỏ, cấu hình giữ hay thay, dịch vụ đã restart, boot nếu có.
- **Sai khác so với kế hoạch:** phụ thuộc được kéo theo, lỗi hoặc thao tác ngoài dự kiến; nêu căn cứ phê duyệt bổ sung nếu cần.
- **Ảnh hưởng:** thời gian gián đoạn thực tế và phạm vi người dùng bị tác động, không ghi thời lượng cửa sổ bảo trì thành thời gian ngừng dịch vụ.
- **Kết quả kiểm thử:** từng ca, kết luận, người chạy và bằng chứng.
- **Phục hồi và rủi ro:** có dùng hoàn nguyên không, điểm phục hồi, phần tồn đọng và người chịu trách nhiệm.
- **Bàn giao:** trạng thái giám sát, lịch tác vụ, quyền truy cập tạm, người trực tiếp nhận và quyết định cuối cùng.

Phiên bản trong cơ sở dữ liệu gói là một phần của bằng chứng. Đối với nhân Linux, phải đối chiếu thêm nhân đang chạy. Đối với ứng dụng và thư viện đã cập nhật, phải biết dịch vụ nào cần nạp lại hoặc khởi động lại theo kế hoạch; đừng chỉ dựa vào tên tệp mới trên đĩa.

### 4.2. Nguồn bằng chứng và giới hạn

- **Gói deb:** lịch sử APT và log dpkg giúp dựng lại giao dịch. Ubuntu ghi nhận hoạt động quản lý gói trong `/var/log/dpkg.log`; trên hệ thống dùng APT cũng cần đối chiếu lịch sử giao dịch và đầu ra cài đặt được lưu tại máy. Log có thể đã xoay vòng. [Quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/)
- **Trạng thái gói hiện tại:** `dpkg-query` cho biết phiên bản và trạng thái trong cơ sở dữ liệu; đây không phải kiểm thử ứng dụng. [Tài liệu dpkg-query](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html)
- **Tính nhất quán của cơ sở dữ liệu gói:** `dpkg --audit` tìm tình trạng cài đặt dở và dữ liệu quản lý gói bất thường. Kết quả không nêu vấn đề không tương đương kiểm tra mọi tệp hay quét an toàn thông tin. [Tài liệu dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html)
- **Snap:** đối chiếu danh sách snap và giao dịch cập nhật, không chỉ ghi tên phiên bản hiển thị của ứng dụng. Revision mới đã được cài vẫn cần phép thử chức năng. [Tài liệu Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/)

Không chỉnh sửa hoặc xóa log gốc để báo cáo trông “sạch”. Khi chia sẻ, giữ bản gốc trong nơi có kiểm soát truy cập và tạo bản trích đã che bí mật. Log ứng dụng có thể chứa token, tên người dùng, truy vấn hoặc dữ liệu khách hàng. Không đưa chúng vào biên bản công khai.

## 5. Ví dụ xuyên suốt: nghiệm thu một lần cập nhật nginx trong phòng lab

### 5.1. Dữ kiện và điều kiện chấp nhận

Đây là **một tình huống giả lập**, không phải kết quả đã chạy trên máy của bạn:

- Mã thay đổi: `CHG-LAB-042`; máy `lab-web-01`, Ubuntu Server 24.04 LTS.
- Trang tĩnh nội bộ dùng nginx từ kho APT đã được duyệt, tên `lab.example.test`.
- Trước bài thực hành, site đã có tài nguyên công khai trong lab: `/maintenance-health.txt`, nội dung đúng một dòng `lab-maintenance-ok` có ký tự xuống dòng cuối.
- DNS của mạng lab đã trỏ tên này tới máy chủ. Máy khách thử nằm ngoài máy chủ, trên đường truy cập của người dùng.
- Kế hoạch đã duyệt bao gồm cập nhật nginx và các phụ thuộc được rà soát, restart theo yêu cầu; không đổi nội dung site, không nâng cấp bản Ubuntu.
- Bản phục hồi và cách truy cập console đã được chuẩn bị, kiểm tra theo quy trình lab.
- Điểm xuất phát không có unit failed; phép thử HTTP trước bảo trì đạt.

Tiêu chí đóng của riêng lab này:

1. Giao dịch gói không còn dở dang; phiên bản thực tế khớp phạm vi đã duyệt.
2. Cấu hình nginx hợp lệ; `nginx.service` đang chạy; không phát sinh unit failed.
3. HTTP **200**, đúng nội dung và kết thúc trong **5 giây**, cả tại máy chủ lẫn máy khách.
4. Kiểm tra lúc bắt đầu quan sát, sau 5 phút và sau 10 phút đều đạt; không có lỗi mới liên quan trong log hoặc cảnh báo giám sát.
5. Không còn yêu cầu restart/reboot thuộc phạm vi chưa được xử lý; người phụ trách xác nhận kết quả.

Mười phút và năm giây là ngưỡng thiết kế cho bài lab, không phải khuyến nghị chung cho mọi dịch vụ. Trang tĩnh này không có đăng nhập, cơ sở dữ liệu hay hàng đợi, nên không thể dùng nó để nghiệm thu các chức năng ấy ở ứng dụng khác.

### 5.2. Tạo nơi lưu bằng chứng và chụp trạng thái trước bảo trì

Thực hiện bằng Bash trên **máy chủ lab**. Chọn phiên làm việc bình thường và xem từng kết quả, không coi toàn bộ khối lệnh là bộ chấm tự động:

```bash
umask 077
evidence=$(mktemp -d "$HOME/CHG-LAB-042.XXXXXX")
printf 'Evidence directory: %s\n' "$evidence"

date -u '+%Y-%m-%d %H:%M:%S UTC' > "$evidence/start.utc"
hostname > "$evidence/host.before.txt"
cat /etc/os-release > "$evidence/os.before.txt"
uname -r > "$evidence/kernel.before.txt"

dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' \
  nginx nginx-common > "$evidence/packages.before.tsv"
printf 'dpkg_query_exit=%s\n' "$?" > "$evidence/packages.before.status"

sudo dpkg --audit > "$evidence/dpkg-audit.before.txt" 2>&1
printf 'audit_exit=%s\n' "$?" > "$evidence/dpkg-audit.before.status"

systemctl is-active nginx.service > "$evidence/nginx.before.txt" 2>&1
printf 'is_active_exit=%s\n' "$?" > "$evidence/nginx.before.status"

systemctl --failed --no-pager > "$evidence/failed.before.txt"
printf 'lab-maintenance-ok\n' > "$evidence/expected.txt"
```

Các chuỗi `${...}` trong đối số của `dpkg-query` phải nằm trong dấu nháy đơn như trên để Bash không tự khai triển. Kết quả cần chứa tên gói, **phiên bản thật** và trạng thái `installed`. Nếu máy lab dùng cách đóng gói khác, dừng để xác định đúng gói thực thi, không tự ghi rằng kiểm tra đã đạt.

Danh sách hai gói ở đây phục vụ quan sát nginx; **không thay thế danh sách đầy đủ của giao dịch**. Biên bản cuối vẫn phải ghi mọi phụ thuộc được thêm, đổi hoặc bỏ trong lần cập nhật.

Lưu đường dẫn thư mục vừa in. Nếu phiên SSH bị ngắt hoặc có reboot được duyệt, biến `evidence` không tự tồn tại trong phiên mới. Gán lại nó bằng đúng đường dẫn đã lưu; không chạy lại bước tạo thư mục rồi nhầm đó là bộ bằng chứng ban đầu.

### 5.3. Chạy phép thử HTTP có đối chiếu nội dung

Khối sau dùng lại ở mỗi mốc. Lần đầu đặt `phase=before`; sau bảo trì dùng lần lượt `after-00`, `after-05`, `after-10` để không ghi đè kết quả:

```bash
phase=before
date -u '+%Y-%m-%dT%H:%M:%SZ' > "$evidence/$phase.time"

if curl --noproxy '*' --fail --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  --resolve lab.example.test:80:127.0.0.1 \
  --output "$evidence/$phase.body" \
  --write-out 'http_code=%{http_code}\ntime_total=%{time_total}\n' \
  http://lab.example.test/maintenance-health.txt \
  > "$evidence/$phase.http" 2> "$evidence/$phase.curl.err"
then
  curl_rc=0
else
  curl_rc=$?
fi
printf 'curl_exit=%s\n' "$curl_rc" > "$evidence/$phase.curl.status"

if [ "$curl_rc" -eq 0 ] \
  && grep -qx 'http_code=200' "$evidence/$phase.http" \
  && cmp -s "$evidence/expected.txt" "$evidence/$phase.body"
then
  printf 'PASS\n' > "$evidence/$phase.result"
else
  printf 'FAIL\n' > "$evidence/$phase.result"
fi

cat "$evidence/$phase.result" "$evidence/$phase.http" \
  "$evidence/$phase.curl.status" "$evidence/$phase.curl.err"
```

Cách đọc:

- `--resolve` thay DNS bằng địa chỉ được chỉ định, giữ tên host; PASS cục bộ không chứng minh đường mạng khách.
- `--fail` phát hiện HTTP lỗi; ca này vẫn so chính xác HTTP 200 và không theo chuyển hướng.
- PASS cần mã thoát curl bằng 0, HTTP 200 và đúng nội dung. Trang mặc định sai nội dung sẽ FAIL.
- Giới hạn tổng thời gian là 5 giây. Một yêu cầu không thay kiểm thử tải hoặc phép đo p95.
- `--noproxy '*'` bỏ proxy chỉ cho đường lab trực tiếp; kiến trúc có proxy cần ca riêng.

Các ý nghĩa tùy chọn trên theo [tài liệu curl chính thức](https://curl.se/docs/manpage.html). Chỉ dùng HTTP vì đây là tài nguyên không nhạy cảm trong lab cô lập; hệ thống có HTTPS phải kiểm tra thêm chứng chỉ và tên miền, không dùng `-k` để biến lỗi TLS thành PASS.

Trên **máy khách lab**, chạy phép thử qua DNS thật, không dùng `--resolve`:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
curl --noproxy '*' --fail --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  --write-out '\nhttp_code=%{http_code}\ntime_total=%{time_total}\n' \
  http://lab.example.test/maintenance-health.txt
rc=$?
printf 'curl_exit=%s\n' "$rc"
```

Ghi hostname máy khách, thời điểm, nội dung, mã HTTP và mã thoát vào bằng chứng mỗi mốc. Mong đợi là `lab-maintenance-ok`, HTTP 200, mã thoát 0. Đối chiếu cả trước lẫn sau bảo trì. Nếu mạng khách không phân giải được tên, đây là ca không đạt chứ không phải lý do thay bằng localhost rồi ký nghiệm thu.

**Điểm dừng:** chỉ chuyển sang thao tác bảo trì đã được phê duyệt khi điểm xuất phát đúng dữ kiện. Các lệnh cập nhật không thuộc ví dụ này. Ghi lại lệnh thật, đầu ra giao dịch, phiên bản và mọi restart/reboot thực tế; không chép số liệu giả lập vào biên bản thật.

### 5.4. Thu bằng chứng sau thao tác và sau reboot nếu có

Trên máy chủ, dùng lại đúng thư mục `evidence`:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ' > "$evidence/verify.started.utc"
hostname > "$evidence/host.after.txt"
cat /etc/os-release > "$evidence/os.after.txt"
uname -r > "$evidence/kernel.after.txt"

dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' \
  nginx nginx-common > "$evidence/packages.after.tsv"
printf 'dpkg_query_exit=%s\n' "$?" > "$evidence/packages.after.status"

sudo dpkg --audit > "$evidence/dpkg-audit.after.txt" 2>&1
printf 'audit_exit=%s\n' "$?" > "$evidence/dpkg-audit.after.status"

sudo nginx -t > "$evidence/nginx-config.after.txt" 2>&1
printf 'nginx_test_exit=%s\n' "$?" > "$evidence/nginx-config.after.status"

systemctl is-active nginx.service > "$evidence/nginx.after.txt" 2>&1
printf 'is_active_exit=%s\n' "$?" > "$evidence/nginx.after.status"
systemctl --failed --no-pager > "$evidence/failed.after.txt"

if [ -e /run/reboot-required ]; then
  printf 'REBOOT_REQUIRED\n'
else
  printf 'NO_REBOOT_REQUIRED_MARKER\n'
fi > "$evidence/reboot-marker.after.txt"
```

Đối chiếu nội dung trước/sau và lịch sử giao dịch, không chỉ xem các tệp có tồn tại:

- Truy vấn gói không được lỗi; trạng thái phải là `installed`. Phiên bản sau khớp giao dịch đã duyệt. Nếu không có gói nào đổi, ghi đúng kết quả đó, không tự tuyên bố “đã lên bản mới”.
- `dpkg --audit` không báo cài đặt dở hay bất thường. Nếu có thông báo, giữ lại để điều tra, không tự chạy lệnh sửa gói ngoài phạm vi.
- `nginx -t` kiểm tra cú pháp và khả năng mở các tệp tham chiếu; nó không chứng minh ứng dụng đã nhận cấu hình đang kiểm tra. [Tham số dòng lệnh nginx](https://nginx.org/en/docs/switches.html)
- `systemctl is-active` của riêng nginx phải trả trạng thái phù hợp với dịch vụ chạy liên tục này và mã thoát 0. Danh sách failed phải được so với điểm xuất phát. Không dùng `reset-failed` để che một lỗi chưa được giải thích. [systemctl 255](https://www.freedesktop.org/software/systemd/man/255/systemctl.html)
- Nếu `/run/reboot-required` tồn tại, xử lý theo cửa sổ và quyền đã duyệt. Không có marker chỉ có nghĩa không thấy yêu cầu qua cơ chế ấy; không chứng minh mọi tiến trình đã dùng thư viện mới. Không xóa marker để đóng việc. [Kiểm tra yêu cầu reboot trên Ubuntu](https://ubuntu.com/server/docs/how-to/software/upgrade-your-release/)

Nếu có reboot, ghi mốc reboot thực tế, kiểm tra phiên bản OS và nhân đang chạy, xác minh khả năng đăng nhập quản trị rồi chạy lại các ca sau boot. `uname -r` cho biết nhân đang chạy, không phải danh sách nhân đã cài. Ví dụ cập nhật nginx này không yêu cầu nhân đổi phiên bản.

### 5.5. Quan sát đủ thời gian và đọc đúng log

Chạy lại ca HTTP cục bộ và từ máy khách ở ba mốc đã quy định. Sau mốc cuối, thu log trong toàn bộ khoảng bảo trì:

```bash
T0=$(cat "$evidence/start.utc")
T1=$(date -u '+%Y-%m-%d %H:%M:%S UTC')
printf '%s\n' "$T1" > "$evidence/verify.finished.utc"

sudo journalctl -u nginx.service --since "$T0" --until "$T1" \
  --no-pager -o short-iso-precise > "$evidence/nginx-window.log" 2>&1
printf 'journal_exit=%s\n' "$?" > "$evidence/nginx-window.status"

sudo journalctl -b -p warning --no-pager -o short-iso-precise \
  > "$evidence/boot-warnings.log" 2>&1
printf 'journal_exit=%s\n' "$?" > "$evidence/boot-warnings.status"
```

Truy vấn thứ nhất lọc theo unit và khoảng thời gian, không ép chỉ một boot. Truy vấn thứ hai chỉ xem boot hiện tại, từ warning trở lên. Nếu cần boot trước, chỉ truy vấn được khi journal cũ còn được lưu. Log không đọc được, không tồn tại hoặc hết thời gian lưu phải ghi là thiếu bằng chứng, không diễn giải thành “không có lỗi”. [journalctl 255](https://www.freedesktop.org/software/systemd/man/255/journalctl.html)

Journal của unit không nhất thiết chứa access log và error log của nginx. Đọc thêm log ứng dụng ở đường dẫn đã cấu hình, đúng khoảng thời gian và phạm vi ca thử. Kiểm tra cảnh báo giám sát, tài nguyên bất thường và restart lặp lại. Không dùng riêng một bộ lọc chứa từ “error” để kết luận toàn hệ thống an toàn.

Nếu ca khách FAIL nhưng ca cục bộ PASS, giữ nguyên cả hai kết quả, chưa đóng thay đổi và kiểm tra đường truy cập tương ứng. Không đoán nguyên nhân chỉ từ khác biệt đó. Nếu nginx không lên hoặc kiểm thử bắt buộc tiếp tục thất bại, áp dụng điều kiện dừng và quyết định phục hồi đã thống nhất; không thử liên tiếp nhiều cách sửa ngoài kế hoạch.

### 5.6. Viết kết luận từ bằng chứng

Bản ghi kết luận của lab có thể theo mẫu sau. Các dấu ngoặc vuông phải được điền từ kết quả thật:

```text
Mã thay đổi: CHG-LAB-042
Đích: lab-web-01, Ubuntu Server 24.04 LTS, site lab.example.test
Phạm vi được duyệt: [tham chiếu yêu cầu và người duyệt]
Bắt đầu / hết thao tác / hết xác minh: [mốc giờ, múi giờ]
Gói và phiên bản trước/sau: [bảng đầy đủ, gồm phụ thuộc]
Cấu hình: [giữ/thay tệp nào và vì sao]
Restart/reboot thực tế: [dịch vụ, thời điểm, kết quả]
Gián đoạn quan sát: [bắt đầu/kết thúc hoặc nêu giới hạn đo]
Kiểm tra gói, cấu hình, dịch vụ: [kết quả và bằng chứng]
HTTP cục bộ và máy khách, mốc 0/5/10 phút: [kết quả từng ca]
Log và giám sát: [khoảng kiểm tra, lỗi mới hoặc không phát hiện]
Phục hồi: [không dùng / đã dùng, kết quả xác minh]
Tồn đọng: [không có / mã việc, người xử lý, thời hạn]
Giám sát và tác vụ tạm thời: [đã phục hồi trạng thái nào]
Người vận hành / người nghiệm thu: [tên hoặc vai trò, thời điểm]
Kết luận: [hoàn tất / chưa hoàn tất / hoàn nguyên / có ngoại lệ]
Bằng chứng: [tham chiếu nội bộ có quyền truy cập phù hợp]
```

“Không phát hiện lỗi trong khoảng đã kiểm tra” chính xác hơn “hệ thống hoàn toàn không có lỗi”. Không điền PASS hoặc tên người nghiệm thu trước khi họ thực sự xác nhận.

## 6. Cổng kiểm soát trước khi xác nhận hoàn tất

Trước khi đóng một thay đổi thật, lần lượt kiểm tra:

- [ ] Đúng máy, đúng môi trường và đúng phạm vi được duyệt.
- [ ] Thực tế gói/cấu hình khớp biên bản; giao dịch không còn dở.
- [ ] Các restart/reboot cần thiết đã xử lý và đã xác minh lại sau đó.
- [ ] Dịch vụ quan trọng và các chức năng bắt buộc đạt; không còn BLOCKED/NOT RUN chưa được xử lý.
- [ ] Hết thời gian quan sát đã chọn; không có suy giảm mới chưa giải thích.
- [ ] Đã thoát chế độ bảo trì, khôi phục giám sát, lịch tác vụ và quyền truy cập tạm **nếu đã thay đổi chúng**, trong đúng thẩm quyền.
- [ ] Tệp tạm và dữ liệu thử được xử lý theo chính sách; bằng chứng và bản phục hồi chưa bị xóa quá sớm.
- [ ] Tồn đọng có chủ sở hữu, hạn và quyết định chấp nhận; lỗi nghiêm trọng không bị che dưới nhãn ngoại lệ.
- [ ] Người nhận bàn giao có quyền mở bằng chứng và đã xác nhận trách nhiệm tiếp theo.

Việc “thoát chế độ bảo trì” phụ thuộc ứng dụng và nền tảng giám sát, không có một lệnh Linux chung hoàn tất mọi hệ thống. Nếu chỉ kết thúc thao tác nhưng còn chờ nghiệp vụ xác nhận, giữ trạng thái đang xác minh và ghi rõ ai đang chờ ai.

Sau hoàn nguyên, cũng cần một biên bản đầy đủ: trạng thái cuối, dữ liệu bị ảnh hưởng, các phép thử sau phục hồi và lý do không giữ thay đổi mới. Không xóa dấu vết lần triển khai thất bại.

## 7. Tự đối chiếu

Trả lời từ dữ kiện của ví dụ, không cần cập nhật thêm gói:

1. nginx active và ca localhost PASS, nhưng máy khách nhận HTTP 404. Đã đủ điều kiện đóng chưa?
2. Không có `/run/reboot-required`. Có thể khẳng định mọi tiến trình dùng thư viện mới không?
3. Ba mốc HTTP đều đạt nhưng chưa kiểm tra log và chưa có người nghiệm thu. Nên ghi trạng thái gì?
4. Cập nhật kéo thêm một gói phụ thuộc ngoài dự kiến. Chỉ ghi phiên bản nginx có đủ không?

### Gợi ý đáp án

1. Chưa. Ca truy cập từ người dùng bắt buộc chưa đạt; giữ bằng chứng cả hai phía và điều tra, không thay ca khách bằng localhost.
2. Không. Marker không đại diện cho mọi cơ chế cập nhật hoặc trạng thái tiến trình.
3. Đã áp dụng, đang xác minh. Chỉ đóng sau khi hoàn thành các điều kiện còn thiếu.
4. Không. Ghi đủ giao dịch thực tế và xử lý sai khác phạm vi theo quy trình phê duyệt.

## 8. Điểm cần nhớ

**Đóng bảo trì là một quyết định có bằng chứng:** thay đổi đã áp dụng đúng, hệ thống và ứng dụng đã được kiểm thử trong phạm vi xác định, rủi ro còn lại có người chịu trách nhiệm và bàn giao đã được chấp nhận. Một lệnh thành công chỉ chứng minh chính lệnh đó, không thay thế toàn bộ quá trình này.

