# Lập lịch bảo trì cho nhóm máy Ubuntu có mức hỗ trợ và yêu cầu khởi động lại khác nhau

## 1. Mục tiêu và phạm vi

Một lịch “cập nhật tất cả máy vào tối thứ Sáu” chưa đủ để quản trị một nhóm máy Ubuntu. Có máy còn nhận bản vá tiêu chuẩn, có máy cần ESM; có máy chỉ cần khởi động lại dịch vụ, có máy phải khởi động lại hệ điều hành. Cùng một thời điểm bảo trì có thể an toàn với máy trạm nhưng làm mất toàn bộ năng lực phục vụ của một cụm máy chủ.

Trong phạm vi **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn biến thông tin hỗ trợ, gói phần mềm, nhân Linux và yêu cầu sẵn sàng thành một kế hoạch có thể kiểm tra. Sau bài học, người học có thể:

- Phân biệt thời hạn hỗ trợ bản Ubuntu với phạm vi bản vá thực tế của từng máy.
- Tách thời điểm cài bản vá, khởi động lại dịch vụ, khởi động lại máy và nâng cấp bản phát hành.
- Chia nhóm triển khai, chọn máy thử đầu tiên, đặt điều kiện tiếp tục hoặc dừng.
- Dự trù khôi phục và ghi nhận cả công việc hoàn tất lẫn ngoại lệ chưa xử lý.

Tất cả tên máy, lịch, ngưỡng và kết quả kiểm kê trong ví dụ đều là **dữ liệu giả định phục vụ học tập**. Các lệnh chỉ minh họa cách kiểm tra trong một môi trường đã được cấp quyền; bài học không thực thi cập nhật, đổi cấu hình hay khởi động lại máy thật.

## 2. Bốn câu hỏi phải trả lời riêng

| Trục quyết định | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| Vòng đời | Bản phát hành và dòng kernel đang dùng còn được bảo trì đến khi nào? | Phiên bản Ubuntu, kernel đang chạy, lịch hỗ trợ chính thức |
| Phạm vi bảo mật | Những gói thực sự cài trên máy nhận bản vá từ đâu? | Nguồn APT, trạng thái ESM, gói bên thứ ba, danh sách Snap |
| Hiệu lực khi chạy | Bản vá đã được nạp vào tiến trình hoặc kernel đang hoạt động chưa? | Trạng thái dịch vụ, thư viện đang dùng, Livepatch, kernel sau boot |
| Khả năng gián đoạn | Có thể đưa bao nhiêu máy ra khỏi phục vụ cùng lúc? | Năng lực còn lại, quorum nếu có, thời gian dừng được phép, người trực |

Không suy diễn chéo giữa các trục. “Máy dùng LTS” không chứng minh mọi gói đều được Canonical vá; “APT cài xong” không chứng minh tiến trình đã dùng thư viện mới; “có Livepatch” không chứng minh có thể bỏ mọi lần reboot.

### 2.1. Mốc hỗ trợ dùng để lập kế hoạch

Bảng sau chọn ba bản LTS để minh họa, không phải danh sách tất cả bản Ubuntu đang có. Các mốc tháng lấy từ [lịch phát hành và hỗ trợ của Canonical](https://ubuntu.com/about/release-cycle).

| Ubuntu LTS | Kết thúc bảo trì bảo mật tiêu chuẩn | Kết thúc ESM qua Ubuntu Pro |
| --- | --- | --- |
| 20.04 | 05/2025 | 05/2030 |
| 22.04 | 05/2027 | 05/2032 |
| 24.04 | 05/2029 | 05/2034 |

Bảo trì tiêu chuẩn LTS dành cho Main trong 5 năm. ESM mở rộng phạm vi và thời gian bảo trì; Legacy là lựa chọn bổ sung riêng, không tự có chỉ vì máy đang dùng LTS. Trước mỗi đợt, đối chiếu lại lịch chính thức và điều kiện áp dụng, không dùng bảng học tập như cam kết hợp đồng.

**Hệ quả lập lịch:** trong tình huống tháng 12/2026, máy 20.04 không thể được xếp cùng nhóm “còn bảo trì tiêu chuẩn” với máy 24.04. Máy 22.04 cần kế hoạch chuyển đổi trước mốc 05/2027, nhưng điều đó không tự động biến bản vá tuần này thành một lần nâng cấp hệ điều hành.

### 2.2. Phạm vi hỗ trợ không chỉ là số phiên bản

Theo [giải thích dịch vụ Ubuntu Pro](https://ubuntu.com/pro/docs/services-overview/), `esm-infra` kéo dài bảo trì cho hạ tầng thuộc Main sau giai đoạn tiêu chuẩn; `esm-apps` mở rộng bảo trì cho Universe trong chu kỳ LTS tương ứng.

Trong hồ sơ máy, cần phân biệt:

- **Có quyền sử dụng dịch vụ:** thuê bao cho phép dùng dịch vụ đó.
- **Dịch vụ đã bật:** cấu hình trên máy thực sự cho phép nhận cập nhật.
- **Có đường nhận và cài bản vá:** nguồn truy cập được, metadata hợp lệ, gói không bị giữ hoặc chặn.
- **Bản vá đã có hiệu lực:** phần mềm đang chạy đã chuyển sang trạng thái được sửa.

`pro status` thể hiện dịch vụ đã bật hay tắt; chỉ thấy `ENTITLED=yes` chưa đủ. Tham khảo [cách quản lý ESM của Canonical](https://ubuntu.com/pro-client/docs/en/latest/howtoguides/enable_esm_infra/). Không đưa token thuê bao vào bảng kiểm kê, kho mã hoặc nhật ký dùng chung.

Gói PPA, gói nhà cung cấp, phần mềm tự biên dịch và Snap cần được theo dõi theo nguồn riêng. Không đánh dấu toàn bộ phần mềm trên máy là “được Pro bảo vệ” chỉ vì máy đã gắn thuê bao.

## 3. Thu thập đầu vào trước khi đặt giờ

### 3.1. Bộ kiểm tra minh họa trên từng máy

Các lệnh dưới đây đọc thông tin cục bộ. Kết quả APT phụ thuộc độ mới của metadata; việc làm mới bằng `apt update` là một bước riêng có truy cập mạng và ghi cache, phải được thực hiện theo quy trình được phép.

```bash
# Nhận dạng hệ điều hành, kernel thực sự đang chạy và múi giờ
cat /etc/os-release
uname -r
timedatectl status

# Phạm vi bảo mật của các gói APT và trạng thái dịch vụ Pro
pro status
pro security-status
pro security-status --thirdparty
pro security-status --unavailable

# Gói bị giữ, gói có ứng viên cập nhật và cấu hình APT hiệu lực
apt-mark showhold
apt list --upgradable
apt-config dump

# Dấu hiệu cần reboot; không có marker KHÔNG có nghĩa mọi thứ đã an toàn
if test -f /run/reboot-required; then
    cat /run/reboot-required
    if test -f /run/reboot-required.pkgs; then
        cat /run/reboot-required.pkgs
    fi
fi

# Sức khỏe ban đầu và lịch công việc nền
systemctl --failed
systemctl list-timers --all

# Chỉ dùng trên máy có snapd
snap list
snap refresh --time
snap changes
```

`pro security-status` tổng hợp các gói APT theo nguồn và phạm vi bảo mật; không thay thế kiểm kê Snap hay ứng dụng tự triển khai. Nó có thể cảnh báo khi cache APT cũ. Xem [tài liệu diễn giải security-status](https://ubuntu.com/pro-client/docs/en/latest/explanations/how_to_interpret_the_security_status_command/).

Để điều tra một gói cụ thể, dùng `apt-cache policy TEN_GOI` với tên thực tế đã kiểm kê. Ghi lại cả phiên bản đang cài, ứng viên và nguồn; một gói có nguồn lạ hoặc không còn tải được phải có người chịu trách nhiệm xử lý.

Nếu máy có Livepatch, kiểm tra thêm:

```bash
canonical-livepatch status --verbose
```

Đọc riêng trạng thái kết nối, kernel được bảo trì, bản vá đã áp dụng và khuyến nghị nâng kernel/reboot. “Không có live patch khả dụng” không đồng nghĩa “mọi lỗ hổng đã được vá”. [Tài liệu trạng thái Livepatch](https://ubuntu.com/security/livepatch/docs/client/how-to-guides/operations/check-client-status/) giải thích các kết quả này. Không dùng tùy chọn xuất bí mật khi thu thập báo cáo.

Nếu `needrestart` đã được cài, có thể yêu cầu **chỉ liệt kê**:

```bash
sudo needrestart -r l
```

Tham số `-r l` chọn chế độ liệt kê, không phải yêu cầu khởi động lại hàng loạt dịch vụ. Đối chiếu [manpage needrestart của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/needrestart.1.html) và phiên bản trên máy. Không tự cài thêm công cụ vào production chỉ để hoàn thành bảng kiểm.

### 3.2. Hồ sơ tối thiểu của một máy

Một dòng kiểm kê nên có:

| Nhóm dữ liệu | Nội dung cần ghi |
| --- | --- |
| Nhận dạng | Tên máy, vai trò, môi trường, người phụ trách, miền sự cố |
| Nền tảng | Ubuntu, kiến trúc, kernel đang chạy, GA/HWE hoặc kernel đám mây |
| Bảo mật | Mốc hỗ trợ, ESM thực tế, nguồn bên thứ ba, hold/blacklist |
| Việc phải làm | Danh sách gói, phiên bản đích, dịch vụ cần restart, lý do reboot |
| Khả dụng | Phụ thuộc, năng lực còn lại, quorum, số máy tối đa được gián đoạn |
| Khôi phục | Bản sao lưu/image đã thử, đường console, thời gian phục hồi |
| Lịch | Múi giờ, hạn hoàn tất, cửa sổ được phép, người trực |
| Bằng chứng | Thời điểm kiểm kê, log trước/sau, kết quả kiểm thử |

Nếu chưa biết phạm vi kernel hoặc khả năng khôi phục, trạng thái là **chưa xác minh**, không phải “không cần làm gì”.

## 4. Phân loại công việc theo tác động

| Loại việc | Điều phải hoàn tất | Cách xếp lịch |
| --- | --- | --- |
| Cập nhật gói không ảnh hưởng tiến trình đang chạy | Cài và kiểm thử chức năng liên quan | Có thể dùng cửa sổ nhẹ nếu đã kiểm chứng tác động |
| Cập nhật thư viện hoặc daemon | Cài, restart đúng dịch vụ, kiểm thử | Đưa máy ra khỏi phục vụ trước khi có thể xảy ra restart |
| Cập nhật kernel cần chuyển sang kernel mới | Cài kernel, reboot, xác nhận kernel sau boot | Cần cửa sổ reboot và đường cứu hộ |
| Livepatch đang bảo vệ kernel hiện tại | Xác minh trạng thái và hạn bảo vệ cụ thể | Có thể bố trí reboot có kiểm soát, không hoãn vô hạn |
| Nâng cấp Ubuntu LTS | Kiểm thử tương thích, nâng bản, reboot, nghiệm thu | Một thay đổi riêng, dài hơn bản vá thông thường |

### 4.1. Cài gói, restart dịch vụ và reboot là ba thời điểm khác nhau

Một dịch vụ có thể còn giữ thư viện cũ sau khi gói trên đĩa đã được thay. Từ Ubuntu 24.04 LTS, `needrestart` mặc định có thể tự restart các dịch vụ bị ảnh hưởng, có các trường hợp loại trừ. Vì vậy việc cài gói cũng có thể gây gián đoạn trước khi người vận hành chủ động reboot. Xem [thay đổi needrestart trên Ubuntu 24.04](https://discourse.ubuntu.com/t/needrestart-changes-in-ubuntu-24-04-service-restarts/44671/1).

Với máy chủ cân bằng tải, thứ tự an toàn là **rút máy khỏi luồng phục vụ trước khi cài**, không phải cài trên tất cả máy rồi mới lần lượt reboot. “Rút máy” còn gồm chờ kết nối đang xử lý kết thúc và xác nhận các máy còn lại chịu được tải.

### 4.2. Giới hạn của Livepatch

Livepatch xử lý một phạm vi lỗ hổng kernel nghiêm trọng; nó không thay cho toàn bộ cập nhật APT. Chuyển sang phiên bản kernel mới vẫn cần reboot; firmware, microcode và thành phần mức thấp cũng có thể phát sinh yêu cầu reboot. Đó là lý do một máy có Livepatch vẫn phải có lịch bảo trì. [Canonical: khi nào cần reboot](https://ubuntu.com/security/livepatch/docs/client/explanation/troubleshooting/do-i-need-to-reboot/).

Khả năng dùng Livepatch phụ thuộc tổ hợp bản Ubuntu, kiến trúc, phiên bản và flavor kernel. Không lấy hạn hỗ trợ của LTS làm hạn bảo vệ cho một kernel đang chạy mãi mãi. Đối chiếu [ma trận kernel được Livepatch hỗ trợ](https://ubuntu.com/security/livepatch/docs/client/reference/platform/supported-kernels/) khi lập lịch.

Dấu `/run/reboot-required` là một tín hiệu, không phải phép kiểm tra bảo mật toàn diện. Client Livepatch mới có thể bỏ thông báo reboot sau một cập nhật kernel khi đáp ứng chính sách tương ứng; xem [cơ chế xử lý thông báo reboot](https://ubuntu.com/security/livepatch/docs/client/explanation/architecture/reboot-marker-suppression/). Khi đó vẫn phải đối chiếu kernel đích và lý do bảo trì, không suy ra rằng lần reboot đã xảy ra.

### 4.3. Không trộn đường cập nhật APT với Snap

Snap có lịch refresh riêng. Kiểm tra `snap refresh --time`, các thay đổi đang chạy và chính sách quản lý refresh trước khi nhận một cửa sổ là “không có thay đổi nền”. Tài liệu [quản lý cập nhật Snap](https://snapcraft.io/docs/how-to-guides/manage-snaps/manage-updates/) mô tả timer và hold; một hold phải có lý do và ngày gỡ theo kế hoạch của đơn vị.

Snap dịch vụ có thể dừng/chạy lại trong refresh, không chỉ ảnh hưởng ứng dụng desktop đang mở. Xem [refresh awareness](https://snapcraft.io/docs/explanation/how-snaps-work/refresh-awareness/). Không dùng “APT không báo reboot” để kết luận Snap không gây gián đoạn.

## 5. Từ kiểm kê đến hạn hoàn tất

### 5.1. Chọn nhóm theo mức tương đồng, không chỉ theo phiên bản Ubuntu

Một nhóm triển khai nên tương đồng về:

- Bản Ubuntu, kernel/flavor, kiến trúc và nguồn bản vá.
- Vai trò ứng dụng, driver, kiểu lưu trữ và cấu hình khởi động.
- Cách restart, khả năng dự phòng và quy trình kiểm thử.

Máy 24.04 GA chạy web không đại diện cho máy 24.04 HWE có GPU. Một canary thành công trên 24.04 không cho phép bỏ thử nghiệm trên 20.04. Với hệ thống nhiều vùng, phân tán các đợt qua các miền sự cố thay vì đưa toàn bộ một tầng phụ thuộc xuống cùng lúc.

### 5.2. Xác định hạn bảo mật trước, tìm cửa sổ phù hợp sau

Đơn vị có thể dùng quy tắc nội bộ:

```text
Hạn hoàn tất của một thay đổi =
    mốc sớm nhất đang áp dụng trong:
    - hạn xử lý lỗ hổng theo đánh giá rủi ro nội bộ;
    - hạn kernel cụ thể tiếp tục được bảo vệ;
    - hạn chuyển khỏi phạm vi hỗ trợ, đã trừ thời gian dự phòng.
```

Đây là cách tổ chức công việc, không phải SLA chung do Canonical quy định. Chỉ dùng các hạn có dữ liệu kiểm chứng. Một lỗi đang bị khai thác và áp dụng cho dịch vụ công khai có thể cần cửa sổ khẩn cấp, không đợi lịch tuần; một thay đổi không áp dụng cho máy đó không nên bị đẩy vào cùng đợt chỉ vì cùng nhãn “critical”.

Phải dành thời gian cho thử nghiệm và phục hồi **bên trong** hạn hoàn tất. Nếu cửa sổ thường kỳ muộn hơn hạn, mở quy trình thay đổi khẩn cấp hoặc áp dụng biện pháp giảm rủi ro được phê duyệt. Không đổi tên việc trì hoãn thành “đã khắc phục”.

### 5.3. Chọn số máy được gián đoạn bằng năng lực thực tế

Đối với dịch vụ stateless, có thể kiểm tra sơ bộ:

```text
Số máy còn khỏe sau khi rút một đợt >= số máy cần để chịu tải mục tiêu
```

Nhưng phép đếm không thay cho đo tải. Nếu cụm có 4 máy và cần ít nhất 3 máy khỏe, đợt tối đa là 1 máy, với điều kiện cả 3 máy còn lại thật sự sẵn sàng. Nếu một máy khác đang lỗi, đợt đó không được mở.

Với cơ sở dữ liệu hoặc cụm có quorum, cần thêm quy tắc thành viên, replication lag, bầu chọn leader và tính nhất quán dữ liệu. Không áp dụng máy móc quy tắc “mỗi lần một máy” rồi coi mọi cụm đều an toàn.

## 6. Ví dụ xuyên suốt: lập lịch cho 12 máy

### 6.1. Dữ kiện tình huống

Giả định nhóm vận hành kiểm kê ngày **15/12/2026**. Tất cả lịch bên dưới dùng **Asia/Ho_Chi_Minh, UTC+07:00**, dù một số máy đặt giờ hệ thống UTC. Người vận hành có quyền bảo trì các máy; việc mua thuê bao mới không thuộc thay đổi này.

| Nhóm | Số máy và phiên bản | Hỗ trợ đã kiểm kê | Công việc và ràng buộc |
| --- | --- | --- | --- |
| WEB01–WEB04 | 4 máy Ubuntu 24.04 LTS | Pro, ESM liên quan và Livepatch đang hoạt động; kernel thuộc tổ hợp được hỗ trợ | Có kernel mới đã kiểm thử; chủ động reboot lần lượt; tối thiểu 3 máy phục vụ |
| JOB01–JOB03 | 3 máy Ubuntu 22.04 LTS | Gói thuộc Main còn trong thời hạn tiêu chuẩn; không Pro | Cập nhật thư viện, restart worker; tạm ngừng nhận job và chờ job đang chạy hoàn tất |
| LEGACY01 | 1 máy Ubuntu 20.04 LTS | Pro; esm-infra và esm-apps đều enabled | Dịch vụ độc lập, không HA; cửa sổ dừng riêng |
| LEGACY02 | 1 máy Ubuntu 20.04 LTS | Đã gắn Pro, có quyền esm-infra nhưng dịch vụ này disabled | Có khoảng trống nhận bản vá Main; phải sửa đường nhận bản vá trước, không coi là máy đã được bảo vệ |
| DESK01–DESK03 | 3 máy Ubuntu Desktop 24.04 LTS | Gói Main còn tiêu chuẩn; không Pro; có ứng dụng Snap | Bảo trì ngoài giờ người dùng, lưu công việc; kiểm tra lại yêu cầu reboot sau cập nhật |

Tổng số máy là **4 + 3 + 1 + 1 + 3 = 12**. Nhóm JOB không được kết luận trước là “không cần reboot”: nhận định ban đầu chỉ là chưa thấy yêu cầu, phải đánh giá lại sau cài gói. Với phần mềm ngoài phạm vi đã ghi, cần một dòng kiểm kê và người chịu trách nhiệm riêng.

Các giả định vận hành bổ sung:

- WEB là stateless; dữ liệu ghi được lưu ở dịch vụ bên ngoài và không có migration schema trong đợt này.
- Đã đo được 3 WEB chịu tải mục tiêu có dự phòng. Cả 4 máy đều khỏe trước đợt.
- Thử nghiệm trước đó ước tính một lượt WEB gồm rút tải, cài, reboot và kiểm thử mất 20 phút.
- Có image máy WEB đã biết hoạt động tốt; thao tác dựng lại và kiểm thử phục hồi đã được diễn tập trong 20 phút. Không coi việc chỉ tạo snapshot là bằng chứng đạt thời gian này.
- Mỗi nhóm có thử nghiệm đại diện riêng. Chỉ nhánh WEB được triển khai chi tiết dưới đây; các nhóm khác có runbook riêng trước khi mở cửa sổ.
- Đánh giá lỗ hổng của đợt này cho phép lịch thường kỳ đã chọn. Nếu xuất hiện thông tin làm thay đổi hạn, phải lập lại lịch.

### 6.2. Ưu tiên trước cửa sổ

**LEGACY02 là việc phải làm rõ đầu tiên, không phải để cuối vì “máy cũ ít thay đổi”.** Ngay ngày kiểm kê, chủ máy xác minh vì sao esm-infra tắt, quyền thuê bao hiện có và cấu hình nguồn. Chỉ bật lại dịch vụ theo thay đổi đã được phê duyệt; sau đó kiểm tra lại metadata, nguồn ứng viên và các bản vá tồn đọng.

Không giả định việc bật ESM tự cài toàn bộ bản vá hoặc làm các tiến trình đang chạy trở nên an toàn. Nếu chưa sửa được khoảng trống hỗ trợ, ghi một ngoại lệ có hạn xử lý, biện pháp giảm phơi nhiễm và người chịu trách nhiệm. Không ghi LEGACY02 vào danh sách “đã bảo trì” chỉ vì LEGACY01 có cùng phiên bản.

Đối với WEB, Livepatch đang khỏe cho phép chọn một cửa sổ reboot có kiểm soát trong hạn đã xác minh. Trong tình huống này, nhóm vẫn quyết định chuyển sang kernel đã kiểm thử, thay vì tiếp tục dồn nợ reboot.

### 6.3. Lịch tổng thể đề xuất

Các cửa sổ là **đề xuất vận hành của tình huống**, không phải lịch mặc định của Ubuntu.

| Mốc | Phạm vi | Điều kiện mở cửa sổ |
| --- | --- | --- |
| 15/12, trong ngày | Xác minh và sửa đường nhận bản vá của LEGACY02 | Có quyền thuê bao sẵn; kiểm tra nguồn, không thay đổi ứng dụng ngoài phạm vi |
| 16/12 | Thử nghiệm trên bản sao/nhóm thử của từng loại máy | Gói đích, boot, cấu hình mạng, dịch vụ và khôi phục đã được kiểm chứng |
| 17/12, 18:00–20:00 | DESK, thử một máy trước | Người dùng lưu công việc; quản lý cả refresh Snap và cập nhật APT |
| 17/12, 20:00–22:00 | JOB, lần lượt từng worker | Hàng đợi kiểm soát được, không hủy job đang chạy, thử một worker trước |
| 18/12, 01:00–03:30 | WEB, canary rồi lần lượt | 4 máy khỏe, tải cho phép, console sẵn, không thay đổi nền xung đột |
| 19/12, 20:00–22:00 | LEGACY, từng dịch vụ độc lập | Chủ dịch vụ chấp nhận thời gian dừng; khoảng trống ESM đã xử lý; backup đã thử |

Lịch không cho cùng một người vận hành xử lý hai đợt cùng lúc. Mỗi nhóm phải tự chia thời gian thử, quan sát và khôi phục trong cửa sổ; nếu diễn tập cho thấy không đủ, phải giảm số máy hoặc mở thêm cửa sổ. Thời gian thử trên WEB không được dùng làm ước lượng cho LEGACY.

Riêng LEGACY02, cửa sổ 19/12 chỉ hợp lệ nếu kết quả đánh giá bản vá tồn đọng cho phép chờ đến đó. Nếu phát hiện bản vá cần hoàn tất sớm hơn, phải đẩy việc cài/restart vào một cửa sổ khẩn cấp riêng.

### 6.4. Chi tiết đợt WEB: canary, quan sát, mở rộng

**Canary** là máy nhận thay đổi đầu tiên để kiểm tra trên điều kiện gần thực tế trước khi mở rộng. Chọn WEB01 vì nó đại diện cho cấu hình nhóm, không phải vì nó ít quan trọng đến mức có thể bỏ qua lỗi.

| Giờ ngày 18/12, UTC+07:00 | Bước | Điểm kiểm soát |
| --- | --- | --- |
| Trước 01:00 | Kiểm tra quyền mở thay đổi | Cả 4 WEB khỏe, bộ gói đúng bản đã thử, không còn tác vụ cài gói khác |
| 01:00–01:20 | WEB01: drain, cài gói đã duyệt, reboot, kiểm thử | Chưa đưa lại vào tải nếu chưa đạt tiêu chí |
| 01:20–01:50 | Đưa WEB01 vào tải có kiểm soát và quan sát | 30 phút canary; không sửa WEB02–04 |
| 01:50–02:10 | WEB02 | Chỉ bắt đầu nếu WEB01 và toàn cụm vẫn khỏe |
| 02:10–02:30 | WEB03 | WEB02 đã trở lại phục vụ và đạt kiểm thử |
| 02:30–02:50 | WEB04 | Tiếp tục giữ tối thiểu 3 WEB phục vụ |
| 02:50–03:30 | Dự phòng khôi phục, quan sát toàn cụm, chốt hồ sơ | Không nhét thêm thay đổi “tiện thể” |

Tổng thời gian dự kiến là **4 × 20 + 30 = 110 phút**, còn **40 phút** trong cửa sổ 150 phút. Đây là ngân sách có điều kiện, không phải lý do chạy vội khi một máy mất lâu hơn dự kiến.

Đặt **02:50 là giờ muộn nhất bắt đầu khôi phục** để còn thời gian phục hồi 20 phút và kiểm tra kết thúc. Không mở một lượt mới nếu ước lượng hiện tại khiến vượt mốc này. Một lỗi cần khôi phục sớm thì thực hiện ngay, không đợi đến giờ chốt.

Trình tự một lượt WEB:

1. Xác nhận ba máy còn lại vẫn đủ năng lực và cảnh báo không có sự cố mới.
2. Rút máy khỏi cân bằng tải; xác nhận kết nối đang xử lý đã được xử lý theo runbook.
3. Đối chiếu danh sách gói đích, nguồn và thay đổi cấu hình. Nếu danh sách khác bản đã thử, dừng để đánh giá lại.
4. Cài đúng phạm vi đã duyệt. Giả định gói có thể restart dịch vụ ngay trong bước này.
5. Reboot có giám sát qua console theo runbook đã duyệt.
6. Xác nhận máy boot vào kernel đích; kiểm tra mạng, dịch vụ và giao dịch thử trước khi nhận tải.
7. Chỉ mở lượt tiếp theo sau khi máy này trở lại khỏe và toàn cụm đủ năng lực.

Bài học không đưa vòng lặp SSH cập nhật/reboot cả fleet. Một câu lệnh chạy thành công không thay được các điểm kiểm soát giữa từng máy.

### 6.5. Tiêu chí đi tiếp và điều kiện dừng

Ngưỡng sau do nhóm vận hành **giả định cho bài tập**, cần thay bằng SLO và dữ liệu nền thực tế khi áp dụng:

| Kiểm tra | Điều kiện đi tiếp |
| --- | --- |
| Khởi động | Máy truy cập được trong ngân sách đã diễn tập; kernel chạy đúng phiên bản đích |
| Hệ điều hành | Không có failed unit mới thuộc phạm vi thay đổi; không có lỗi boot nghiêm trọng mới |
| Mạng | Địa chỉ, route, DNS và kết nối ứng dụng đúng thiết kế; cấu hình Netplan cũ vẫn hoạt động |
| Ứng dụng | Health check và giao dịch thử thành công; không chỉ kiểm tra cổng TCP mở |
| Chỉ số dịch vụ | Tỷ lệ lỗi không tăng quá 0,2 điểm phần trăm và p95 không tăng quá 10% so với nền trong 30 phút canary |
| Năng lực cụm | Ít nhất 3 WEB khỏe tại mọi thời điểm bảo trì |

Ví dụ nền lỗi 0,10% thì ngưỡng tăng 0,2 điểm phần trăm tương ứng 0,30%, không phải 0,1002%. Khoảng quan sát phải có đủ lưu lượng đại diện. Nếu ban đêm gần như không có request, dùng lưu lượng kiểm thử đã được duyệt hoặc kéo dài quan sát; 30 phút “không có lỗi vì không có traffic” chưa đủ.

Dừng mở rộng khi có một trong các tình huống:

- Không thể drain an toàn, mất quyền console hoặc không xác nhận được bản phục hồi.
- APT báo nguồn lỗi, phụ thuộc bất thường, gói bị giữ chưa được giải thích hoặc định xóa thành phần ngoài phạm vi.
- Máy boot sai kernel, mạng không lên, giao dịch thử lỗi hoặc chỉ số vượt ngưỡng.
- Một WEB khác bất ngờ lỗi, làm mất dự phòng.
- Không còn đủ ngân sách cho cập nhật, kiểm thử và khôi phục trước giờ chốt.

Dừng rollout không nhất thiết là khôi phục ngay mọi máy đã đạt. Giữ các máy khỏe phục vụ, cô lập máy lỗi và chọn hành động dựa trên tình trạng thực tế. Không tự động chuyển sang máy tiếp theo chỉ để đạt đủ số lượng.

## 7. Phối hợp cập nhật tự động với điều phối fleet

`unattended-upgrades` có thể cài gói và tùy cấu hình có thể tự reboot. `Automatic-Reboot-Time` dạng giờ-phút dùng múi giờ cục bộ; nó không biết quorum hoặc thứ tự các máy. Tham khảo [cập nhật tự động trên Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

Với nhánh WEB, chính sách mong muốn là bộ điều phối sở hữu việc reboot. Một cấu hình minh họa cần được quản lý qua hệ thống cấu hình đã duyệt là:

```text
Unattended-Upgrade::Automatic-Reboot "false";
```

Đây chỉ là một phần chính sách. Nó **không ngăn cài gói hoặc restart dịch vụ**, cũng không vô hiệu hóa mọi nguồn có thể reboot máy. Trước khi triển khai:

- Xác minh ai sở hữu lịch cài gói trên nhóm WEB, không để cài nền đồng thời với canary.
- Kiểm tra cấu hình hiệu lực bằng `apt-config dump`, các timer và quy tắc của công cụ quản trị hiện có.
- Nếu đơn vị chuyển từ tự cài nền sang cài có điều phối, phải có thay đổi được duyệt, lịch thay thế, giám sát hàng ngày và hạn xử lý bản vá. Không chỉ tắt cập nhật rồi quên.
- Không xóa lock APT/dpkg để ép chạy; tìm tác vụ đang giữ lock và chờ hoặc xử lý theo quy trình.
- Với desktop, thông báo trước cho người dùng và kiểm tra công việc chưa lưu. Không dựa vào việc “có người đăng nhập” như một bảo đảm rằng máy sẽ không tự reboot.

Không đặt cùng giờ tự reboot trên tất cả máy có dự phòng. Việc cho phép chậm ngẫu nhiên cũng chỉ giảm khả năng trùng giờ, không bảo đảm chỉ một máy bị gián đoạn. Khóa điều phối, kiểm tra sức khỏe và giới hạn đợt mới là cơ chế bảo vệ yêu cầu sẵn sàng.

## 8. Khôi phục khi canary không đạt

### 8.1. Chuẩn bị trước thay đổi

Với WEB trong ví dụ, cần có image phục hồi, cấu hình đã lưu, quyền console và xác nhận máy không chứa dữ liệu ghi duy nhất. Người vận hành biết rõ cách tách máy lỗi khỏi luồng phục vụ và dựng lại từ image đã thử.

Với LEGACY có dữ liệu cục bộ, cần bản sao lưu nhất quán ở mức ứng dụng, quy trình phục hồi và thời điểm dữ liệu có thể khôi phục. Snapshot VM đơn thuần có thể không bảo đảm tính nhất quán của dữ liệu đang ghi. Phải thống nhất:

- **RTO:** khoảng thời gian phục hồi mục tiêu.
- **RPO:** mức mất dữ liệu tối đa chấp nhận được, thường diễn đạt bằng thời gian.
- Những thay đổi dữ liệu nào diễn ra sau bản sao lưu và cách xử lý chúng.

Không sao chép RTO 20 phút của WEB sang LEGACY khi chưa diễn tập.

### 8.2. Quyết định trong đợt WEB

Nếu WEB01 không đạt sau cập nhật:

1. Giữ WEB01 ngoài cân bằng tải; dừng WEB02–04.
2. Giữ ba WEB chưa đổi phục vụ, xác nhận tải vẫn nằm trong khả năng.
3. Thu thập log đủ để phân biệt lỗi boot/kernel với lỗi gói hoặc cấu hình.
4. Nếu cần, dựng lại WEB01 từ image đã biết tốt theo runbook. Không khôi phục cả dịch vụ dữ liệu bên ngoài.
5. Kiểm thử lại trước khi đưa vào tải; mở một đợt khác sau khi đã xác định nguyên nhân và sửa bài thử.

Boot vào kernel cũ có thể là biện pháp cứu hộ cho lỗi kernel, nhưng không hoàn tác toàn bộ gói, cấu hình hay dữ liệu. Kernel cũ cũng có thể còn lỗ hổng. Nếu phải dùng nó, ghi rõ trạng thái rủi ro và hạn sửa tiếp, không coi đó là kết thúc bảo trì thành công.

Không dùng “hạ tất cả gói về phiên bản cũ” làm phương án khôi phục mặc định: nguồn có thể không còn phiên bản đó, phụ thuộc có thể lệch và script nâng cấp dữ liệu không nhất thiết có chiều ngược. Không chạy dọn kernel cũ trước khi xác nhận kernel mới và đường khôi phục.

## 9. Kế hoạch nâng LTS là một luồng riêng

Vá bảo mật trong một bản Ubuntu không giống chuyển sang bản Ubuntu khác. Với nâng cấp tại chỗ, Canonical hỗ trợ đường LTS tuần tự và khuyến nghị sao lưu, đọc release notes, chuẩn bị trước khi dùng công cụ nâng bản. Xem [hướng dẫn nâng cấp Ubuntu Server](https://ubuntu.com/os/docs/latest/how-to/system-management/releases-and-support/upgrade-ubuntu-server/).

Trong tình huống này:

- JOB đang ở 22.04 cần một dự án chuyển đổi trước khi hết phạm vi hỗ trợ đang dựa vào. Mốc chuẩn bị nên sớm hơn 05/2027 để còn thử ứng dụng và khôi phục.
- Nếu chọn nâng tại chỗ từ 20.04 lên 24.04, phải đi theo từng chặng 20.04 → 22.04 → 24.04, kiểm tra điều kiện và nghiệm thu ở mỗi chặng.
- Một lựa chọn khác là dựng máy mới ở bản đích được tổ chức hỗ trợ rồi di chuyển ứng dụng/dữ liệu. Đây là migration, không phải “nâng thẳng tại chỗ”.
- Không sửa tên codename trong nguồn APT để giả lập nâng bản. Không gộp nâng LTS, đổi Netplan, thay driver và cập nhật ứng dụng lớn vào đợt vá kernel của WEB.

ESM có thể tạo khoảng thời gian để chuyển đổi có kiểm soát, nhưng không loại bỏ nhu cầu kiểm thử tương thích hoặc quản lý phần mềm ngoài phạm vi.

## 10. Chốt kết quả và theo dõi phần chưa xong

Hồ sơ sau bảo trì cần trả lời được: máy nào đã thay đổi gì, bản vá đã có hiệu lực chưa, có còn việc phải làm hay không.

```text
Mã thay đổi:
Máy / nhóm:
Thời điểm bắt đầu và kết thúc, kèm múi giờ:
Phiên bản Ubuntu:
Kernel trước / kernel đích / kernel thực sự chạy sau:
Gói và nguồn bản vá đã áp dụng:
Dịch vụ đã restart; giao dịch thử:
Trạng thái Pro / ESM / Livepatch liên quan:
Yêu cầu reboot còn lại và nguyên nhân:
Kết quả kiểm thử, quan sát và log:
Khôi phục đã dùng nếu có:
Ngoại lệ, người phụ trách và hạn xử lý:
```

Đừng chỉ báo “12/12 đã chạy lệnh cập nhật”. Có thể 10 máy đã đạt, một máy chưa restart dịch vụ và một máy còn lỗi nguồn ESM. Kết quả đúng phải giữ các trạng thái này riêng.

Trước khi đóng thay đổi:

- Đối chiếu kernel sau boot với kernel đích, không chỉ thấy uptime nhỏ.
- Xác minh chức năng ứng dụng và sức khỏe toàn nhóm, kể cả phụ thuộc mạng.
- Kiểm tra lại gói giữ, bản vá tồn đọng và trạng thái dịch vụ; giải thích phần còn lại.
- Khôi phục chính sách lịch nền/hold tạm thời theo thiết kế đã duyệt.
- Gắn hạn và người phụ trách cho mọi ngoại lệ; lên lịch kiểm tra lại có trách nhiệm.
- Ghi nhận thời gian thực tế để cải thiện dự toán lượt sau.

Một lần reboot thành công không tự xác nhận mọi lỗ hổng đã được xử lý; ngược lại, không có bản vá mới cũng không chứng minh máy nằm trong phạm vi hỗ trợ.

## 11. Tự kiểm tra với chính tình huống 12 máy

### Câu hỏi

1. Có thể đưa WEB01 và WEB02 ra khỏi tải cùng lúc để tiết kiệm thời gian không?
2. LEGACY02 đã có Pro và quyền esm-infra, tại sao chưa được đánh dấu đủ phạm vi nhận bản vá?
3. Nếu WEB01 đạt health check nhưng p95 tăng 18% trong thời gian canary, có bắt đầu WEB02 theo lịch không?
4. Nếu không thấy marker reboot trên WEB01 có Livepatch, có thể kết luận máy đã boot vào kernel đích không?
5. Nếu xử lý WEB01 kéo dài thêm 35 phút, có giữ nguyên lịch của ba máy còn lại không?

### Tự đối chiếu

1. Không. Cụm cần ít nhất 3 trong 4 máy phục vụ; rút 2 máy vi phạm ngay điều kiện năng lực.
2. Quyền sử dụng khác với trạng thái đã bật và đường nhận bản vá hoạt động. Cần sửa nguyên nhân dịch vụ tắt, xác minh nguồn rồi xử lý bản vá tồn đọng.
3. Không. Mức tăng 18% vượt ngưỡng 10% của bài tập; dừng mở rộng và điều tra trước.
4. Không. Phải kiểm tra kernel đang chạy và trạng thái liên quan; marker không phải biên bản reboot.
5. Không giữ nguyên một cách máy móc. Dự toán tăng từ 110 lên 145 phút, chỉ còn 5 phút trong cửa sổ 150 phút, không đủ dự phòng khôi phục 20 phút. Phải giảm phạm vi hoặc mở cửa sổ khác, không lấy thời gian phục hồi làm thời gian cài thêm.

**Nguyên tắc cuối cùng:** lập lịch theo phạm vi hỗ trợ thực tế, tác động lúc chạy và khả năng phục hồi của dịch vụ. Giờ bảo trì chỉ có ý nghĩa khi đi kèm điều kiện mở đợt, bằng chứng đạt và quyền dừng.
