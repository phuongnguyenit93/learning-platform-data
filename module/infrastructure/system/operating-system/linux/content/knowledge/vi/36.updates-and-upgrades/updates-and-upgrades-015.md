# Đối chiếu trạng thái Livepatch với kernel đang chạy và xác định khi nào vẫn cần khởi động lại

## Mục tiêu

Sau bài này, bạn có thể:

- Phân biệt kernel đang chạy, gói kernel đã cài và kernel sẽ được nạp ở lần khởi động tiếp theo.
- Kiểm tra phạm vi hỗ trợ và kết quả áp dụng Livepatch thay vì chỉ nhìn trạng thái dịch vụ đã bật.
- Quyết định khi nào có thể chờ cửa sổ bảo trì và khi nào phải ưu tiên cập nhật rồi khởi động lại.

Bài thực hành dành cho quản trị Ubuntu Desktop/Server. Các lệnh kiểm tra chỉ đọc thông tin, không cập nhật gói, thay cấu hình hoặc khởi động lại máy.

## 1. Ba trạng thái không được đánh đồng

| Trạng thái | Ý nghĩa | Bằng chứng cần xem |
| --- | --- | --- |
| Kernel đang chạy | Nhân đang thực thi trong bộ nhớ | `uname -r` |
| Kernel đã cài | Gói ảnh nhân đã được trình quản lý gói cài vào hệ thống | Danh sách `linux-image-*` có trạng thái đã cài |
| Kernel khởi động tiếp theo | Nhân mà cấu hình khởi động hiện tại dự kiến chọn | Thông tin bộ nạp khởi động hoặc khuyến nghị có đủ dữ liệu của Livepatch Client |

Cài gói kernel mới không tự thay kernel đang chạy. Livepatch thay một số mã nhân trong bộ nhớ; nó không có nghĩa máy đã chuyển sang ảnh kernel mới trên đĩa. Vì vậy, một máy có thể vừa được vá nóng, vừa có kernel mới chờ khởi động lại. [Tổng quan Livepatch](https://ubuntu.com/security/livepatch) giải thích vai trò của vá nóng giữa các đợt bảo trì.

Không suy ra kernel khởi động tiếp theo bằng cách lấy tên file có số lớn nhất trong `/boot`. Một lựa chọn GRUB đã lưu hoặc mục khởi động một lần có thể làm kết quả khác đi. Khi không xác định chắc chắn kernel sẽ khởi động, Livepatch Client có thể không đưa ra khuyến nghị. [Cơ chế khuyến nghị nâng cấp kernel](https://ubuntu.com/security/livepatch/docs/client/explanation/architecture/how-kernel-upgrade-recommendations-work/)

## 2. Livepatch bảo vệ điều gì?

Livepatch thuộc Ubuntu Pro, tập trung vào các lỗ hổng kernel mức cao và nghiêm trọng có thể vá an toàn khi máy đang chạy. Nó không thay thế việc cập nhật toàn hệ thống. Thư viện như OpenSSL, glibc vẫn cần quy trình cập nhật riêng. [Phạm vi Livepatch](https://ubuntu.com/security/livepatch)

Các bản sửa lỗi thông thường, cải thiện hiệu năng, driver và tính năng mới không thuộc phạm vi vá nóng này. Muốn sử dụng chúng, phải cập nhật gói nhân rồi khởi động vào nhân đã cập nhật. Không phải mọi lỗ hổng nghiêm trọng đều vá nóng được; client có thể yêu cầu nâng cấp và khởi động lại. [Các cập nhật Livepatch không cung cấp](https://ubuntu.com/security/livepatch/docs/client/explanation/architecture/what-kind-of-updates-are-not-provided-by-livepatch/)

**Quy tắc vận hành:** “Livepatch hoạt động tốt” chỉ mô tả một lớp bảo vệ. Nó không đồng nghĩa “mọi bản vá đã có hiệu lực”.

## 3. Xác minh hỗ trợ hiện tại theo đúng tổ hợp

### 3.1. Vòng đời Ubuntu không phải thời hạn của từng bản kernel

GA là nhánh kernel gốc khi phát hành; HWE cung cấp nhân mới hơn cho bản LTS hiện hữu. Ubuntu có thể còn trong thời gian bảo trì nhưng một nhánh HWE cũ đã hết hạn. Dùng `hwe-support-status --verbose` và đối chiếu đúng bản Ubuntu, nhánh nhân, giai đoạn bảo trì, quyền sử dụng dịch vụ. Không đọc ngày kết thúc hỗ trợ của một dòng kernel rồi áp cho mọi bản Ubuntu dùng cùng số nhánh. [Vòng đời kernel Ubuntu](https://ubuntu.com/kernel/lifecycle)

### 3.2. Có hỗ trợ kernel không có nghĩa mọi kernel đều nhận Livepatch

Bảng hỗ trợ Livepatch được tra cứu khi biên soạn liệt kê Ubuntu 24.04 LTS, x86 64-bit, GA 6.8 với flavour `generic`; khoảng nâng cấp và khởi động lại là 13 tháng. Đây là **giới hạn cho từng bản kernel tính từ ngày phát hành**, không phải 13 tháng từ lúc bật dịch vụ.

Các tổ hợp HWE có phạm vi riêng; thời hạn có thể là 9 hoặc 13 tháng. Không mặc định kernel OEM, kernel tự biên dịch hoặc kiến trúc khác được hỗ trợ giống `generic`. Luôn đối chiếu bản Ubuntu + kiến trúc + nhánh + flavour trên [bảng kernel được Livepatch hỗ trợ](https://ubuntu.com/security/livepatch/docs/client/reference/platform/supported-kernels/), rồi xem hạn cụ thể client báo cho kernel đang chạy.

Như vậy, cần kiểm tra hai lớp: **nhánh còn được bảo trì** và **bản kernel đang chạy còn trong cửa sổ Livepatch**. Một thông báo giới hạn theo ngày phải được đưa vào lịch bảo trì, không chỉ ghi nhận “đang được hỗ trợ”.

## 4. Đọc trạng thái theo từng câu hỏi

### 4.1. Đã bật dịch vụ chưa, và vá đã áp dụng chưa?

`pro status` giúp xem trạng thái dịch vụ Ubuntu Pro. Dịch vụ được bật chưa chứng minh máy liên lạc thành công với máy chủ hoặc bản vá đã được nạp.

Với `canonical-livepatch status --verbose`, đọc riêng:

- Lần kiểm tra gần nhất và kết quả liên lạc: dữ liệu có mới, việc kiểm tra có thành công không?
- `kernel`: có khớp nhân hiện tại không? Client có thể trình bày thêm số phiên bản gói.
- `kernel state`: còn được bao phủ, có hạn kết thúc hay đã ngoài phạm vi?
- `patch state`: bản vá đã áp dụng, đang xử lý hay lỗi?

Không có bản vá áp dụng được chưa chắc là lỗi; nhưng cũng không chứng minh máy không còn lỗ hổng. Mọi bản vá khả dụng đã được áp dụng chỉ là kết luận trong phạm vi Livepatch. Nếu dữ liệu cũ hoặc việc kiểm tra thất bại, chưa đủ căn cứ để tuyên bố máy đã được bảo vệ. [Hướng dẫn kiểm tra trạng thái client](https://ubuntu.com/security/livepatch/docs/client/how-to-guides/operations/check-client-status/)

### 4.2. Kernel mới có sửa vấn đề mà máy đang chạy chưa được bảo vệ không?

Ở Livepatch Client từ v11.1.0, phần `kernel-upgrade` trong đầu ra YAML/JSON giúp đối chiếu `running-kernel` và `next-boot-kernel`. Trường `latest-kernel`, nếu có, là thông tin về kernel mới hơn được công bố; không chứng minh gói đó đã cài.

Lệnh `canonical-livepatch kernel-upgrade-required` có mã trả về:

| Mã | Cách hiểu |
| --- | --- |
| 0 | Có khuyến nghị nâng cấp/khởi động lại |
| 1 | Các bản vá nóng đã bao phủ chênh lệch CVE được đánh giá; có thể chờ bảo trì |
| 2 | Không có khuyến nghị hoặc thiếu dữ liệu |
| 3 | Lỗi khi đánh giá |

Không áp quy ước “khác 0 là thất bại” cho bảng này. Mã 1 không phải miễn khởi động lại vĩnh viễn; mã 2 cũng không phải xác nhận an toàn. Client cũ có thể chưa có chức năng này. Với triển khai on-prem, tính năng còn phụ thuộc phiên bản server và CVE service. [Tham chiếu khuyến nghị nâng cấp](https://ubuntu.com/security/livepatch/docs/client/reference/platform/kernel-upgrade-recommendation/)

## 5. Một thực hành an toàn: máy Ubuntu đã có kernel mới

### Tình huống và nhiệm vụ

Bạn quản trị một máy Ubuntu 24.04 LTS x86-64 dùng nhánh GA `generic` 6.8. Livepatch đã được thiết lập trước. Sau đợt cập nhật APT, đồng nghiệp báo “kernel mới đã cài, Livepatch vẫn tốt nên không cần reboot”.

Nhiệm vụ là kiểm chứng câu này và viết kết luận bảo trì. Không cài gói, bật/tắt dịch vụ, thay GRUB hoặc reboot trong bài. Các phiên bản và thời hạn phải lấy từ máy thực hành, không dùng số ABI mẫu như bằng chứng hỗ trợ hiện tại.

### Thu thập bằng chứng

Chạy trong Bash trên máy Ubuntu thực hành:

```bash
# Hệ điều hành, kiến trúc và kernel thực sự đang chạy
cat /etc/os-release
uname -m
uname -r

# Trạng thái dịch vụ và phạm vi vá nóng hiện tại
pro status
canonical-livepatch status --verbose
canonical-livepatch status --format yaml

# Gói kernel trên đĩa; chỉ các dòng "ii" là đã cài đầy đủ
dpkg-query -W -f='${db:Status-Abbrev}\t${binary:Package}\t${Version}\n' 'linux-image-[0-9]*'

# Tín hiệu hỗ trợ nhánh kernel
hwe-support-status --verbose

# Thông báo yêu cầu reboot và gói liên quan, nếu có
if [ -f /run/reboot-required ]; then
    cat /run/reboot-required
    if [ -f /run/reboot-required.pkgs ]; then
        cat /run/reboot-required.pkgs
    fi
else
    printf '%s\n' 'Không thấy marker reboot-required; vẫn phải đối chiếu kernel và Livepatch.'
fi
```

Nếu một lệnh không tồn tại hoặc một tùy chọn chưa được hỗ trợ, ghi lại giới hạn đó; không tự cài thêm phần mềm để làm đầu ra “đẹp”. Lệnh liệt kê gói không thấy kết quả cũng là dữ kiện cần điều tra, không phải lý do tự đổi nhánh nhân.

Không dùng tùy chọn hiển thị bí mật. Khi gửi kết quả kiểm tra cho người khác, chỉ chia sẻ phần cần thiết và che token, mã định danh máy hoặc thông tin nội bộ.

### Cách tự đối chiếu

Ghi lại sáu mục sau từ kết quả thực tế:

1. Bản Ubuntu, kiến trúc, kernel đang chạy.
2. Kernel mới nào có dòng `ii`; không nhầm gói cấu hình còn sót với gói đã cài.
3. Phạm vi và hạn Livepatch của nhân đang chạy.
4. Kết quả áp dụng bản vá cùng độ mới của lần kiểm tra.
5. Kernel khởi động tiếp theo, nếu client xác định được; nếu không, ghi “chưa xác minh”.
6. Lý do reboot còn tồn tại, hoặc khuyến nghị cho phép chờ bảo trì.

Giả sử bằng chứng cho thấy kernel mới đã cài, nhân đang chạy vẫn là bản trước, Livepatch áp dụng thành công và client xác nhận chênh lệch CVE đã được bao phủ. Kết luận phù hợp là:

> Kernel mới chưa có hiệu lực. Lớp vá nóng hiện tại cho phép chờ cửa sổ bảo trì theo thông tin đã kiểm tra; vẫn cần khởi động vào kernel mới trước hạn hỗ trợ và kiểm tra lại sau đó.

Đây là kết luận có điều kiện của tình huống, không phải kết quả mặc định cho mọi máy. Nếu có lỗ hổng chưa được bao phủ, hết hạn hoặc thiếu dữ liệu, không được dùng kết luận này.

### Vì sao không thể chỉ nhìn marker reboot?

Với chính sách `livepatch-aware`, client có thể bỏ thông báo reboot sau khi chứng minh bản vá nóng bao phủ chênh lệch CVE của kernel khởi động tiếp theo. Điều đó không nạp kernel mới. Thông báo được giữ nếu gói khác cũng cần reboot hoặc việc đánh giá không đủ tin cậy. Vì vậy, không thấy `/run/reboot-required` không chứng minh mọi cập nhật đã có hiệu lực; không tự xóa marker để “xử lý” cảnh báo. [Cách Livepatch xử lý thông báo reboot](https://ubuntu.com/security/livepatch/docs/client/explanation/architecture/reboot-marker-suppression/)

## 6. Từ bằng chứng đến quyết định

| Bằng chứng đã xác minh | Quyết định phù hợp |
| --- | --- |
| Có kernel mới; vá nóng đủ cho chênh lệch CVE; nhân hiện tại còn hạn; không có yêu cầu khác | Giữ lịch reboot có kế hoạch trước hạn, thay vì hủy lịch |
| Có khuyến nghị do lỗ hổng chưa được bao phủ | Ưu tiên cửa sổ bảo trì theo mức rủi ro, cập nhật kernel phù hợp rồi reboot |
| Kernel đang chạy hết cửa sổ Livepatch hoặc nhánh hết hỗ trợ | Chuyển sang bản/nhánh được hỗ trợ đã kiểm thử; không coi “dịch vụ bật” là biện pháp bù |
| Bản vá lỗi, liên lạc thất bại hoặc chưa rõ kernel khởi động tiếp theo | Điều tra, thu thập dữ kiện; chưa kết luận có thể trì hoãn |
| Gói ngoài kernel yêu cầu reboot | Xử lý theo yêu cầu đó, độc lập với màu trạng thái Livepatch |

Cài kernel mới nhưng không reboot cũng không sửa được trường hợp nhân **đang chạy** đã ngoài phạm vi. Ngược lại, reboot vào một nhân cũ do chọn sai mục khởi động cũng chưa hoàn thành bảo trì.

Ngoài kernel, firmware/microcode CPU, BIOS/EFI và một số thư viện hoặc thành phần nền tảng có thể cần khởi động lại. Livepatch không tự bật cài đặt cập nhật bảo mật APT. [Khi nào vẫn cần reboot](https://ubuntu.com/security/livepatch/docs/client/explanation/troubleshooting/do-i-need-to-reboot/)

## 7. Hoàn tất một lần reboot có kế hoạch

Trước cửa sổ bảo trì, xác nhận kernel đích được hỗ trợ, gói đã cài thành công, bản sao lưu phù hợp và phương án truy cập khôi phục. Với máy chủ, chuẩn bị ngừng nhận tải hoặc chuyển tải theo quy trình của dịch vụ. Với máy trạm, lưu công việc trước khi khởi động lại.

Sau khi reboot thực sự diễn ra, chạy lại các lệnh kiểm tra đã dùng:

- `uname -r` phải khớp kernel đích, không chỉ khớp “một bản mới hơn”.
- Kiểm tra Livepatch trên **nhân vừa khởi động**; trạng thái trước reboot không thay thế kiểm tra mới.
- Xác minh mạng, lưu trữ và dịch vụ chính; ghi lại cảnh báo còn tồn tại.
- Nếu máy vẫn vào nhân cũ, điều tra lựa chọn khởi động trước khi kết luận cập nhật đã hoàn tất.

Chỉ đóng việc bảo trì khi bằng chứng cho thấy máy đang chạy kernel đích và các kiểm tra sau khởi động đạt yêu cầu.

## Ghi nhớ

**Đã bật Livepatch ≠ đã áp dụng bản vá. Đã cài kernel ≠ đang chạy kernel đó. Có thể chờ bảo trì ≠ không bao giờ cần reboot.**

