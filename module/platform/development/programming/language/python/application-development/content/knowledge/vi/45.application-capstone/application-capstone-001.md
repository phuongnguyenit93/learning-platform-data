# Chốt yêu cầu, trường hợp sử dụng và tiêu chí nghiệm thu đầu cuối cho ứng dụng quản lý công việc

> **Trọng tâm bài học:** Chốt phạm vi, quy tắc nghiệp vụ và hành trình nghiệm thu đầu cuối trước khi chọn cách triển khai ứng dụng Python. **Nguyên tắc cốt lõi:** Mỗi yêu cầu bắt buộc phải liên kết được với tiền đề, kết quả quan sát được và điều kiện thất bại; một phản hồi minh họa đúng không thay thế bằng chứng thực thi.

## Mục tiêu học tập

- Biến một mong muốn chung thành phạm vi phiên bản đầu tiên có giới hạn.
- Phân biệt yêu cầu chức năng, quy tắc nghiệp vụ, yêu cầu chất lượng và lựa chọn triển khai.
- Viết trường hợp sử dụng có tiền điều kiện, luồng chính, nhánh lỗi và hậu điều kiện.
- Liên kết từng yêu cầu bắt buộc với một kết quả quan sát được từ bên ngoài.
- Nhận ra các lỗ hổng thường bị bỏ sót: dữ liệu của người khác, cập nhật đồng thời, múi giờ, dữ liệu không lưu bền và phản hồi thành công giả.
- Đưa ra quyết định nghiệm thu dựa trên bằng chứng, không dựa vào số màn hình hay số dòng mã.

## 1. Bối cảnh và phạm vi trước khi viết ứng dụng

Một đồ án ứng dụng Python không bắt đầu bằng việc chọn framework. Nó bắt đầu bằng việc thống nhất **ai cần làm gì, quy tắc nào không được vi phạm và bằng chứng nào đủ để chấp nhận sản phẩm**. Nếu chỉ ghi “có API quản lý công việc”, hai nhóm có thể làm hai sản phẩm rất khác nhau mà đều cho rằng mình đã hoàn thành.

Bài này xây dựng một đường cơ sở yêu cầu cho ứng dụng hư cấu **Nếp Việc**, do nhóm học tập tự sở hữu. Đây là tài liệu học tập với dữ liệu tổng hợp, không phải một dịch vụ đang hoạt động. Mọi request, response, thời gian và dấu vết trong bài đều là **ví dụ tĩnh dự kiến**. Không có ứng dụng, CI, bộ kiểm thử hay dịch vụ thật nào được chạy để tạo ra chúng. Các tiêu chí hiệu năng và độ bền bên dưới là mục tiêu nghiệm thu tương lai, không phải kết quả đo.

Trong phạm vi phát triển ứng dụng Python, cùng một nghiệp vụ có thể được phục vụ qua CLI, API web hoặc tiến trình nền. Bài này chọn **API HTTP/JSON** làm giao diện công khai của phiên bản đầu. Quy tắc nghiệp vụ không phụ thuộc tên framework; chọn WSGI hay ASGI, ORM nào, máy chủ nào và đóng gói ra sao là quyết định triển khai sau khi phạm vi đã rõ. Không cần thêm tác vụ nền chỉ để làm đồ án trông phức tạp.

## 2. Tình huống và mục tiêu sản phẩm

### 2.1. Vấn đề của người dùng

An và Bình là hai tài khoản hư cấu trong nhóm học tập. Mỗi người muốn lưu danh sách việc riêng, biết việc nào đang làm, đánh dấu hoàn thành và xem lại sau khi ứng dụng khởi động lại. Họ không muốn việc cá nhân của mình xuất hiện trong kết quả của người còn lại.

Mục tiêu của phiên bản `NV-1`:

> Một người dùng đã xác thực có thể tạo, tìm lại và cập nhật vòng đời công việc của chính mình; dữ liệu đã được xác nhận thành công không mất sau lần khởi động lại bình thường, và một cập nhật cũ không được âm thầm ghi đè cập nhật mới.

Đây là mục tiêu sản phẩm. “Dùng FastAPI”, “có bảng tasks”, “đạt một tỷ lệ coverage” không tự chứng minh mục tiêu này đã đạt.

### 2.2. Người tham gia và quyền quyết định

| Vai trò trong đồ án | Trách nhiệm | Không được tự suy ra |
|---|---|---|
| Đại diện người dùng | Chốt các hành vi và ví dụ mong đợi | Không mặc nhiên có quyền đọc công việc của mọi người |
| Người phát triển | Đề xuất cách thực hiện và nêu chi phí thay đổi | Không tự thêm chia sẻ, gửi email hoặc đồng bộ bên ngoài |
| Người nghiệm thu | Đối chiếu yêu cầu với bằng chứng | Không sửa tiêu chí sau khi nhìn kết quả để biến FAIL thành PASS |
| Người vận hành bản học tập | Xác nhận điều kiện chạy, dữ liệu giả và cấu hình | Không dùng tài khoản, token hoặc dữ liệu cá nhân thật cho ví dụ |

Một người có thể kiêm nhiều vai trò. Tuy nhiên, hồ sơ vẫn cần ghi rõ ai chấp thuận phạm vi và phiên bản tài liệu nào đang được dùng.

### 2.3. Phạm vi được chốt

**Bắt buộc có trong NV-1:**

- Nhận diện người gọi thông qua cơ chế xác thực đã được cấu hình cho bản triển khai.
- Tạo, xem chi tiết, liệt kê và sửa công việc của người đó.
- Lọc danh sách theo trạng thái và phân trang có thứ tự ổn định khi dữ liệu không đổi.
- Chuyển trạng thái theo bảng quy tắc, chống mất cập nhật và lưu dữ liệu bền.
- Phản hồi lỗi có mã ổn định, có dấu vết tối thiểu để đối chiếu một yêu cầu.

**Không thuộc NV-1:** đăng ký tài khoản, quên mật khẩu, giao diện trình duyệt, CLI công khai, xóa công việc, nhóm dùng chung, giao việc cho người khác, tệp đính kèm, tìm kiếm toàn văn, lịch lặp, email nhắc hạn, thanh toán, đồng bộ lịch và triển khai nhiều vùng. Những mục này không phải điều kiện ẩn của nghiệm thu.

Hai danh tính kiểm thử được cấp sẵn trong môi trường cô lập. Việc không xây màn hình đăng nhập **không** cho phép bỏ kiểm tra token hoặc tin `owner_id` từ request. Cơ chế phát hành/thu hồi token thật cần một quyết định riêng trước khi phát hành ra ngoài môi trường học tập.

## 3. Từ mong muốn đến yêu cầu kiểm chứng được

Dùng bốn tầng để tránh lẫn lộn:

| Tầng | Ví dụ trong Nếp Việc | Câu hỏi kiểm tra |
|---|---|---|
| Nhu cầu | An không muốn quên việc đang làm | Giá trị đối với ai? |
| Yêu cầu chức năng | An có thể lọc công việc của mình theo `state` | Hệ thống phải làm gì? |
| Quy tắc nghiệp vụ | Chỉ chủ sở hữu được đọc và sửa công việc | Điều kiện nào luôn đúng? |
| Ràng buộc chất lượng | Với hồ sơ tải xác định, p95 thời gian phản hồi không quá ngưỡng đã chốt | Đo bằng gì, ở đâu? |

“Danh sách phải nhanh và dễ dùng” chưa đủ. Một cách viết rõ hơn là: “Trên hồ sơ tải Q-01, p95 của `GET /tasks` không quá 500 ms, đo từ client trong mạng thử nghiệm, không loại bỏ các lần phản hồi chậm”. Con số này là **ngưỡng do đồ án tự chọn**, không phải đặc tính được Python hay framework bảo đảm.

Mỗi yêu cầu nên có: mã định danh, nội dung một nghĩa, lý do, độ ưu tiên, tiêu chí chấp nhận và giả định liên quan. Không gộp năm ý có thể thất bại độc lập vào một câu “quản lý công việc đầy đủ”.

Trong bài, `MUST` nghĩa là bắt buộc để chấp nhận NV-1; `LATER` là ngoài phiên bản này. Không có yêu cầu MUST nào được bù bằng một tính năng LATER làm tốt hơn.

Sơ đồ dưới mô tả việc chốt **hồ sơ yêu cầu**, không phải các bước đã thực thi trên ứng dụng:

```mermaid
flowchart TD
    A["Nhu cầu và tác nhân"] --> B["Phạm vi NV-1 và phần ngoài phạm vi"]
    B --> C["Quy tắc dữ liệu và bất biến BR"]
    C --> D["Use case với luồng chính và ngoại lệ"]
    D --> E["Tiêu chí Given–When–Then và fixture"]
    E --> F["Ma trận yêu cầu và bằng chứng cần có"]
    F --> G{"Mỗi MUST đã có kết quả kiểm chứng được?"}
    G -->|Chưa| C
    G -->|Có| H["Chốt đường cơ sở để triển khai sau"]
    H --> I["Ca thực thi vẫn NOT_RUN cho đến khi được quan sát"]
```

Vòng quay lại buộc nhóm sửa quy tắc hoặc tiền đề còn thiếu, thay vì điền PASS để khép hồ sơ. Chốt đặc tả và chấp nhận ứng dụng là hai quyết định khác nhau.

## 4. Từ điển dữ liệu và quy tắc nghiệp vụ

### 4.1. Một công việc có những gì?

| Trường | Ý nghĩa và quy ước hợp đồng |
|---|---|
| `id` | Chuỗi định danh bất biến do máy chủ cấp; client coi là giá trị mờ, không đoán quy luật |
| `owner_id` | Danh tính chủ sở hữu lấy từ ngữ cảnh xác thực; không nhận từ body tạo/sửa |
| `title` | Chuỗi bắt buộc; bỏ khoảng trắng ở hai đầu, sau đó dài từ 1 đến 120 Unicode code point |
| `state` | Một trong `todo`, `in_progress`, `done`; khi tạo luôn là `todo` |
| `due_at` | Thời điểm hạn chót có offset hoặc `Z`, hoặc `null`; phản hồi chuẩn hóa UTC |
| `created_at` | Thời điểm tạo do máy chủ ghi, bất biến |
| `updated_at` | Thời điểm cập nhật thành công gần nhất do máy chủ ghi |
| `completed_at` | `null` nếu chưa hoàn thành; thời điểm chuyển sang `done` nếu đã hoàn thành |
| `version` | Số nguyên bắt đầu từ 1, tăng đúng 1 sau mỗi cập nhật thành công |
| `overdue` | Giá trị suy ra khi đọc, không phải trường client được ghi |

Độ dài `title` ở đây tính theo Unicode code point, không tính byte UTF-8 và không hứa tính theo số ký tự nhìn thấy trên màn hình. Không tự gộp khoảng trắng bên trong tiêu đề. Nhận `title` là số, `null`, chuỗi trống hoặc chuỗi chỉ có khoảng trắng đều không hợp lệ. Trường chưa biết và trường do máy chủ quản lý trong body phải bị từ chối, tránh client tưởng dữ liệu đã được áp dụng trong khi máy chủ lặng lẽ bỏ qua.

Quy ước thời gian của NV-1 là chuỗi dạng `YYYY-MM-DDTHH:MM:SSZ` hoặc cùng dạng với offset `±HH:MM`; không hỗ trợ giây nhuận hay phần thập phân trong phiên bản này. Máy chủ trả UTC với hậu tố `Z`. Ví dụ `2030-06-01T16:30:00+07:00` và `2030-06-01T09:30:00Z` chỉ cùng một thời điểm. Chuỗi `2030-06-01T16:30:00` thiếu offset bị từ chối, không tự đoán múi giờ của máy chạy.

Python phân biệt `datetime` có thông tin múi giờ và không có thông tin múi giờ; loại không có thông tin đó không tự xác định được một thời điểm duy nhất. Vì vậy, quy tắc đầu vào có offset cần được chốt ngay từ yêu cầu, không để mỗi lớp tự diễn giải. Xem [tài liệu Python về aware và naive datetime](https://docs.python.org/3.13/library/datetime.html#aware-and-naive-objects).

### 4.2. Các bất biến cần bảo vệ

- **BR-01, sở hữu:** một công việc thuộc đúng một người; không đổi chủ trong NV-1.
- **BR-02, vòng đời:** mọi công việc mới bắt đầu ở `todo`; chỉ các chuyển trạng thái bên dưới được phép.
- **BR-03, hạn chót:** cho phép hạn trong quá khứ vì người dùng có thể nhập lại việc cũ. `due_at = null` nghĩa là chưa đặt hạn.
- **BR-04, quá hạn:** tại thời điểm đọc `now`, `overdue` đúng khi và chỉ khi `due_at != null`, `due_at < now` và `state != done`. Đúng bằng hạn chưa phải quá hạn.
- **BR-05, toàn vẹn cập nhật:** toàn bộ thay đổi trong một PATCH cùng thành công hoặc cùng không có tác dụng; không lưu riêng tiêu đề rồi mới phát hiện trạng thái sai.
- **BR-06, cạnh tranh:** PATCH phải mang `expected_version` bằng phiên bản hiện tại. Nếu không khớp, từ chối toàn bộ, không ghi đè.
- **BR-07, thành công:** chỉ phản hồi thành công cho thao tác ghi sau khi giao dịch lưu trữ đã được xác nhận. Nếu phản hồi thất lạc sau khi lưu, client chưa thể kết luận thao tác chưa xảy ra.

| Trạng thái hiện tại | Trạng thái đích được phép | Quy tắc `completed_at` |
|---|---|---|
| `todo` | `in_progress` | Vẫn `null` |
| `in_progress` | `todo`, `done` | Sang `todo`: `null`; sang `done`: giờ máy chủ của lần cập nhật |
| `done` | `in_progress` | Xóa thành `null`, nghĩa là mở lại việc |

Không cho `todo → done` hoặc `done → todo` trực tiếp trong NV-1. Đây là lựa chọn sản phẩm để minh họa quy tắc, không phải quy luật phổ quát của ứng dụng quản lý công việc. Người dùng vẫn được sửa tiêu đề/hạn khi đang `done`; việc đó giữ nguyên `completed_at`. Gửi lại chính `state` hiện tại không phải một lần chuyển trạng thái. Nếu PATCH không làm thay đổi bất kỳ giá trị nào sau chuẩn hóa, trả `422` với mã `NO_CHANGE`, không tăng phiên bản.

## 5. Danh mục yêu cầu phiên bản NV-1

### 5.1. Yêu cầu chức năng

| Mã | Ưu tiên | Phát biểu yêu cầu | Dấu hiệu chấp nhận chính |
|---|---|---|---|
| FR-01 | MUST | Mọi endpoint công việc phải xác thực người gọi và cô lập theo chủ sở hữu | Thiếu/sai/hết hạn thông tin xác thực trả 401; An không đọc/sửa được việc của Bình |
| FR-02 | MUST | Tạo công việc hợp lệ với tiêu đề và hạn tùy chọn | Trả 201, có định danh, `state=todo`, `version=1`; đọc lại thấy dữ liệu đã chuẩn hóa |
| FR-03 | MUST | Liệt kê công việc của mình, lọc một trạng thái và phân trang | `total` tính sau lọc và trước phân trang; không có việc của người khác |
| FR-04 | MUST | Đọc chi tiết công việc của mình | Trả đúng một biểu diễn hiện tại; ID không tồn tại hoặc không thuộc mình cùng trả 404 |
| FR-05 | MUST | Sửa tiêu đề và hạn, kể cả xóa hạn bằng `null` | Thiếu trường trong PATCH nghĩa là giữ nguyên; dữ liệu sai không đổi bất kỳ trường nào |
| FR-06 | MUST | Chuyển trạng thái đúng BR-02 | Cập nhật đúng trạng thái và `completed_at`; chuyển sai bị từ chối |
| FR-07 | MUST | Phát hiện phiên bản cũ khi sửa | Hai client cùng đọc một phiên bản không thể cùng ghi thành công dựa trên phiên bản đó |
| FR-08 | MUST | Lưu bền và cập nhật nguyên tử | Sau phản hồi thành công và khởi động lại bình thường vẫn đọc được dữ liệu; lỗi ghi không tạo trạng thái nửa vời |
| FR-09 | MUST | Trả lỗi có thể đối chiếu | Có HTTP status phù hợp, mã lỗi ổn định và `request_id`, không lộ stack trace hay token |

### 5.2. Yêu cầu chất lượng và điều kiện đo

| Mã | Cam kết được chốt | Cách xác định đạt trong vòng nghiệm thu tương lai |
|---|---|---|
| Q-01 | Danh sách có thời gian phản hồi hữu hạn ở quy mô bản học tập | Hồ sơ tải cố định bên dưới: p95 ≤ 500 ms; không có 5xx hay timeout |
| Q-02 | Không đưa bí mật/nội dung công việc vào log nghiệp vụ thông thường | Đối chiếu các ca bắt buộc: 0 token, 0 body request, 0 tiêu đề xuất hiện trong log tương ứng |
| Q-03 | Kết quả có thể tái lập | Mỗi ca có fixture riêng, giờ giả lập, phiên bản đặc tả và định danh bản ứng dụng; không phụ thuộc trạng thái từ ca trước |
| Q-04 | Có thể bàn giao và phục hồi lần chạy bình thường | Gói phát hành có danh mục phụ thuộc đã chốt, cấu hình mẫu không chứa bí mật và hướng dẫn khởi động/dừng; bản ghi đã commit còn sau restart |

**Hồ sơ tải dự kiến cho Q-01:** máy thử dành riêng 2 vCPU, RAM 4 GiB, một bản dịch vụ và một kho dữ liệu cục bộ trên SSD; 10 tài khoản giả, mỗi tài khoản 1.000 công việc, tổng 10.000 bản ghi. Client trong cùng mạng thử nghiệm nhưng ngoài tiến trình dịch vụ. Trước phép đo có 100 request làm nóng không tính điểm. Sau đó gửi 1.000 request đọc danh sách, tối đa 10 request đang xử lý đồng thời, mỗi request `limit=20`, một nửa có lọc trạng thái; timeout mỗi request là 2 giây. Không có thao tác ghi trong hồ sơ này.

Đo từ lúc client bắt đầu gửi đến lúc nhận đủ response. p95 dùng thứ hạng gần nhất: sắp xếp 1.000 khoảng thời gian, lấy phần tử thứ 950. Request lỗi hoặc timeout làm hồ sơ FAIL, không được loại khỏi báo cáo để làm đẹp p95. Phải ghi cấu hình kho dữ liệu, phiên bản Python, bản phát hành, tài nguyên và tập truy vấn để so sánh đúng điều kiện. Ngưỡng trên không suy rộng thành cam kết chịu tải Internet hay độ sẵn sàng 24/7.

Q-02 không thay cho một cuộc đánh giá bảo mật đầy đủ. Q-04 chỉ xét restart bình thường với dữ liệu đã commit; mất ổ đĩa, khôi phục thảm họa và backup đa vùng chưa được chứng minh bởi tiêu chí này.

## 6. Hợp đồng quan sát được từ bên ngoài

Chốt hợp đồng đủ rõ để người viết và người nghiệm thu không đoán khác nhau. Không cần quyết định cấu trúc lớp hoặc schema cơ sở dữ liệu ở bước này.

| Thao tác | Dữ liệu vào chính | Thành công | Nhánh quan trọng |
|---|---|---|---|
| `POST /tasks` | `title`, `due_at` tùy chọn | 201, biểu diễn công việc; `Location` chỉ đến tài nguyên mới | Tiêu đề/hạn/trường lạ sai: 422 |
| `GET /tasks/{id}` | ID từ response hoặc fixture | 200, biểu diễn công việc | Không tìm thấy hoặc khác chủ: 404 |
| `GET /tasks` | `state` tùy chọn, `limit`, `offset` | 200, `{items, total, limit, offset}` | Tham số không hợp lệ: 422 |
| `PATCH /tasks/{id}` | `expected_version` và ít nhất một trường trong `title`, `due_at`, `state` | 200, biểu diễn mới với phiên bản tăng 1 | Sai dữ liệu: 422; xung đột phiên bản/chuyển trạng thái: 409 |

`limit` mặc định 20, là số nguyên 1–50; `offset` mặc định 0, là số nguyên không âm. `state` nếu có phải là đúng một giá trị trong bộ trạng thái. NV-1 chỉ nhận một giá trị cho mỗi tham số; tham số lạ hoặc lặp bị từ chối 422. Danh sách sắp xếp tăng dần theo `created_at`, sau đó theo `id` theo thứ tự từ điển làm khóa phụ. Trang ngoài cuối danh sách trả `items=[]` cùng `total` đúng. Không hứa một ảnh chụp bất biến qua nhiều trang khi có ghi đồng thời; các ca phân trang dùng tập dữ liệu không thay đổi.

Body tạo/sửa là JSON object; JSON sai cú pháp trả 400, media type không được hỗ trợ trả 415. Khi danh tính không hợp lệ, trả 401 trước khi tiết lộ nội dung tài nguyên. Với người đã xác thực, kiểm tra quyền sở hữu trước lỗi ngữ nghĩa body/phiên bản của một tài nguyên cụ thể; không cho An suy ra phiên bản hay trạng thái của việc thuộc Bình. Các ca trong bài không cố tình kết hợp lỗi cú pháp JSON với lỗi quyền truy cập.

PATCH hợp lệ phải có `expected_version` là số nguyên dương, không chấp nhận boolean làm số phiên bản. Các trường được bỏ qua giữ nguyên; `due_at: null` có nghĩa bỏ hạn, còn `title: null` không hợp lệ. Sau xác thực và kiểm tra tài nguyên, thứ tự quyết định là: kiểm tra cấu trúc/kiểu/miền giá trị, kiểm tra phiên bản, kiểm tra chuyển trạng thái và thay đổi thực sự, rồi ghi nguyên tử. Vì thế, một body có tiêu đề rỗng và phiên bản cũ cho kết quả 422; một body hợp lệ nhưng phiên bản cũ cho kết quả 409.

Mã lỗi của hợp đồng:

| HTTP status | `error.code` | Ý nghĩa trong NV-1 |
|---|---|---|
| 400 | `MALFORMED_JSON` | Không đọc được cú pháp JSON |
| 401 | `AUTH_REQUIRED` | Thiếu hoặc không có thông tin xác thực hợp lệ; kèm `WWW-Authenticate: Bearer` |
| 404 | `TASK_NOT_FOUND` | Không có tài nguyên mà người gọi được phép thấy |
| 409 | `VERSION_CONFLICT` | Phiên bản mong đợi không còn hiện hành |
| 409 | `INVALID_TRANSITION` | Chuyển trạng thái không được phép |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Body không theo media type được hỗ trợ |
| 422 | `VALIDATION_ERROR` hoặc `NO_CHANGE` | Cú pháp đọc được nhưng dữ liệu/ngữ nghĩa đầu vào không hợp lệ |
| 503 | `STORAGE_UNAVAILABLE` | Không thể xác nhận thao tác vì kho lưu trữ tạm thời không phục vụ được |

Các lựa chọn 401, 404, 409 và 422 dựa trên ý nghĩa trong [RFC 9110, phần mã trạng thái](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5). RFC cũng cho phép dùng 404 để không tiết lộ tài nguyên bị cấm. **Tên mã lỗi, thứ tự kiểm tra và ánh xạ cụ thể ở trên là quyết định của Nếp Việc**, không phải mặc định bắt buộc của mọi framework Python. 503 không có nghĩa “chắc chắn chưa lưu” nếu mất xác nhận tại thời điểm commit; NV-1 không hứa tạo đúng một lần khi client tự gửi lại POST.

Ví dụ lỗi tĩnh:

```json
{
  "error": {
    "code": "VERSION_CONFLICT",
    "message": "Công việc đã thay đổi. Hãy đọc lại trước khi cập nhật."
  },
  "request_id": "req-demo-conflict-01"
}
```

Client dựa vào `error.code`, không phân tích câu tiếng Việt trong `message`. Mỗi request có một `request_id` do máy chủ cấp hoặc chuẩn hóa theo chính sách đã chốt, trả trong header `X-Request-ID`; response lỗi lặp lại mã đó trong body. Log tối thiểu có mã này, route mẫu, HTTP status và thời lượng; không ghi token, tiêu đề hoặc body. Ví dụ `req-demo-*` chỉ là nhãn tổng hợp, không phải dấu vết vận hành thực.

## 7. Viết trường hợp sử dụng thay vì chỉ liệt kê endpoint

Một endpoint là điểm gọi kỹ thuật. Một trường hợp sử dụng mô tả mục tiêu của tác nhân và toàn bộ kết quả, có thể đi qua nhiều request.

### UC-01 — Ghi nhận một việc mới

- **Tác nhân:** người dùng đã xác thực.
- **Mục tiêu:** lưu một việc để tìm lại sau này.
- **Tiền điều kiện:** tài khoản đang được chấp nhận; kho dữ liệu sẵn sàng.
- **Kích hoạt:** người dùng gửi tiêu đề và hạn tùy chọn.
- **Luồng chính:** xác định chủ sở hữu → chuẩn hóa/kiểm tra dữ liệu → tạo việc `todo` → lưu thành công → trả 201 và định danh → người dùng đọc lại qua định danh đó.
- **Hậu điều kiện thành công:** thêm đúng một việc thuộc người gọi; phiên bản 1; dữ liệu đọc lại trùng dữ liệu đã chuẩn hóa.
- **Nhánh thay thế:** không đặt hạn thì lưu `null`; hạn trong quá khứ vẫn hợp lệ.
- **Nhánh lỗi:** thiếu xác thực 401; tiêu đề không hợp lệ 422; lỗi lưu trước commit đã biết thì không thêm việc và trả lỗi phù hợp.
- **Không cam kết:** POST được gửi lại sau khi mất response sẽ tự chống trùng. Client phải xử lý trạng thái chưa chắc chắn, không tự giả định thất bại.

### UC-02 — Xem danh sách của mình

- **Tiền điều kiện:** người dùng có hoặc chưa có công việc.
- **Luồng chính:** xác thực → lọc theo chủ → lọc trạng thái nếu có → tính `total` → sắp xếp → lấy trang → trả danh sách và `overdue` tại thời điểm đọc.
- **Hậu điều kiện:** chỉ có việc của người gọi; không có tác dụng ghi.
- **Nhánh rỗng:** không khớp bộ lọc thì 200 với `items=[]`, `total=0`.
- **Nhánh trang vượt cuối:** `items=[]` nhưng `total` có thể lớn hơn 0.
- **Nhánh lỗi:** `limit=0`, `state=finished` hoặc `offset=-1` trả 422, không tự đổi sang giá trị mặc định.

### UC-03 — Đưa việc qua vòng đời và mở lại

- **Tiền điều kiện:** người dùng vừa đọc được công việc cùng `version` hiện tại.
- **Luồng chính:** gửi PATCH với phiên bản vừa đọc → kiểm tra quyền → kiểm tra đầu vào và phiên bản → áp dụng chuyển trạng thái hợp lệ trong một giao dịch → trả phiên bản mới.
- **Hậu điều kiện:** trạng thái, phiên bản, `updated_at` và `completed_at` phù hợp với cùng một lần cập nhật.
- **Nhánh mở lại:** `done → in_progress` xóa `completed_at`; hạn cũ giữ nguyên, nên việc có thể trở lại trạng thái quá hạn.
- **Nhánh lỗi:** chuyển bị cấm trả 409 và giữ nguyên toàn bộ bản ghi; không thay đổi tiêu đề đi kèm trong cùng PATCH.

### UC-04 — Giải quyết hai phiên chỉnh sửa

- **Tiền điều kiện:** hai client cùng đọc phiên bản 2 của một việc thuộc cùng người dùng.
- **Luồng chính:** client thứ nhất cập nhật thành công thành phiên bản 3; client thứ hai gửi `expected_version=2` và nhận 409.
- **Hậu điều kiện:** thay đổi của client thứ nhất còn nguyên; client thứ hai phải đọc lại và để người dùng quyết định sửa tiếp.
- **Không được làm:** tự động lấy phiên bản mới rồi gửi lại nội dung cũ một cách mù quáng, vì như vậy vô hiệu hóa mục tiêu bảo vệ cập nhật.

### UC-05 — Đọc lại sau khởi động lại bình thường

- **Tiền điều kiện:** đã nhận phản hồi thành công cho thao tác ghi.
- **Luồng chính dự kiến:** dừng bình thường dịch vụ → khởi động bản phát hành đó với cùng kho dữ liệu bền → đọc lại bằng tài khoản chủ sở hữu.
- **Hậu điều kiện:** nội dung, phiên bản và dấu thời gian đã ghi không thay đổi; tài khoản khác vẫn không thấy việc đó.
- **Giới hạn:** đây không phải kịch bản mất máy, thay ổ hoặc khôi phục backup. Bài chỉ mô tả quy trình để nghiệm thu sau này, không yêu cầu thực hiện restart trong buổi soạn đặc tả.

## 8. Từ use case đến tiêu chí chấp nhận

Cấu trúc `Given–When–Then` tách tiền đề, sự kiện và kết quả. Nó giúp chỉ ra điều kiện nào phải được dựng riêng cho một ca. Tài liệu [Gherkin của Cucumber](https://cucumber.io/docs/gherkin/reference/#example) mô tả đúng ba vai trò này. Có thể dùng cách viết đó như ngôn ngữ chung mà chưa cài Cucumber hay một công cụ BDD nào.

Ví dụ đặc tả tĩnh, không phải báo cáo chạy kiểm thử:

```gherkin
Feature: Bảo vệ công việc theo chủ sở hữu
  Scenario: Người dùng không đọc được công việc của người khác
    Given An và Bình là hai danh tính khác nhau đã được cấp sẵn
    And một công việc thuộc Bình có định danh đã biết trong fixture
    When An yêu cầu đọc chi tiết công việc đó
    Then response có HTTP status 404 và error.code TASK_NOT_FOUND
    And response không chứa tiêu đề, hạn hoặc phiên bản của công việc
```

Một `Then` như “hoạt động đúng” không có giá trị đối chiếu. Một `Then` như “HTTP 200” vẫn có thể bỏ sót việc trả dữ liệu của sai người. Kết quả cần bao gồm dữ liệu trả về, tác dụng lưu trữ và những điều **không được thay đổi**.

### 8.1. Fixture dùng để đọc và tính toán bằng tay

Tất cả dữ liệu sau là tổng hợp. Hai danh tính là `u_an` và `u_binh`; nhãn `AUTH_AN`, `AUTH_BINH`, `AUTH_EXPIRED` đại diện cho thông tin xác thực trong môi trường cô lập, **không phải token thật**. Các ID dạng `a-01` là định danh cố định của fixture, không áp đặt định dạng ID khi triển khai.

Đồng hồ của các ca F được cố định tại `2030-06-01T02:00:00Z`. Tất cả thời điểm trong bảng là UTC cùng ngày 2030-06-01. Mỗi ca độc lập bắt đầu lại từ bảng, trừ ca nào ghi rõ bộ dữ liệu khác.

| ID | Chủ | Tiêu đề | State | created_at | due_at | version | completed_at |
|---|---|---|---|---|---|---:|---|
| a-01 | u_an | Soạn hướng dẫn | todo | 01:00:00Z | 01:30:00Z | 1 | null |
| a-02 | u_an | Rà soát ví dụ | in_progress | 01:10:00Z | 02:00:00Z | 2 | null |
| a-03 | u_an | Sắp xếp ghi chú | done | 01:20:00Z | 01:40:00Z | 3 | 01:50:00Z |
| a-04 | u_an | Chuẩn bị bản nháp | todo | 01:30:00Z | null | 1 | null |
| b-01 | u_binh | Viết kế hoạch riêng | todo | 01:40:00Z | 01:50:00Z | 1 | null |

Với fixture này, `updated_at` của a-02 là 01:30:00Z, a-03 là 01:50:00Z; các dòng còn lại có `updated_at=created_at`. Không có `owner_id` nào do client gửi. Không có thao tác chạy thật để dựng bảng này trong bài.

### 8.2. Bộ ca chấp nhận tối thiểu

| Mã ca | Given / When ngắn gọn | Then bắt buộc |
|---|---|---|
| AC-01 | Bộ dữ liệu mới không có việc; An tạo `"  Soạn bản nháp  "`, không đặt hạn | 201; title=`Soạn bản nháp`, state=`todo`, due_at=null, version=1; GET lại 200 và trùng dữ liệu |
| AC-02 | An tạo title chỉ có khoảng trắng, dài 121 code point hoặc là `null`, từng lần độc lập | Mỗi lần 422 `VALIDATION_ERROR`; tổng số việc không đổi |
| AC-03 | An tạo với hạn `2030-06-01T16:30:00+07:00` | Đọc lại hạn là `2030-06-01T09:30:00Z`; cùng một thời điểm |
| AC-04 | An tạo với hạn thiếu offset hoặc ngày không tồn tại | 422; không thêm bản ghi |
| AC-05 | Fixture F; An liệt kê `state=todo&limit=1&offset=0`, rồi offset=1 | Trang đầu chỉ a-01, trang sau chỉ a-04; cả hai total=2, không có b-01 |
| AC-06 | Fixture F; An đọc b-01 rồi một ID không tồn tại | Cùng 404 `TASK_NOT_FOUND`; không trả nội dung hay phiên bản; sửa b-01 cũng 404 và dữ liệu Bình không đổi |
| AC-07 | Fixture F; thiếu xác thực, sai hoặc hết hạn, từng lần gọi endpoint công việc | 401 `AUTH_REQUIRED`, có challenge Bearer, không đọc/ghi dữ liệu công việc |
| AC-08 | Fixture F; An chuyển a-01 sang in_progress với expected_version=1 | 200; version=2, state=in_progress, completed_at=null; đọc lại nhất quán |
| AC-09 | Fixture F; An vừa đổi title vừa yêu cầu a-01 từ todo sang done, expected_version=1 | 409 `INVALID_TRANSITION`; title, state, version và mọi dấu thời gian vẫn nguyên |
| AC-10 | Fixture F; hai client cùng đọc a-02 version=2 rồi lần lượt sửa hai title khác nhau | Một lần 200 version=3, lần sau 409 `VERSION_CONFLICT`; title đầu không bị ghi đè |
| AC-11 | Fixture F; An mở lại a-03 bằng state=in_progress, expected_version=3 | 200, version=4, completed_at=null; overdue=true tại đồng hồ fixture |
| AC-12 | Fixture F; An đọc toàn bộ danh sách không lọc | 4 mục đúng thứ tự a-01..a-04; overdue lần lượt true, false, false, false; total=4 |
| AC-13 | Fixture F; PATCH a-02 có title hợp lệ và due_at thiếu offset | 422; cả title, due_at, state, version, updated_at không đổi |
| AC-14 | Bộ dữ liệu của AC-01; sau ghi thành công, restart bình thường với cùng kho lưu trữ rồi đọc | Công việc còn, cùng chủ và cùng version/nội dung/dấu thời gian đã lưu |
| AC-15 | Fixture F; mô phỏng có kiểm soát lỗi kho lưu trữ trước commit khi sửa a-01 | Không trả 2xx; sau khi kho phục hồi, a-01 còn nguyên; không có cập nhật nửa vời |
| AC-16 | Fixture F; An đọc danh sách với limit=0, offset=-1 hoặc state=finished, từng ca riêng | 422, không tự sửa query; các request hợp lệ vẫn đọc được dữ liệu cũ |
| AC-17 | Fixture F; An PATCH a-01 chỉ có expected_version=1 và title bằng giá trị đang có | 422 `NO_CHANGE`; version vẫn 1, updated_at không đổi |
| AC-18 | Fixture F; An PATCH a-01 có owner_id=u_binh hoặc version do client đặt | 422 `VALIDATION_ERROR`; chủ, phiên bản và dữ liệu không đổi |
| AC-19 | Fixture F; An xóa hạn a-02 bằng due_at=null, expected_version=2, không gửi title/state | 200 version=3; due_at=null; title/state giữ nguyên, completed_at=null |
| AC-20 | Fixture F; An gửi JSON sai cú pháp và media type không hỗ trợ, từng lần độc lập | Lần lượt 400 `MALFORMED_JSON`, 415 `UNSUPPORTED_MEDIA_TYPE`; không thay đổi dữ liệu |
| AC-21 | Fixture F; truy vấn state=done với offset vượt tổng và truy vấn bộ lọc không có kết quả, từng ca riêng | Trang vượt cuối: items=[], total=1; bộ lọc rỗng dùng fixture riêng không có state đó: items=[], total=0 |
| AC-22 | Fixture riêng có hai việc của An trùng created_at, ID a-10 và a-11; lấy hai trang liên tiếp | a-10 đứng trước a-11; không trùng hoặc mất mục khi dữ liệu không đổi |

Ca biên độ dài phải thêm title dài đúng 1 và đúng 120 code point, đều tạo được; 121 bị từ chối như AC-02. Ca thay đổi trạng thái cần thêm `in_progress → todo` thành công và `done → todo` bị từ chối để phủ toàn bộ bảng chuyển trạng thái. Từng biến thể là một ca độc lập, không dùng thành công của ca trước làm tiền đề ngầm.

Đối với AC-15, tiêu chí chỉ nói về lỗi **được xác định là trước commit**. Lỗi kết nối sau commit là ca khác với kết quả chưa chắc chắn đối với client. Nếu NV-1 cần tự động gửi lại POST mà vẫn chỉ tạo một công việc, phải bổ sung yêu cầu idempotency và bộ ca riêng trước khi triển khai tính năng đó.

## 9. Sản phẩm mẫu: hồ sơ đầu cuối tổng hợp

Sản phẩm mẫu là bộ tiêu chí và bản ghi dự kiến cho Nếp Việc, gồm hành trình thành công E2E-01, ngoại lệ cạnh tranh E2E-02 và nhánh bảo toàn dữ liệu E2E-03. Đầu vào là phạm vi NV-1, quy tắc BR, hợp đồng HTTP và fixture đã chốt ở trên; đầu ra là kết quả từng bước cùng biểu diễn JSON để đối chiếu, chưa phải một ứng dụng đã chạy.

### 9.1. E2E-01 — Từ tạo việc đến hoàn thành và đọc lại

Ở đây “đầu cuối” là từ client HTTP qua xác thực, xử lý nghiệp vụ và kho dữ liệu thật của **môi trường thử nghiệm tương lai**, rồi quay lại client. Nó không bao gồm giao diện trình duyệt, dịch vụ đăng nhập bên ngoài hoặc email vì các thành phần đó ngoài phạm vi. Chỉ gọi một hàm Python với repository giả không đủ để chứng minh đầu cuối này.

Bảng dưới là kịch bản tĩnh dự kiến. Bắt đầu bằng kho thử nghiệm trống, An đã được cấp danh tính. `new_task_id` là giá trị lấy từ response tạo, không đoán ID; ký hiệu đó không phải chuỗi literal phải gửi lên API.

| Bước | Giờ giả lập | Hành động dự kiến | Quan sát chấp nhận |
|---:|---|---|---|
| 1 | 02:00:00Z | POST title=`  Soạn bản hướng dẫn  `, due_at=`2030-06-01T16:30:00+07:00` | 201; title đã bỏ khoảng trắng hai đầu, due_at=09:30:00Z, state=todo, version=1; lưu new_task_id và Location |
| 2 | 02:01:00Z | GET theo Location bằng An | 200; đúng id/chủ/title/hạn; version=1; created_at=updated_at=02:00:00Z; completed_at=null |
| 3 | 02:05:00Z | PATCH state=in_progress, expected_version=1 | 200; version=2, updated_at=02:05:00Z, completed_at=null |
| 4 | 02:10:00Z | PATCH state=done, expected_version=2 | 200; version=3, completed_at=updated_at=02:10:00Z; created_at vẫn 02:00:00Z |
| 5 | 02:11:00Z | GET /tasks?state=done bằng An | total=1, đúng một việc mới tạo, overdue=false |
| 6 | 02:12:00Z | GET cùng ID bằng Bình | 404; không có title, hạn hay version trong body |
| 7 | 02:13:00Z | Sau restart bình thường với cùng dữ liệu, GET bằng An | 200; nội dung và version=3 còn nguyên, completed_at không đổi |

Các giờ trong bảng đều thuộc 2030-06-01 và ở UTC. Khi triển khai phép kiểm tra tương lai, đồng hồ phải điều khiển được trong môi trường thử nghiệm; không dùng chờ thật mười phút để tạo các mốc này. Không đưa khả năng điều khiển đồng hồ thử nghiệm thành endpoint công khai của sản phẩm.

Biểu diễn dự kiến tại bước 4, chỉ để đối chiếu hợp đồng:

```json
{
  "id": "<new_task_id>",
  "owner_id": "u_an",
  "title": "Soạn bản hướng dẫn",
  "state": "done",
  "due_at": "2030-06-01T09:30:00Z",
  "created_at": "2030-06-01T02:00:00Z",
  "updated_at": "2030-06-01T02:10:00Z",
  "completed_at": "2030-06-01T02:10:00Z",
  "version": 3,
  "overdue": false
}
```

`<new_task_id>` là chỗ giữ chỗ trong tài liệu, không phải giá trị ID có thật. Cần đối chiếu đọc lại bằng request mới và sau restart, không chỉ tin JSON của response PATCH. Một server chỉ sửa đối tượng trong RAM vẫn có thể trả JSON đúng ở bước 4 nhưng thất bại ở bước 7.

### 9.2. E2E-02 — Xung đột không làm mất dữ liệu

Dùng fixture F, độc lập với E2E-01:

1. Hai client của An đều đọc a-02, nhận `version=2`, title=`Rà soát ví dụ`.
2. Client C1 gửi title=`Rà soát ví dụ phần một`, `expected_version=2`; dự kiến 200, version=3.
3. Client C2 gửi title=`Rà soát ví dụ phần hai`, `expected_version=2`; dự kiến 409 `VERSION_CONFLICT`.
4. Request GET mới của An phải thấy title của C1, version=3. Không được tăng thành 4 vì request bị từ chối.
5. Nếu người dùng muốn dùng nội dung của C2, phải đọc lại phiên bản 3 rồi chủ động gửi cập nhật mới. Đây là một quyết định mới, không phải lặp tự động bước 3.

Điều kiện bảo vệ phiên bản phải được áp dụng như một thao tác nguyên tử ở ranh giới lưu trữ. “Đọc version rồi một lúc sau ghi vô điều kiện” có thể qua được ví dụ tuần tự nhưng vẫn sai khi hai request thật sự chồng nhau. Kế hoạch nghiệm thu cần thêm một ca cạnh tranh với hai request cùng phiên bản, kiểm tra đúng một lần thành công và đúng một lần xung đột, không chỉ kiểm tra hai lệnh gọi tuần tự. Bài này không chạy ca đó.

### 9.3. E2E-03 — Thất bại phải bảo toàn trạng thái

Dùng fixture F mới. An sửa a-01 với title=`Bản nháp mới`, state=`done`, expected_version=1. Vì `todo → done` không được phép, dự kiến trả 409 `INVALID_TRANSITION`. GET mới phải thấy title=`Soạn hướng dẫn`, state=`todo`, version=1 và `updated_at=01:00:00Z`. Nếu chỉ trạng thái bị giữ lại nhưng title đã đổi thì ca vẫn FAIL, dù HTTP status là 409 đúng.

Dấu vết tối thiểu dự kiến cho request bị từ chối có thể là:

```text
request_id=req-demo-transition-01
route=PATCH /tasks/{id}
http_status=409
error_code=INVALID_TRANSITION
```

Đây không phải log thu được từ ứng dụng. Ở vòng nghiệm thu thật, hồ sơ còn phải có thời lượng, định danh bản phát hành và đối chiếu `X-Request-ID`; không kèm token hay nội dung công việc để “làm bằng chứng”.

### 9.4. Vì sao hồ sơ được thiết kế như vậy?

1. **Đọc lại độc lập thay vì chỉ nhìn response ghi:** bước 2 và bước 7 của E2E-01 tách hợp đồng trả về khỏi khả năng lưu bền. Nhờ đó, một biểu diễn JSON đúng trong RAM không bị nhầm với yêu cầu FR-08 đã được chứng minh.
2. **Tách luồng thành công khỏi nhánh xung đột:** E2E-02 bắt đầu từ fixture F riêng và ghi rõ hai phiên bản đầu vào. Thiết kế này xác định được thay đổi nào phải tồn tại sau xung đột, thay vì chỉ kiểm tra mã 409 mà bỏ sót việc ghi đè.
3. **Đối chiếu cả điều không được thay đổi:** E2E-03 yêu cầu giữ nguyên title, state, version và dấu thời gian khi chuyển trạng thái bị cấm. Đây là cách biểu đạt tính nguyên tử từ góc nhìn nghiệp vụ mà chưa áp đặt ORM hay cấu trúc lớp Python.

## 10. Ma trận truy vết và cách thu bằng chứng

Không phải mọi yêu cầu đều nên đẩy vào một kịch bản E2E dài. Dùng kiểm thử đơn vị để phủ các tổ hợp quy tắc, kiểm thử tích hợp để kiểm tra giao dịch/lưu trữ và một số hành trình đầu cuối để chứng minh các phần kết nối đúng. Nhiều unit test xanh không thay thế bằng chứng rằng tiến trình dịch vụ thực sự đọc và ghi đúng kho dữ liệu được cấu hình.

| Yêu cầu | Use case | Ca/chuỗi đối chiếu chính | Bằng chứng dự kiến cần lưu |
|---|---|---|---|
| FR-01 | UC-01, UC-02 | AC-06, AC-07; E2E-01 bước 6 | Status, mã lỗi và chứng cứ dữ liệu Bình không đổi; log đã che dữ liệu nhạy cảm |
| FR-02 | UC-01 | AC-01..AC-04 và biên 1/120/121; E2E-01 | Request/response tổng hợp và GET đọc lại |
| FR-03 | UC-02 | AC-05, AC-12, AC-16, AC-21, AC-22 | Tập ID, thứ tự, total, cỡ trang và fixture ban đầu |
| FR-04 | UC-02 | AC-06; E2E-01 bước 2/7 | Biểu diễn đọc được và hai kiểu 404 không tiết lộ tài nguyên |
| FR-05 | UC-03 | AC-13, AC-17..AC-19 | Giá trị trước/sau và trường không được thay đổi |
| FR-06 | UC-03 | AC-08, AC-09, AC-11 và các biến thể bảng chuyển; E2E-03 | State, completed_at, version, dấu thời gian trước/sau |
| FR-07 | UC-04 | AC-10; E2E-02 và ca request chồng nhau | Hai phiên bản đầu vào, hai kết quả và GET cuối |
| FR-08 | UC-05 | AC-14, AC-15; E2E-01 bước 7 | Định danh kho thử nghiệm, ranh giới commit, bản ghi sau restart/phục hồi |
| FR-09 | Mọi UC | Các ca lỗi, AC-20 | Schema lỗi, HTTP status, X-Request-ID và log cùng request_id |
| Q-01 | UC-02 | Hồ sơ tải đã chốt | Cấu hình, toàn bộ mẫu đo, p95, số lỗi và timeout |
| Q-02 | Mọi UC | Đối chiếu log các ca bắt buộc | Báo cáo kiểm tra không có token/body/title trong phạm vi log đã chốt |
| Q-03 | Mọi UC | Chạy lặp lại sau khi reset fixture ở vòng sau | Phiên bản đặc tả/ứng dụng, fixture, đồng hồ và kết quả từng ca |
| Q-04 | UC-05 | Rà soát gói bàn giao và AC-14 | Hướng dẫn chạy, phụ thuộc, cấu hình mẫu và dấu vết restart |

Trạng thái bằng chứng nên phân biệt rõ `NOT_RUN`, `PASS`, `FAIL`, `BLOCKED`. Trong tài liệu này, **mọi ca thực thi đều là NOT_RUN**. Đã viết kịch bản hoặc đã kiểm tra bằng mắt một response minh họa không được đổi thành PASS.

Một bản ghi kết quả tương lai nên theo khuôn:

```text
case_id: AC-10
requirements: FR-07
spec_version: NV-1
build_id: <định danh bản phát hành>
fixture_id: F-reset-<lần thực hiện>
clock: 2030-06-01T02:00:00Z
expected: một cập nhật thành công, cập nhật cũ bị từ chối, dữ liệu đầu còn nguyên
actual: <chỉ điền sau khi thực hiện>
result: NOT_RUN
request_ids: <chỉ điền bằng mã quan sát được>
evidence: <vị trí bằng chứng đã loại bỏ bí mật>
```

Không ghi “actual bằng expected” khi chưa có quan sát. Nếu không thể dựng lỗi trước commit, AC-15 là BLOCKED cùng lý do, không phải PASS nhờ suy luận từ mã nguồn. Với timeout sau commit, ghi đúng sự không chắc chắn thay vì ép kết quả thành “không ghi gì”.

## 11. Cổng nghiệm thu và kiểm soát thay đổi

### 11.1. Khi nào được bắt đầu triển khai?

Đường cơ sở yêu cầu đủ sẵn sàng khi:

- Phạm vi NV-1 và danh sách ngoài phạm vi đã được chấp thuận.
- Các từ `done`, `overdue`, “lưu thành công”, “của mình” và “đầu cuối” có định nghĩa chung.
- Mỗi MUST có ít nhất một ca đạt và một ca lỗi/biên liên quan.
- Fixture, quyền sở hữu, định dạng thời gian và phiên bản cập nhật không còn mâu thuẫn.
- Không còn câu hỏi mở làm thay đổi hành vi bắt buộc mà chưa có người quyết định.

Những chi tiết chưa cần chốt, như tên lớp dịch vụ hoặc chọn WSGI/ASGI, không nên chặn việc thống nhất yêu cầu. Ngược lại, “ai được xem việc của ai” là câu hỏi bắt buộc, không thể để sau vì “chỉ là đồ án”.

### 11.2. Khi nào được chấp nhận NV-1?

Cổng chấp nhận dự kiến gồm tất cả điều kiện sau:

1. Tất cả yêu cầu MUST có bằng chứng tương ứng trên đúng bản phát hành được bàn giao.
2. Mọi ca bắt buộc, biến thể biên và ca cạnh tranh trong ma trận đều PASS; NOT_RUN/BLOCKED không được tính là hoàn thành.
3. Hồ sơ Q-01 đạt ngưỡng đã định, Q-02 không có dữ liệu bị cấm trong log của các ca, Q-03 có đủ thông tin tái lập và Q-04 có tài liệu bàn giao.
4. Không còn lỗi làm lộ dữ liệu người khác, mất bản ghi đã xác nhận, ghi đè cập nhật mới hoặc vi phạm tính nguyên tử.
5. Mọi sai lệch phạm vi phải được người có trách nhiệm chấp thuận bằng thay đổi đặc tả; không lặng lẽ hạ tiêu chuẩn để kịp demo.

Điểm coverage, giao diện đẹp hoặc một video luồng thành công không thay thế các điều kiện này. Một lỗi cách ly dữ liệu không được “bù điểm” bằng hiệu năng tốt.

### 11.3. Ví dụ xử lý yêu cầu mới

Sau khi chốt NV-1, có đề nghị: “Thêm email nhắc hạn là được rồi”. Đây không phải một dòng bổ sung vô hại. Nó tạo ra câu hỏi về địa chỉ nhận, quyền gửi, múi giờ, lịch chạy, retry, gửi trùng, lỗi nhà cung cấp và dữ liệu rời hệ thống.

Cách xử lý:

1. Ghi mã thay đổi, lý do và người yêu cầu.
2. Phân tích tác động lên phạm vi, dữ liệu, bảo mật và tiêu chí nghiệm thu.
3. Quyết định đưa sang phiên bản sau hoặc thay đổi NV-1 có phê duyệt.
4. Nếu chấp thuận, bổ sung yêu cầu/ca nghiệm thu và tăng phiên bản đường cơ sở trước khi triển khai.

Không tự liên hệ dịch vụ email hoặc gửi thử cho bất kỳ ai chỉ vì đề nghị đó xuất hiện trong tài liệu. Trong bài này, email nhắc hạn vẫn ngoài phạm vi.

## Lỗi thường gặp và cách sửa

| Cách viết hoặc cách nghĩ dễ sai | Vì sao gây hại | Cách sửa |
|---|---|---|
| “CRUD đầy đủ” | Không nói quyền sở hữu, chuẩn hóa hay ngoại lệ | Liệt kê thao tác được chấp nhận và hậu điều kiện |
| “Người dùng tự truyền owner_id” | Trộn dữ liệu nhập với danh tính được tin cậy | Chủ sở hữu phải xuất phát từ xác thực |
| “API trả 200 là xong” | Có thể trả sai chủ hoặc không lưu gì | Đối chiếu cả dữ liệu, quyền và đọc lại |
| “Đã có test service nên E2E đạt” | Có thể chưa đi qua route, xác thực và kho thật | Nêu rõ ranh giới nào đã và chưa được kiểm tra |
| “Ngày giờ theo giờ máy” | Mỗi môi trường hiểu một thời điểm khác nhau | Chốt offset đầu vào, UTC đầu ra và đồng hồ fixture |
| “Lần ghi sau thắng” | Có thể mất thay đổi mà người dùng không biết | Dùng phiên bản mong đợi và quy tắc xử lý xung đột |
| “PATCH lỗi vẫn sửa được vài trường cũng được” | Phá tính nguyên tử và khiến client khó phục hồi | Chốt tất cả cùng thành công hoặc không có tác dụng |
| “Demo không cần trường hợp lỗi” | Bỏ sót phần rủi ro nhất của hợp đồng | Có ca khác chủ, dữ liệu sai, xung đột và kho lỗi |
| “Chưa chạy nhưng chắc PASS” | Biến phỏng đoán thành bằng chứng | Giữ NOT_RUN/BLOCKED cho đến khi có quan sát |

## Bài thực hành

Không cần cài môi trường, chạy máy chủ, gọi API, kết nối cơ sở dữ liệu hay chạy CI. Giải các bài sau bằng cách đọc quy tắc và lập bảng kết quả.

### Đề bài

1. Với fixture F, An gọi `GET /tasks?state=todo&limit=1&offset=2`. Hãy xác định `items`, `total` và số việc bị quá hạn trong toàn bộ tập `todo` của An.
2. Tại đúng `2030-06-01T02:00:00Z`, a-02 có quá hạn không? Nếu chỉ đồng hồ sang `02:00:01Z` mà dữ liệu không đổi thì sao?
3. Với fixture F mới, An PATCH a-03 bằng `state=todo`, `title="Mở việc cũ"`, `expected_version=3`. Hãy lập kết quả dự kiến gồm HTTP status, mã lỗi và những trường nào được phép thay đổi.
4. An PATCH a-02 với title hợp lệ nhưng `expected_version=1`. Sau đó gửi lại cùng nội dung với phiên bản 2 mà không đọc lại. Vì sao đây chưa phải quy trình xử lý xung đột tốt?
5. Với a-02 trong fixture F mới, hãy viết một ca Given–When–Then cho PATCH chỉ gồm `due_at: null`, `expected_version: 2` tại giờ fixture. Nêu kết quả HTTP, hạn, trạng thái, tiêu đề, phiên bản và dấu thời gian để bảo đảm không vô tình đổi `state` hoặc `title`.
6. Người nghiệm thu nhận một ảnh chụp response 201 nhưng không có GET đọc lại, không có fixture và không biết bản phát hành. Có thể kết luận FR-02 và FR-08 đã PASS không? Cần thêm bằng chứng gì?
7. Hãy tách “ứng dụng an toàn, nhanh, dễ bảo trì” thành ba yêu cầu có thể kiểm chứng bằng hồ sơ NV-1. Nộp bảng ba dòng gồm yêu cầu, điều kiện đạt và điều gì chưa thể kết luận từ mỗi phép kiểm tra; dùng phạm vi Q-01 đến Q-04, không bổ sung tính năng ngoài NV-1.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. `items=[]`, `total=2`. Trong tập `todo` của An có đúng một việc quá hạn là a-01; b-01 không tham gia phép đếm. Trang rỗng không làm total thành 0.
2. Tại đúng hạn: `overdue=false`. Sau một giây: `overdue=true`, vì a-02 chưa done và hạn nhỏ hơn giờ đọc.
3. Không trường nào thay đổi. `done → todo` bị cấm nên toàn bộ PATCH nhận 409 `INVALID_TRANSITION`; title=`Sắp xếp ghi chú`, state=`done`, version=3, completed_at và updated_at cùng là `2030-06-01T01:50:00Z`. Title mới cũng không được lưu vì BR-05 yêu cầu toàn bộ PATCH cùng bị từ chối.
4. Lần đầu trả 409 và giữ nguyên dữ liệu. Đoán lại phiên bản không xác nhận được người dùng đã xem thay đổi mới nhất; cần GET lại, so sánh và quyết định nội dung muốn giữ. Trong fixture độc lập phiên bản đang là 2, nhưng tình huống thực có thể đã đổi tiếp.
5. **Given:** a-02 thuộc `u_an`, title=`Rà soát ví dụ`, state=`in_progress`, due_at=`2030-06-01T02:00:00Z`, version=2, updated_at=`2030-06-01T01:30:00Z`; đồng hồ là `2030-06-01T02:00:00Z`. **When:** An gửi PATCH a-02 chỉ gồm `due_at:null` và `expected_version:2`. **Then:** 200, version=3, due_at=null, title và state giữ nguyên, completed_at=null, updated_at bằng giờ fixture; created_at vẫn `2030-06-01T01:10:00Z`. Hạn đã đổi thật nên tăng phiên bản, còn trường bị bỏ qua giữ nguyên theo hợp đồng PATCH.
6. Chưa đủ. FR-02 cần đối chiếu dữ liệu chuẩn hóa và đọc lại trên đúng bản phát hành; FR-08 còn cần bằng chứng lưu bền/restart và tính nguyên tử. Ảnh minh họa đơn lẻ không chứng minh một giao dịch đã lưu.
7. Có thể dùng Q-02, Q-01 và Q-03/Q-04 làm điểm xuất phát, chẳng hạn bảng dưới. Mỗi dòng thu hẹp một tính từ thành điều kiện có thể bác bỏ bằng bằng chứng, không coi phép kiểm tra nhỏ là bảo đảm toàn diện.

   | Yêu cầu | Điều kiện đạt dự kiến | Chưa thể kết luận |
   |---|---|---|
   | Log của các ca bắt buộc không tiết lộ dữ liệu bị cấm, theo Q-02 | Không có token, body request hay title trong log tương ứng của các ca | Không phải chứng nhận an toàn toàn diện; chưa xét mọi bề mặt hoặc dữ liệu ngoài phạm vi log |
   | Danh sách đáp ứng hồ sơ tải Q-01 | p95 ≤ 500 ms trên đủ 1.000 request theo cấu hình đã chốt, không có 5xx/timeout | Không bảo đảm mọi quy mô tải, Internet hay độ sẵn sàng 24/7 |
   | Hồ sơ kiểm tra và gói bàn giao có thể tái lập, theo Q-03/Q-04 | Mỗi ca có fixture/clock/spec/build; gói có phụ thuộc đã chốt, cấu hình mẫu không bí mật và hướng dẫn chạy/dừng | Không tự chứng minh mã dễ sửa, phục hồi sau mất ổ đĩa hay mọi quy trình bảo trì tương lai |

</details>

## Câu hỏi tự kiểm tra

1. “Dùng máy chủ ASGI” có thay thế được yêu cầu người dùng tìm lại công việc đã tạo không? Nó thuộc loại quyết định nào?
2. Vì sao danh sách endpoint không thay thế được trường hợp sử dụng, dù cả hai cùng nhắc đến thao tác tạo công việc?
3. Vì sao body chứa trường chưa biết cần bị từ chối thay vì âm thầm bỏ qua trong NV-1?
4. Trong PATCH hợp lệ, bỏ hẳn `due_at` khác với gửi `due_at:null` như thế nào? Quy tắc đó có áp dụng cho `title:null` không?
5. Vì sao hồ sơ Q-01 có p95 thấp vẫn FAIL nếu có timeout? Việc xóa các mẫu chậm khỏi báo cáo làm sai điều gì?
6. `NOT_RUN`, `BLOCKED` và `PASS` khác nhau thế nào? Một ca đang `BLOCKED` có được tính là đáp ứng MUST không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. ASGI là lựa chọn triển khai cho giao diện máy chủ; khả năng tìm lại việc là yêu cầu chức năng và cần có kết quả đọc lại phù hợp. Chọn đúng công nghệ không tự chứng minh dữ liệu được lưu đúng.
2. Endpoint chỉ xác định điểm gọi kỹ thuật. Use case còn nêu mục tiêu tác nhân, tiền điều kiện, luồng thay thế, lỗi và hậu điều kiện; vì vậy UC-01 có cả bước đọc lại mà một dòng `POST /tasks` chưa diễn đạt đủ.
3. Từ chối giúp client biết hợp đồng không chấp nhận dữ liệu ấy, tránh hiểu nhầm rằng một thuộc tính đã được lưu. Nó cũng giữ ranh giới rõ giữa trường client được sửa và trường do máy chủ quản lý.
4. Bỏ `due_at` nghĩa là giữ hạn cũ; gửi `due_at:null` nghĩa là xóa hạn. Không suy rộng sang mọi trường: `title` phải là chuỗi hợp lệ nên `title:null` trả 422, vì phiên bản này không có tiêu đề vắng mặt.
5. Q-01 chốt đồng thời p95 ≤ 500 ms và không có 5xx/timeout. Chỉ đạt p95 là chưa đủ; xóa mẫu chậm làm thay đổi tập đo đã thống nhất, khiến kết quả không còn đối chiếu được với yêu cầu.
6. `NOT_RUN` nghĩa là chưa thực thi; `BLOCKED` nghĩa là chưa thể hoàn thành việc đối chiếu do một trở ngại có lý do; `PASS` cần quan sát phù hợp toàn bộ kết quả mong đợi trên đúng điều kiện. BLOCKED không đáp ứng MUST vì thiếu bằng chứng, không phải một dạng PASS có chú thích.

</details>

## Checklist nghiệm thu

Checklist này rà soát **độ sẵn sàng của đặc tả tĩnh**. Đánh dấu đủ không đổi trạng thái các ca thực thi từ NOT_RUN thành PASS và không có nghĩa ứng dụng đã được chấp nhận.

- [ ] Phạm vi MUST và phần ngoài NV-1 được liệt kê riêng, có vai trò chịu trách nhiệm chốt phiên bản đường cơ sở.
- [ ] Mỗi FR-01 đến FR-09 và Q-01 đến Q-04 có dòng trong ma trận, trỏ đến ca hoặc loại bằng chứng cụ thể.
- [ ] UC-01 đến UC-05 có tiền điều kiện, hậu điều kiện và các nhánh lỗi/rỗng/xung đột phù hợp mục tiêu tác nhân.
- [ ] Hợp đồng chỉ rõ chủ sở hữu đến từ xác thực, 401 cho danh tính không hợp lệ và 404 không tiết lộ việc khác chủ.
- [ ] Biên title 1/120/121 code point, thời điểm đúng bằng hạn, thiếu offset và xóa hạn bằng null đều có kết quả dự kiến một nghĩa.
- [ ] Bảng chuyển trạng thái khớp với completed_at, overdue và yêu cầu không thay đổi bản ghi khi chuyển bị cấm.
- [ ] PATCH nêu rõ thứ tự kiểm tra, chống phiên bản cũ, tính nguyên tử và không tăng version cho thao tác bị từ chối.
- [ ] Fixture và đồng hồ được ghi rõ cho từng ca độc lập; phân trang có khóa phụ và không giả định ảnh chụp qua nhiều trang khi có ghi đồng thời.
- [ ] E2E-01 đến E2E-03 chỉ rõ đọc lại, lưu bền, xung đột và dữ liệu phải giữ nguyên; không coi ví dụ response là kết quả chạy.
- [ ] Q-01 ghi cấu hình, số mẫu, cách lấy p95 và điều kiện lỗi; không loại timeout hay mẫu chậm để đổi kết luận.
- [ ] Mẫu bằng chứng có spec/build/fixture/clock/request_id, giữ NOT_RUN khi chưa chạy và không yêu cầu token, body hay title trong log.
- [ ] Cổng chấp nhận phân biệt PASS/FAIL/NOT_RUN/BLOCKED, yêu cầu bằng chứng cho mọi MUST và quy định phê duyệt khi đổi phạm vi.

## Tổng kết

Kết quả của bài này là **một hợp đồng sản phẩm có thể phản biện và nghiệm thu**, chưa phải ứng dụng đã được kiểm chứng. Khi yêu cầu, use case, dữ liệu và bằng chứng đã liên kết được với nhau, việc chọn môi trường Python, quản lý phụ thuộc, thiết kế API, tích hợp lưu trữ, kiểm thử và đóng gói ở các bước sau mới có một đích đến rõ ràng.

## Tài liệu tham khảo

- [Cucumber: Gherkin Reference, Example và Steps](https://cucumber.io/docs/gherkin/reference/#example)
  Tra vai trò Given–When–Then và cách mô tả bối cảnh, sự kiện, kết quả mong đợi khi chuyển use case thành tiêu chí chấp nhận.
- [IETF RFC 9110: HTTP Semantics, mục 15.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5)
  Tra ý nghĩa các mã lỗi HTTP như 401, 404, 409, 415 và 422 để chốt hợp đồng quan sát được; mã lỗi nghiệp vụ và thứ tự kiểm tra vẫn là quyết định NV-1.
- [Python 3.13: datetime, Aware and Naive Objects](https://docs.python.org/3.13/library/datetime.html#aware-and-naive-objects)
  Tra khác biệt giữa thời gian có và không có thông tin múi giờ để xác định dữ kiện đầu vào và ca nghiệm thu thời gian không mơ hồ.
