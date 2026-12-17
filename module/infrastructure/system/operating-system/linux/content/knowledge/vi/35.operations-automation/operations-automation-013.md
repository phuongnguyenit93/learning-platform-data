# Phân loại chênh lệch cấu hình giữa các máy Ubuntu bằng báo cáo kiểm kê của Landscape và xác định máy cần kiểm tra lại

## Mục tiêu và phạm vi

Bài học thuộc phần **Tự động hóa vận hành** của module Linux, sử dụng Ubuntu làm môi trường thực hành. Sau bài này, người học có thể:

- Gom các máy có cùng mục đích vận hành để so sánh với cấu hình chuẩn đã được duyệt.
- Phân biệt sai lệch thật, ngoại lệ hợp lệ, thay đổi đang triển khai và dữ liệu chưa đáng tin.
- Tạo danh sách máy cần kiểm tra lại, kèm bằng chứng và điều kiện kết thúc.
- Thiết kế bước phân loại chỉ đọc, không tự động biến một báo cáo khác biệt thành lệnh sửa hệ thống.

Giả định tổ chức đã có Landscape Server hoặc Landscape SaaS, các máy đã đăng ký và người thực hiện có quyền xem đúng nhóm máy. Bài này không hướng dẫn cài Landscape, nâng cấp Ubuntu, sửa Netplan, thay đổi nhân hay triển khai gói hàng loạt.

## 1. Báo cáo kiểm kê chứng minh được điều gì?

Landscape thu thập trạng thái gói từ Client và lưu ở Server. `package-reporter` chạy định kỳ, phát hiện thay đổi rồi báo về. Vì vậy, kết quả truy vấn là trạng thái Server đã nhận, không phải phép đọc trực tiếp đồng thời trên mọi máy. Xem [cơ chế package reporting của Canonical](https://ubuntu.com/landscape/docs/explanation/features/package-reporting/).

Để kết luận một máy lệch chuẩn, cần tách ba lớp:

| Lớp bằng chứng | Câu hỏi cần trả lời |
| --- | --- |
| Trạng thái quan sát | Landscape đang ghi nhận máy và gói nào, ở phiên bản nào? |
| Cấu hình mong muốn | Với vai trò và vòng triển khai này, máy phải có trạng thái gì? |
| Độ tin cậy | Quan sát có đủ mới, đủ đầy và đúng máy để đem so sánh không? |

Báo cáo nhiều máy giống nhau không tự tạo thành cấu hình chuẩn. Nếu tất cả được triển khai từ cùng một ảnh sai, số đông vẫn có thể sai.

### Giới hạn quan trọng

- Cùng phiên bản gói không chứng minh nội dung tệp cấu hình, quyền tệp hoặc trạng thái dịch vụ giống nhau.
- Có gói nhân mới được cài không đủ chứng minh máy đang chạy nhân đó.
- Có thông tin địa chỉ mạng không đủ chứng minh các tệp Netplan hoặc tuyến mạng hiện tại đúng chuẩn.
- Kiểm kê gói Debian không thay thế kiểm kê Snap. Khi phạm vi có Snap, phải định nghĩa riêng tên snap, kênh theo dõi và revision cần đối chiếu.
- Không có bản ghi không đồng nghĩa với giá trị bằng không hay gói chắc chắn chưa cài.

Các giới hạn này quyết định cách đặt tên kết quả: “khớp các thuộc tính đã kiểm kê” chính xác hơn “máy hoàn toàn đúng cấu hình”.

## 2. Chốt phạm vi và chuẩn so sánh trước khi lấy chênh lệch

### 2.1. Chọn nhóm có thể so sánh

Nên xác định nhóm theo vai trò dịch vụ, môi trường, phiên bản Ubuntu, kiến trúc và vòng triển khai. Máy chủ web production không mặc nhiên phải giống máy trạm quản trị. Nhân dùng cho môi trường cloud cũng không nên bị ép giống nhân của máy vật lý chỉ vì cùng bản Ubuntu.

Ghi rõ:

1. Danh sách máy dự kiến thuộc phạm vi và người sở hữu.
2. Thuộc tính dùng để chọn máy trong Landscape, chẳng hạn tag vận hành.
3. Phiên bản chuẩn, thời điểm có hiệu lực và nơi phê duyệt.
4. Ngoại lệ có thời hạn, máy áp dụng và người chịu trách nhiệm.
5. Ngưỡng dữ liệu cũ và thời hạn chờ sau thay đổi.

Đối chiếu tag với danh sách máy dự kiến. Một máy bị bỏ nhầm tag có thể biến mất khỏi truy vấn dù vẫn cần được kiểm kê. Tương tự, nếu mục tiêu là phát hiện máy sai phiên bản Ubuntu thì không lọc bỏ chúng ngay bằng điều kiện “chỉ lấy Ubuntu đúng phiên bản”.

### 2.2. Chuẩn phải chứa tiêu chí, không chỉ tên một máy mẫu

Một chuẩn tối thiểu có thể gồm:

| Thành phần | Nội dung cần định nghĩa |
| --- | --- |
| Đối tượng áp dụng | Vai trò, môi trường, kiến trúc, nhánh Ubuntu |
| Thuộc tính kiểm tra | Các gói bắt buộc, phiên bản hoặc tập phiên bản được phép |
| Quy tắc chuyển tiếp | Cửa sổ triển khai, vòng canary, điều kiện chấp nhận tạm thời |
| Ngoại lệ | Mã phê duyệt, máy cụ thể, giá trị được phép, thời điểm hết hạn |
| Giới hạn bằng chứng | Những thuộc tính chưa được kiểm tra trong đợt này |

Không tự đặt phiên bản của máy mới nhất làm chuẩn. Phiên bản cao hơn có thể là thử nghiệm chưa được duyệt; phiên bản thấp hơn cũng chưa đủ để khẳng định có lỗ hổng bảo mật nếu chưa đối chiếu thông tin bảo mật tương ứng.

## 3. Thu thập kiểm kê theo cách chỉ đọc

### 3.1. Quan sát trên cổng web

Trên giao diện hiện đại, mở **Instances**, chọn máy rồi xem **Info**. Trang này có trạng thái, lần ping gần nhất và access group. Xem [hướng dẫn quản lý instance](https://ubuntu.com/landscape/docs/how-to-guides/web-portal/manage-instances/).

Trong **Packages**, xem tên, trạng thái và phiên bản gói; nếu phạm vi có Snap thì xem phần quản lý Snap tương ứng. Tên và bố cục giao diện có thể khác ở bản Landscape cũ. Xem [hướng dẫn xem gói và snaps](https://ubuntu.com/landscape/docs/how-to-guides/web-portal/manage-packages-and-snaps/).

Ở bước kiểm kê, không chọn các hành động cài, gỡ, nâng cấp, giữ phiên bản, chạy script hoặc khởi động lại. Quyền xem kiểm kê không phải là yêu cầu thay đổi cấu hình.

### 3.2. Đọc qua API để lập báo cáo lặp lại được

Có thể dùng Legacy API khi triển khai đang hỗ trợ API này. Tài liệu `GetComputers` nêu các bộ lọc như tag, distribution, ID và access group; phản hồi minh họa có `id`, `hostname`, `distribution`, `last_ping_time`, `last_exchange_time` và `reboot_required_flag`. Phương thức có `limit` và `offset`. Xem [Computers API](https://ubuntu.com/landscape/docs/reference/api/legacy-api-endpoints/computers/#getcomputers).

Trên máy quản trị đã cài và cấu hình `landscape-api`, các lệnh sau chỉ xem trợ giúp:

```bash
landscape-api help get-computers
landscape-api help get-packages
```

Client dùng tên phương thức chữ thường, nối bằng dấu gạch ngang; `--json` yêu cầu đầu ra JSON. Phải dùng cú pháp đối số được trợ giúp của phiên bản đang cài xác nhận. Không chép khóa bí mật vào lệnh mẫu, lịch sử shell hoặc báo cáo. Xem [hướng dẫn CLI chính thức](https://ubuntu.com/landscape/docs/how-to-guides/api/use-the-legacy-api-command-line-client/).

Luồng truy vấn dưới đây là **mô tả tham số**, không phải lệnh shell hay một URL có thể gọi trực tiếp:

```text
GetComputers:
  query = tag:prod-web
  limit = kích thước trang đã chọn
  offset = vị trí trang

GetPackages:
  query = tag:prod-web
  names.1 = company-agent
  installed = true
  limit = kích thước trang đã chọn
  offset = vị trí trang
```

`company-agent` là tên gói giả định của bài thực hành. Trong công việc thực tế, thay bằng gói đã được tổ chức xác định.

`GetPackages` trả về các bản ghi gói có danh sách ID máy theo trạng thái, ví dụ `computers.installed`. Cần nối các ID này với danh sách máy, không chỉ nối bằng hostname. `installed=false` chỉ tìm trong những gói khả dụng nhưng chưa cài đã được báo cáo, không phải phép lấy phần bù cho mọi tên gói tùy ý. Xem [Packages API](https://ubuntu.com/landscape/docs/reference/api/legacy-api-endpoints/packages/#getpackages).

### 3.3. Điều kiện để dữ liệu không bị hiểu sai

Trước khi so sánh:

- Đọc hết các trang kết quả. Một trang đạt giới hạn chưa chứng minh đã lấy hết dữ liệu.
- Giữ nguyên danh sách máy dự kiến làm phía gốc khi nối dữ liệu gói. Máy không có bản ghi gói vẫn phải xuất hiện với trạng thái “chưa đủ bằng chứng”.
- Giữ nguyên phiên bản đầy đủ, gồm phần epoch hoặc hậu tố phân phối nếu có. Không cắt hậu tố để làm các phiên bản trông giống nhau.
- Không trộn dữ liệu khác kiến trúc mà chưa có quy tắc rõ ràng. Nếu phản hồi đang dùng thiếu kiến trúc cần thiết, bổ sung bằng nguồn được phép hoặc giữ kết quả ở trạng thái chưa kết luận.
- Đặt thời gian về cùng múi giờ, ưu tiên UTC. Giá trị null, `None`, lỗi parse hoặc thời gian nằm trong tương lai phải được đánh dấu.
- Ghi thời điểm bắt đầu và kết thúc lấy dữ liệu. Hai truy vấn kế tiếp nhau không tạo ra một ảnh chụp nguyên tử.
- Nếu có thay đổi diễn ra giữa lúc lấy danh sách máy và gói, thu lại phần bị ảnh hưởng hoặc ghi rõ giới hạn.

Báo cáo lưu trên máy quản trị cũng là dữ liệu vận hành. Chỉ giữ các trường cần thiết, bảo vệ tệp đầu ra và không đưa địa chỉ nội bộ, thông tin phần cứng hoặc danh sách phần mềm ra nơi công khai.

## 4. Độ mới của dữ liệu là một tiêu chí riêng

Không gộp những mốc sau thành một:

| Mốc | Cách dùng |
| --- | --- |
| Thời điểm xuất báo cáo | Cho biết khi nào người quản trị đọc dữ liệu từ Server |
| `last_ping_time` | Bằng chứng máy đã liên lạc bằng cơ chế ping ở mốc được ghi nhận |
| `last_exchange_time` | Bằng chứng có trao đổi dữ liệu ở mốc được ghi nhận |
| Bằng chứng kiểm kê gói đã cập nhật | Xác nhận riêng rằng trạng thái gói cần xét đã được thu nhận sau thay đổi liên quan |

Ping mới không bảo đảm kiểm kê gói đã mới. Trao đổi dữ liệu mới cũng không tự chứng minh mọi phần của inventory đều đã cập nhật.

Có thể bổ sung một nhãn nội bộ như `inventory_quality` với các giá trị `usable`, `stale`, `incomplete`. **Đây là trường của báo cáo do đội vận hành xây dựng, không phải tên trường Landscape mặc định.** Cơ sở gán nhãn phải được lưu cùng báo cáo.

Một quy trình có thể chấp nhận dữ liệu khi kết nối còn mới, không có lỗi báo cáo liên quan và có bằng chứng kiểm kê gói đã hoàn tất theo quy trình nội bộ. Nếu không xác nhận được phần cuối, giữ “chưa rõ độ mới gói”, dù máy vẫn online.

Nếu cần tìm nhóm mất ping, Legacy Reporting API có `GetNotPingingComputers` với `since_minutes`. Đây là tín hiệu liên lạc, không phải kết luận về cấu hình. Xem [Reporting API](https://ubuntu.com/landscape/docs/reference/api/legacy-api-endpoints/reporting/#getnotpingingcomputers).

## 5. Bộ quy tắc phân loại

Nên ghi ít nhất hai thuộc tính kết quả: **nhóm chênh lệch** và **độ tin cậy dữ liệu**. Mức ưu tiên xử lý là thuộc tính thứ ba, phụ thuộc dịch vụ bị ảnh hưởng, không chỉ phụ thuộc số khác biệt.

| Nhóm kết quả | Điều kiện | Hướng xử lý |
| --- | --- | --- |
| Khớp phạm vi kiểm kê | Dữ liệu đủ tin cậy; giá trị nằm trong chuẩn | Không cần kiểm tra lại ngay cho tiêu chí đó |
| Ngoại lệ hợp lệ | Khác chuẩn chung nhưng khớp phê duyệt còn hiệu lực | Giữ bằng chứng; kiểm tra khi ngoại lệ hết hạn |
| Đang chuyển tiếp | Có thay đổi được duyệt và chưa hết cửa sổ triển khai | Theo dõi đến hạn; chưa ghi nhận đã hoàn tất |
| Nghi lệch chuẩn | Dữ liệu dùng được; khác chuẩn; không có lý do hợp lệ | Kiểm tra lại có mục tiêu trước khi đề xuất sửa |
| Chưa đủ bằng chứng | Dữ liệu cũ, thiếu, lỗi, thiếu máy hoặc không rõ định danh | Khôi phục chất lượng kiểm kê trước khi kết luận |
| Khác nhóm chuẩn | Máy thuộc vai trò hoặc nền tảng khác | So với chuẩn riêng, không ép về nhóm đang xét |

Một máy có thể mang nhiều ghi chú. Chẳng hạn, dữ liệu cũ và ngoại lệ hết hạn đều cần được lưu; không nên để một nhãn che mất vấn đề còn lại.

Quy trình phân loại có thể biểu diễn bằng mã giả:

```text
với mỗi máy dự kiến trong phạm vi:
    tìm chuẩn áp dụng và các ngoại lệ liên quan
    nếu không xác định được máy hoặc chuẩn:
        ghi "chưa đủ bằng chứng"; tiếp tục
    nếu chất lượng dữ liệu không đạt:
        ghi "chưa đủ bằng chứng"
        giữ mọi chênh lệch quan sát được dưới dạng chưa xác nhận
        tiếp tục
    nếu giá trị khớp chuẩn:
        ghi "khớp phạm vi kiểm kê"
    nếu khác chuẩn:
        nếu có ngoại lệ đúng máy, đúng thuộc tính, đúng giá trị và còn hạn:
            ghi "ngoại lệ hợp lệ"
        nếu không, nhưng đang trong thay đổi đã duyệt còn hạn:
            ghi "đang chuyển tiếp"
        nếu không:
            ghi "nghi lệch chuẩn"
```

Mã giả chỉ sinh báo cáo. Không gắn trực tiếp nhánh “nghi lệch chuẩn” với lệnh nâng cấp, gỡ gói, sửa cấu hình mạng hoặc reboot.

## 6. Ví dụ xuyên suốt: chọn máy web cần kiểm tra lại

### 6.1. Đề bài

Toàn bộ dữ liệu sau là **giả lập phục vụ học tập**, không phải kiểm kê thật hay khuyến nghị phiên bản phần mềm.

Đợt kiểm kê kết thúc lúc **2026-11-03 09:00 UTC**. Có sáu máy dự kiến trong nhóm `prod-web`; đã xác nhận cả sáu thuộc Ubuntu 24.04, kiến trúc amd64 và cùng vai trò web.

Chuẩn nội bộ `WEB-B3` yêu cầu gói Debian `company-agent` phiên bản chính xác **2.4-1**. Bài chỉ kiểm tra tiêu chí gói này, không kết luận về nội dung tệp cấu hình hoặc chất lượng dịch vụ web.

Quy tắc của đợt kiểm kê:

- Ping không quá 15 phút và trao đổi dữ liệu không quá 60 phút là điều kiện liên lạc để dùng dữ liệu.
- Ngoài hai ngưỡng trên, phải có bằng chứng kiểm kê gói đủ mới. Các nhãn trong bảng đã được đội vận hành xác định từ hồ sơ kiểm kê và lỗi báo cáo, không suy ra chỉ từ ping.
- Các ngưỡng này là chính sách giả lập, không phải mặc định của Landscape.
- `CHG-42`: máy 103 được phép chạy canary 2.5-1 đến **10:00 UTC** cùng ngày.
- `CHG-43`: máy 106 đang triển khai từ 2.3-1 lên 2.4-1, hạn hoàn tất **09:30 UTC** cùng ngày.
- Hai thay đổi có chủ sở hữu, đúng máy và đang được duyệt. Máy 102 không có thay đổi hoặc ngoại lệ được duyệt.

Bảng đã được chuẩn hóa từ dữ liệu Landscape và hồ sơ vận hành. Cột “Chất lượng gói” là nhãn phân tích bổ sung; dấu “?” là chưa biết.

| ID | Máy | Ping gần nhất, UTC | Trao đổi gần nhất, UTC | Gói đã cài được ghi nhận | Chất lượng gói |
| --- | --- | --- | --- | --- | --- |
| 101 | web-01 | 03/11 08:58 | 03/11 08:55 | 2.4-1 | Dùng được |
| 102 | web-02 | 03/11 08:57 | 03/11 08:54 | 2.3-1 | Dùng được |
| 103 | web-03 | 03/11 08:59 | 03/11 08:56 | 2.5-1 | Dùng được |
| 104 | web-04 | 02/11 20:00 | 02/11 19:50 | 2.3-1 | Cũ, chưa xác nhận lại |
| 105 | web-05 | 03/11 08:58 | 03/11 08:55 | ? | Thiếu; có cảnh báo báo cáo gói |
| 106 | web-06 | 03/11 08:56 | 03/11 08:53 | 2.3-1 | Dùng được |

Yêu cầu: phân loại cả sáu máy, chọn máy cần kiểm tra ngay và ghi rõ những mốc phải đánh giá lại sau đó.

### 6.2. Tự đối chiếu

Trước hết tính tuổi dữ liệu so với 09:00 UTC:

- Máy 101, 102, 103, 105 và 106 đạt hai ngưỡng liên lạc.
- Máy 104 có ping cách 13 giờ và trao đổi dữ liệu cách 13 giờ 10 phút, đều vượt ngưỡng.
- Máy 105 dù liên lạc mới vẫn thiếu bằng chứng gói. Không được đổi “?” thành “chưa cài”.

Kết quả:

| ID | Phân loại | Lý do | Bước tiếp theo |
| --- | --- | --- | --- |
| 101 | Khớp phạm vi kiểm kê | 2.4-1 đúng WEB-B3, dữ liệu dùng được | Không cần kiểm tra ngay cho gói này |
| 102 | Nghi lệch chuẩn | 2.3-1 khác chuẩn, không có phê duyệt giải thích | Xác nhận gói tại máy và lịch sử thay đổi |
| 103 | Ngoại lệ hợp lệ | 2.5-1 khớp CHG-42 còn hạn | Đánh giá lại lúc 10:00 theo kết quả canary được duyệt |
| 104 | Chưa đủ bằng chứng | Quan sát 2.3-1 đã cũ | Kiểm tra liên lạc và lấy kiểm kê mới |
| 105 | Chưa đủ bằng chứng | Báo cáo gói thiếu dù máy còn ping | Kiểm tra lỗi báo cáo, chưa kết luận thiếu gói |
| 106 | Đang chuyển tiếp | 2.3-1 còn nằm trong cửa sổ CHG-43 | Kiểm tra lại lúc 09:30, chưa đánh dấu hoàn tất |

**Danh sách cần kiểm tra ngay: 102, 104, 105.** Ba máy cần ba hướng điều tra khác nhau:

- **102:** xác nhận khác biệt cấu hình.
- **104:** xác nhận lại trạng thái do dữ liệu cũ.
- **105:** khôi phục khả năng quan sát gói.

**Danh sách có hạn đánh giá lại: 106 lúc 09:30 và 103 lúc 10:00 UTC.** Khi tới hạn, phải lấy bằng chứng mới. Ngoại lệ hết hạn không tự tạo quyền hạ cấp; thay đổi quá hạn cũng không tự chứng minh gói đang ở phiên bản cũ.

Kiểm tra tổng số: 1 khớp + 1 nghi lệch chuẩn + 1 ngoại lệ + 2 chưa đủ bằng chứng + 1 chuyển tiếp = **6 máy**. Không báo cáo hai máy chưa rõ dữ liệu là “đúng chuẩn” chỉ để tăng tỷ lệ hoàn thành.

### 6.3. Phiếu kiểm tra lại cho ví dụ

Phiếu của máy 102 nên giữ tối thiểu:

```text
Máy: Landscape ID 102 / web-02
Thời điểm đánh giá: 2026-11-03T09:00:00Z
Chuẩn: WEB-B3
Thuộc tính: gói Debian company-agent
Mong muốn: 2.4-1
Quan sát: 2.3-1
Chất lượng: dùng được theo bằng chứng đợt kiểm kê
Phân loại: nghi lệch chuẩn
Cần xác minh: trạng thái gói tại máy, lịch sử thay đổi liên quan
Không được tự thực hiện: nâng cấp, hạ cấp, gỡ gói hoặc reboot
Điều kiện kết thúc: có bằng chứng mới xác nhận khớp chuẩn,
hoặc có quyết định xử lý/ngoại lệ được duyệt và được ghi nhận
```

Đối với 104 và 105, điều kiện đầu tiên để tiếp tục là có kiểm kê đáng tin; không dùng cùng kết luận với 102.

## 7. Kiểm tra lại có mục tiêu và đóng vòng báo cáo

Chỉ truy cập các máy được phép quản trị. Bắt đầu bằng các nguồn sẵn có: chi tiết máy, gói, cảnh báo và lịch sử hoạt động trong Landscape. Nếu cần kiểm tra trực tiếp, dùng quy trình chẩn đoán chỉ đọc đã được tổ chức cho phép.

Thứ tự phù hợp:

1. **Xác nhận định danh:** đúng ID máy, đúng máy đang phục vụ vai trò đó; tránh kiểm tra một bản ghi cũ sau khi máy đã được tạo lại.
2. **Xác nhận quan sát:** gói, phiên bản, trạng thái cài và thời điểm lấy bằng chứng. Tách đầu ra tại máy khỏi dữ liệu Server cũ.
3. **Đối chiếu thay đổi:** phê duyệt có đúng máy, thuộc tính, giá trị và thời hạn hay không.
4. **Giải thích chênh lệch:** nêu điều đã xác nhận, điều còn chưa biết và tác động cần đánh giá.
5. **Tách bước sửa:** chỉ chuẩn bị hoặc thực hiện thay đổi theo quyền hạn và quy trình thay đổi riêng.
6. **Thu lại kiểm kê:** sau khi đã xử lý, xác minh Server nhận được trạng thái mới rồi mới đóng mục tương ứng.

Nếu máy online nhưng kiểm kê gói không cập nhật, điều tra đường báo cáo thay vì lập tức cài lại Client, xóa dữ liệu kiểm kê hoặc đăng ký lại máy. Những thao tác đó thay đổi hệ thống và có thể làm mất dấu nguyên nhân.

Nếu kết quả mới khác kết quả cũ, giữ lịch sử hai lần quan sát cùng thời điểm. Báo cáo nên cho biết chuyển trạng thái, chẳng hạn “chưa đủ bằng chứng → khớp tiêu chí gói”, thay vì xóa sạch cảnh báo cũ mà không lưu căn cứ.

## 8. Đưa vào tự động hóa vận hành an toàn

Bước phân loại định kỳ nên có đầu vào, đầu ra và điều kiện dừng rõ ràng:

- **Đầu vào:** danh sách máy dự kiến, kiểm kê đầy đủ trang, chuẩn có phiên bản và ngoại lệ còn hiệu lực.
- **Đầu ra:** ID máy, tiêu chí, giá trị mong muốn/quan sát, chất lượng dữ liệu, lý do, người xử lý và hạn kiểm tra lại.
- **Khi lỗi:** nếu API lỗi hoặc dữ liệu không parse được, báo “lần kiểm kê thất bại”; không xuất báo cáo rỗng với kết luận “không có sai lệch”.
- **Khi số máy giảm bất thường:** đối chiếu phạm vi và quyền xem trước khi kết luận các máy đã bị loại khỏi vận hành.
- **Khi kết quả không đổi:** cập nhật thời điểm kiểm tra, tránh tạo lặp nhiều phiếu cho cùng ID máy và tiêu chí.
- **Khi mức độ thay đổi:** giữ dấu vết của chuẩn, ngoại lệ và bằng chứng đã dẫn đến thay đổi phân loại.

Tự động hóa tốt giúp người quản trị biết **máy nào cần xem lại và vì sao**. Nó không che giấu vùng chưa biết, và không lấy một sai khác chưa xác minh làm quyền sửa hàng loạt máy Ubuntu.

## Tóm tắt

So sánh kiểm kê cần đồng thời có **đúng nhóm máy, đúng chuẩn và dữ liệu đáng tin**. Tách sai lệch cấu hình khỏi lỗi quan sát; tách ngoại lệ khỏi triển khai đang chờ hoàn tất. Mỗi máy cần kiểm tra lại phải có lý do, bước xác minh phù hợp và điều kiện kết thúc. Phạm vi của kết luận luôn dừng ở những thuộc tính thực sự đã được kiểm tra.
