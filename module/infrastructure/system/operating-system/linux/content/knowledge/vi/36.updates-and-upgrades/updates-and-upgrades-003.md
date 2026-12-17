# Kiểm tra vòng đời hỗ trợ của bản Ubuntu đang sử dụng

Trong quản trị Linux, một máy vẫn khởi động và chạy ứng dụng bình thường chưa đủ để kết luận rằng nó còn được bảo trì bảo mật. Trước khi lên lịch cập nhật hoặc nâng cấp, cần xác định đúng bản phát hành, mốc hỗ trợ và phạm vi gói thực sự được bao phủ.

Bài này tập trung vào việc **kiểm tra và ghi nhận**, không thực hiện nâng cấp hệ điều hành, kích hoạt thuê bao hay thay đổi nguồn APT. Môi trường thực hành là Ubuntu Desktop hoặc Ubuntu Server đã cài sẵn.

## 1. Kết quả cần đạt

Sau khi kiểm tra một máy, người quản trị phải trả lời được:

- Máy đang chạy bản Ubuntu nào, dựa trên dữ liệu của chính máy?
- Mốc đang dùng để đánh giá là bảo trì tiêu chuẩn hay một lựa chọn mở rộng?
- Có bằng chứng nào cho thấy dịch vụ mở rộng đã được bật?
- Những gói nào cần kiểm tra riêng trước khi kết luận về cả hệ thống?
- Bước tiếp theo là tiếp tục bảo trì, xác minh thêm hay lập kế hoạch chuyển bản?

Không gộp ba kết luận khác nhau thành một: **bản phát hành còn hạn**, **gói nằm trong phạm vi bảo trì**, và **bản vá đã được cài**.

## 2. Đọc đúng bảng vòng đời

Ubuntu LTS có 5 năm bảo trì bảo mật tiêu chuẩn; bản interim có 9 tháng. Bài giữ **24.04 LTS làm nền lab hiện có**, không gọi đây là LTS mới nhất: bảng Canonical đã liệt kê 26.04 LTS. Cần tra hàng tương ứng với máy đang dùng, không chọn hàng mới nhất. [Nguồn: Ubuntu release cycle](https://ubuntu.com/about/release-cycle).

Các mốc cho nền lab:

| Bản phát hành | Hết bảo trì bảo mật tiêu chuẩn | Mốc ESM với Ubuntu Pro | Mốc Legacy add-on |
|---|---|---|---|
| Ubuntu 24.04 LTS | Tháng 5/2029 | Tháng 5/2034 | Tháng 5/2039 |

Hai cột cuối là lựa chọn có điều kiện, không tự động áp dụng cho mọi máy. Legacy là phần bổ sung, không mặc nhiên có chỉ vì đã dùng Pro. Tra lại [bảng vòng đời Canonical](https://ubuntu.com/about/release-cycle) khi ra quyết định; không tự suy ngày kết thúc chính xác từ một mốc tháng/năm.

## 3. Xác định bản phát hành trên đúng máy

Mở terminal của máy cần kiểm tra. Với máy chủ từ xa, xác nhận đúng phiên SSH; với môi trường container, ghi rõ đang kiểm tra hệ điều hành bên trong hay máy chủ bên ngoài.

Chạy:

```bash
date -I
grep -E '^(ID|PRETTY_NAME|VERSION_ID|VERSION_CODENAME)=' /etc/os-release
```

Ghi ngày kiểm tra kèm kết quả để người khác biết nhận định có hiệu lực tại thời điểm nào.

Trong `os-release`:

- `ID` nhận diện hệ điều hành.
- `VERSION_ID` nhận diện phiên bản để đối chiếu.
- `VERSION_CODENAME` là tên mã, nếu được cung cấp.
- `PRETTY_NAME` phù hợp để người đọc nhận biết hệ thống.

Đây là các trường nhận diện hệ điều hành, được mô tả trong [đặc tả os-release](https://www.freedesktop.org/software/systemd/man/devel/os-release.html). Đối chiếu cả tên và phiên bản; không kết luận một bản phân phối khác có cùng vòng đời chỉ vì nó cũng dùng APT.

Đừng dùng riêng số phiên bản kernel để chọn hàng trong bảng vòng đời Ubuntu. Nếu dữ liệu hệ thống mâu thuẫn với hồ sơ tài sản, đánh dấu cần xác minh thay vì tự chọn thông tin thuận tiện hơn.

## 4. Phân biệt phạm vi tiêu chuẩn với phạm vi mở rộng

Đối với LTS, tài liệu bảo mật Ubuntu phân biệt:

| Nhóm kiểm tra | Cách hiểu |
|---|---|
| Main/Restricted | Có bảo trì bảo mật tiêu chuẩn trong thời hạn LTS |
| Universe/Multiverse | Trong mô hình tiêu chuẩn, dựa vào hỗ trợ cộng đồng; không mặc nhiên ngang Main/Restricted |
| ESM | Phạm vi mở rộng phụ thuộc dịch vụ và quyền sử dụng Ubuntu Pro |

Bản vá bảo mật Ubuntu thường được đưa ngược vào phiên bản gói đang duy trì, nên số phiên bản upstream trông cũ chưa đủ để kết luận gói chưa được vá. [Nguồn: Ubuntu security updates](https://documentation.ubuntu.com/security/security-updates/).

Khi ghi kết luận, nêu rõ nhóm gói đang xét. Không biến một mốc vòng đời của hệ điều hành thành lời bảo đảm cho tất cả phần mềm trên máy. Với PPA, gói từ nhà cung cấp ngoài hoặc phần mềm được cài bằng cơ chế khác, lập danh sách kiểm tra riêng và tìm chính sách của nguồn tương ứng.

## 5. Kiểm tra Ubuntu Pro trên máy

Kiểm tra công cụ có sẵn trước:

```bash
command -v pro
```

Nếu có, chạy:

```bash
pro status
pro security-status
```

`pro status` cho biết máy đã gắn với thuê bao hay chưa và trạng thái từng dịch vụ. Khi máy đã gắn, `ENTITLED: yes` thể hiện quyền sử dụng; cần đọc thêm `STATUS` để biết dịch vụ có `enabled` hay không. Khi chưa gắn, `AVAILABLE: yes` chỉ thể hiện khả năng sử dụng nếu gắn thuê bao. [Nguồn: Pro CLI, pro status](https://ubuntu.com/pro-client/docs/en/docs/references/commands/#pro-status).

`pro security-status` giúp xem phạm vi bảo mật theo các gói APT đã cài và nguồn gốc của chúng, gồm nguồn Ubuntu, nguồn ngoài hoặc không còn nguồn xác định. Hình thức đầu ra thay đổi theo cấu hình máy. [Nguồn: diễn giải security-status](https://ubuntu.com/pro-client/docs/en/latest/explanations/how_to_interpret_the_security_status_command/).

Đọc riêng các mục liên quan đến `esm-infra` và `esm-apps`. Một thông báo mời dùng dịch vụ không phải bằng chứng máy đang nhận bản vá từ dịch vụ đó. Không tự chạy lệnh gắn tài khoản hoặc bật dịch vụ chỉ để hoàn thành việc kiểm tra.

Nếu không có `pro`, ghi “chưa kiểm tra được trạng thái Pro bằng công cụ trên máy”. Vẫn có thể tra mốc tiêu chuẩn từ bản phát hành; chưa được kết luận rằng máy chắc chắn có hoặc chắc chắn không có quyền mở rộng. Với hệ thống do tổ chức quản lý, đối chiếu tiếp hồ sơ thuê bao và cấu hình thực tế.

## 6. Một ví dụ xuyên suốt: kiểm tra máy lab 24.04 LTS

### Dữ kiện

Ngày kiểm tra giả định là **01/12/2026**. Máy lab có:

```text
ID=ubuntu
VERSION_ID="24.04"
VERSION_CODENAME=noble
```

Các kết quả còn lại được tóm tắt từ quá trình kiểm tra, không phải mẫu đầu ra nguyên văn:

- Pro Client báo máy chưa gắn với thuê bao Ubuntu Pro.
- Báo cáo gói có cả gói từ kho Ubuntu và gói từ bên thứ ba.
- Chưa thu thập bằng chứng về tình trạng cài bản vá.

Yêu cầu: viết kết luận ngắn về vòng đời và đề xuất bước tiếp theo. Không cài gói, không nâng cấp bản phát hành.

### Cách đối chiếu

1. Ghép `ID=ubuntu` với `VERSION_ID=24.04` để chọn đúng hàng 24.04 LTS.
2. So ngày giả định với mốc tiêu chuẩn trong bảng ở mục 2.
3. Dùng trạng thái Pro thực tế, không lấy cột ESM hoặc Legacy làm hạn hỗ trợ đã được kích hoạt.
4. Tách gói bên thứ ba khỏi nhận định về phạm vi Ubuntu.
5. Giữ tình trạng bản vá ở mức “chưa kiểm chứng”.

Biên bản phù hợp:

```text
Hệ thống: Ubuntu 24.04 LTS, noble
Ngày kiểm tra: 2026-12-01
Vòng đời: chưa qua mốc bảo trì bảo mật tiêu chuẩn
Pro: máy chưa gắn thuê bao; không dùng mốc mở rộng để kết luận
Phạm vi còn thiếu: chính sách bảo trì của gói bên thứ ba
Tình trạng bản vá: chưa kiểm chứng
Bước tiếp theo: kiểm tra bản vá và nguồn gói; ghi kế hoạch rà soát vòng đời
```

Kết luận “máy đã được vá đầy đủ” sẽ vượt quá dữ kiện. Kết luận “phải nâng cấp ngay vì không có Pro” cũng không phù hợp với phép đối chiếu trên. Việc có bản Ubuntu mới hơn là đầu vào cho kế hoạch nâng cấp, không thay thế việc kiểm tra vòng đời của máy đang chạy.

## 7. Xử lý kết quả kiểm tra

- **Còn trong thời hạn phù hợp:** tiếp tục quy trình kiểm tra và cài bản vá, đồng thời ghi lịch xem xét nâng cấp trước hạn.
- **Đã qua mốc tiêu chuẩn:** xác minh phạm vi mở rộng thực sự hoạt động hoặc ưu tiên kế hoạch chuyển sang bản còn được bảo trì. Không chỉ đổi nhãn hồ sơ thành “Pro”.
- **Thiếu hoặc mâu thuẫn bằng chứng:** ghi trạng thái chưa xác minh, chỉ rõ thông tin còn thiếu và người chịu trách nhiệm bổ sung.

Khi chuẩn bị chuyển bản LTS, lập công việc riêng cho sao lưu, kiểm tra khả năng khôi phục, tương thích ứng dụng và thời gian bảo trì. Không đổi tên mã kho APT để “sửa” một kết quả kiểm tra vòng đời.

Một lần kiểm tra hoàn chỉnh phải để lại được **bản phát hành + ngày kiểm tra + nguồn mốc vòng đời + phạm vi bảo trì + bằng chứng dịch vụ + hành động tiếp theo**. Đây là cơ sở để quyết định cập nhật hay nâng cấp, không phải chứng nhận rằng toàn bộ máy đã an toàn.

