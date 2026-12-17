# Chọn JobPosting hoặc Event cho trang tuyển dụng, sự kiện và xử lý khi hết hạn

`JobPosting` và `Event` đều là kiểu dữ liệu có cấu trúc trong Schema.org, nhưng chúng mô tả hai thực thể khác nhau. `JobPosting` mô tả **một vị trí việc làm cụ thể đang tuyển**; `Event` mô tả **một sự kiện có lịch diễn ra**, chẳng hạn hội thảo, ngày hội tuyển dụng, buổi phỏng vấn mở hoặc webinar. Việc trang có nhắc đến tuyển dụng hay có ngày tháng không đủ để quyết định type.

Lựa chọn đúng bắt đầu từ mục đích chính của URL: người dùng đang tìm một công việc để ứng tuyển, hay đang tìm thông tin về một sự kiện để tham dự? Tiếp theo, xác định đây là trang chi tiết hay trang danh sách, dữ liệu có hiện diện trên trang không và trạng thái hiện tại của công việc/sự kiện là gì.

Vòng đời cũng rất quan trọng. Khi vị trí đã đóng, `JobPosting` không được tiếp tục mô tả như một việc làm đang mở. Khi sự kiện bị hủy, hoãn, dời lịch hoặc chuyển sang trực tuyến, cần cập nhật `eventStatus`, ngày, hình thức tham dự và thông tin đăng ký. Một URL vẫn có thể hữu ích như trang lưu trữ sau khi nội dung hết hạn, nhưng markup phải phản ánh đúng trạng thái thực tế.

## 1. Phân biệt JobPosting và Event

### 1.1. `JobPosting` mô tả một cơ hội việc làm

`JobPosting` phù hợp với trang chi tiết của một vị trí tuyển dụng cụ thể. Người dùng có thể đọc nhiệm vụ, yêu cầu, địa điểm, hình thức làm việc, tổ chức tuyển dụng và cách ứng tuyển.

Ví dụ:

- Chuyên viên SEO kỹ thuật tại một doanh nghiệp.
- Nhân viên bán hàng toàn thời gian tại một chi nhánh.
- Kỹ sư phần mềm làm việc từ xa trong một quốc gia xác định.
- Thực tập sinh marketing trong một khoảng thời gian cụ thể.

Mỗi trang chi tiết nên tập trung vào một vị trí có thể nhận diện. Nếu một URL chỉ liệt kê 20 vị trí, bộ lọc việc làm hoặc trang tổng quan nghề nghiệp, không dùng một `JobPosting` để đại diện cho toàn bộ danh sách.

### 1.2. `Event` mô tả một sự kiện có lịch

`Event` phù hợp với một hoạt động có thời gian diễn ra và thông tin tham dự cụ thể:

- Ngày hội việc làm tại trường đại học.
- Buổi phỏng vấn mở tại văn phòng.
- Webinar giới thiệu nghề nghiệp.
- Hội thảo tuyển dụng hoặc buổi tư vấn nghề nghiệp.
- Ngày trải nghiệm công ty hoặc open day.
- Hội nghị, lớp học, buổi biểu diễn hoặc sự kiện cộng đồng.

Trang chi tiết sự kiện cần làm rõ tên, thời gian, địa điểm hoặc hình thức trực tuyến, đơn vị tổ chức và cách đăng ký/tham dự. Trang lịch tổng hợp nhiều sự kiện không nên được đánh dấu như thể toàn bộ lịch là một sự kiện đơn lẻ.

### 1.3. Trang tuyển dụng và sự kiện tuyển dụng có thể cùng tồn tại

Một chiến dịch tuyển dụng có thể có nhiều loại URL:

- Trang chi tiết vị trí “Chuyên viên SEO”: `JobPosting`.
- Trang “Ngày hội tuyển dụng tháng 3”: `Event`.
- Trang danh sách tất cả vị trí đang mở: trang danh mục/collection, liên kết đến từng trang chi tiết.
- Trang giới thiệu văn hóa và cơ hội nghề nghiệp: `WebPage` hoặc type phù hợp với nội dung, không tự động là `JobPosting`.

Nếu một ngày hội tuyển dụng giới thiệu nhiều vị trí, trang sự kiện vẫn là `Event`. Các vị trí có thể có URL chi tiết riêng và `JobPosting` riêng. Không biến một sự kiện thành việc làm chỉ vì người tham dự có thể nộp hồ sơ tại đó.

### 1.4. Bảng quyết định nhanh

| Nội dung chính của URL | Type phù hợp | Không nên làm |
| --- | --- | --- |
| Một vị trí cụ thể, có mô tả và cách ứng tuyển | `JobPosting` | Gắn `Event` chỉ vì có hạn nộp hồ sơ. |
| Danh sách nhiều việc làm hoặc trang tìm kiếm việc làm | Trang danh mục/`CollectionPage`/`ItemList` khi phù hợp | Đánh dấu toàn bộ danh sách thành một `JobPosting`. |
| Một ngày hội việc làm có giờ và địa điểm | `Event` | Gắn `JobPosting` nếu không có một vị trí tuyển dụng cụ thể. |
| Webinar giới thiệu nghề nghiệp | `Event` | Dùng `JobPosting` chỉ vì người tham dự có thể nghe về cơ hội việc làm. |
| Trang chi tiết một vị trí được giới thiệu trong ngày hội | `JobPosting` | Dùng `Event` thay cho thông tin công việc. |
| Trang tổng hợp lịch sự kiện | Trang danh mục/`CollectionPage`/`ItemList` khi phù hợp | Gộp nhiều ngày và địa điểm thành một `Event` giả. |
| Trang lưu trữ vị trí đã đóng | Trang lưu trữ/`WebPage`; xử lý `JobPosting` theo trạng thái hết hạn | Tiếp tục đánh dấu là vị trí đang tuyển. |
| Trang lưu trữ sự kiện đã diễn ra | Trang lưu trữ/`WebPage`; `Event` phải phản ánh đúng ngày và trạng thái | Đổi ngày cũ thành ngày tương lai để tiếp tục hiển thị. |

## 2. Điều kiện chọn JobPosting

### 2.1. Trang phải mô tả một vị trí cụ thể

Google yêu cầu `JobPosting` được đặt trên trang chi tiết của một công việc, không phải trang danh sách việc làm. Nội dung cần giúp ứng viên hiểu chính xác vị trí và cách nộp hồ sơ.

Trang phù hợp thường có:

- Chức danh công việc rõ ràng.
- Mô tả trách nhiệm và công việc thực tế.
- Yêu cầu về kỹ năng, kinh nghiệm hoặc trình độ khi có.
- Tên tổ chức tuyển dụng thực tế.
- Địa điểm làm việc hoặc phạm vi làm việc từ xa.
- Ngày đăng và hạn ứng tuyển nếu có.
- Hình thức làm việc và mức lương nếu doanh nghiệp công bố.
- Hướng dẫn ứng tuyển đang hoạt động.

Không dùng `JobPosting` cho nội dung giả, vị trí không tồn tại, trang chỉ thu thập CV chung chung hoặc trang quảng cáo khóa học. Không tạo nhiều URL gần giống nhau chỉ để nhân bản cùng một việc làm.

### 2.2. Các property quan trọng

| Property | Vai trò | Lưu ý |
| --- | --- | --- |
| `title` | Chức danh công việc | Là tên vị trí, không nhồi địa điểm, mức lương, lời quảng cáo hoặc mã tuyển dụng vào title. |
| `description` | Mô tả công việc | Cần đầy đủ, có thể đọc được và khớp nội dung trang; không chỉ có một câu ngắn. |
| `datePosted` | Ngày đăng tuyển | Dùng ngày đăng thực tế, không đổi ngày mỗi lần cập nhật nhỏ. |
| `validThrough` | Hạn cuối vị trí còn hiệu lực | Dùng thời điểm kết thúc có múi giờ rõ nếu có hạn; cập nhật khi hạn thay đổi. |
| `hiringOrganization` | Tổ chức thực sự tuyển dụng | Không mặc định điền tên website đăng tin nếu đó không phải bên tuyển dụng. |
| `jobLocation` | Địa điểm làm việc | Mô tả địa điểm thực tế bằng `Place`/`PostalAddress` khi công việc làm tại địa điểm cụ thể. |
| `jobLocationType` | Hình thức làm việc từ xa theo quy ước Google | Với công việc hoàn toàn từ xa, Google dùng giá trị `TELECOMMUTE`. |
| `applicantLocationRequirements` | Khu vực ứng viên được phép làm việc từ xa | Nêu rõ quốc gia/vùng được chấp nhận nếu công việc từ xa bị giới hạn địa lý. |
| `employmentType` | Hình thức việc làm | Ví dụ `FULL_TIME`, `PART_TIME`, `CONTRACTOR`, `TEMPORARY`, `INTERN`. |
| `baseSalary` | Mức lương cơ bản | Chỉ khai báo nếu có thông tin lương đáng tin cậy và phù hợp nội dung hiển thị. |
| `identifier` | Mã vị trí nội bộ | Dùng mã ổn định nếu doanh nghiệp có. |
| `directApply` | Cho biết quy trình ứng tuyển trực tiếp khi đáp ứng định nghĩa | Chỉ khai báo theo đúng cách ứng tuyển thực tế và yêu cầu hiện hành. |

Các property bắt buộc và khuyến nghị của Google có thể khác theo trường hợp, đặc biệt với công việc từ xa. Luôn kiểm tra tài liệu JobPosting hiện hành trước khi phát hành.

### 2.3. `datePosted` và `validThrough`

`datePosted` là ngày vị trí được đăng. Đây không phải ngày cập nhật template, ngày crawl gần nhất hoặc ngày website tái xuất bản cùng một vị trí.

`validThrough` là hạn cuối mà vị trí còn hiệu lực. Dùng định dạng ngày/giờ ISO 8601 và chỉ rõ múi giờ nếu có thời điểm đóng tuyển:

```text
2027-01-31T23:59:59+07:00
```

Nếu vị trí không có hạn cố định, không bịa một ngày chỉ để lấp property. Khi doanh nghiệp quyết định đóng tuyển, cập nhật trạng thái và markup ngay cả khi ngày `validThrough` cũ vẫn còn ở tương lai.

### 2.4. Địa điểm làm việc tại văn phòng hoặc tại cơ sở

Với công việc tại địa điểm cụ thể, `jobLocation` thường chứa `Place` và `PostalAddress`. Cần mô tả địa điểm làm việc thật, không dùng địa chỉ trụ sở đăng ký nếu nhân viên thực tế làm ở nơi khác.

Ví dụ:

```json
{
  "jobLocation": {
    "@type": "Place",
    "address": {
      "@type": "PostalAddress",
      "streetAddress": "12 Đường Số 3",
      "addressLocality": "Thành phố Hồ Chí Minh",
      "addressRegion": "TP. Hồ Chí Minh",
      "postalCode": "700000",
      "addressCountry": "VN"
    }
  }
}
```

Nếu có nhiều địa điểm làm việc thực sự cho cùng một vị trí, biểu diễn các địa điểm theo cấu trúc được hỗ trợ và khớp với nội dung trang. Không thêm hàng loạt địa chỉ chi nhánh chỉ để mở rộng phạm vi hiển thị.

### 2.5. Công việc từ xa và hybrid

Với công việc hoàn toàn từ xa, Google sử dụng `jobLocationType` với giá trị `TELECOMMUTE`. Nếu chỉ ứng viên ở một số quốc gia hoặc khu vực được phép làm việc, cần khai báo `applicantLocationRequirements` tương ứng.

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "JobPosting",
  "title": "Chuyên viên SEO kỹ thuật",
  "description": "<p>Phân tích crawl, indexing và hiệu năng tìm kiếm.</p><p>Ứng viên phối hợp với nhóm nội dung và kỹ thuật.</p>",
  "datePosted": "2026-12-10",
  "validThrough": "2027-01-31T23:59:59+07:00",
  "employmentType": "FULL_TIME",
  "hiringOrganization": {
    "@type": "Organization",
    "name": "Example Digital",
    "sameAs": "https://www.example.com/"
  },
  "jobLocationType": "TELECOMMUTE",
  "applicantLocationRequirements": {
    "@type": "Country",
    "name": "Vietnam"
  }
}
```

Đây là ví dụ minh họa cho vị trí hoàn toàn từ xa. Không dùng `jobLocationType: TELECOMMUTE` cho công việc hybrid chỉ vì nhân viên được làm ở nhà một vài ngày. Với hybrid, mô tả lịch làm việc và địa điểm thực tế; chọn property phù hợp với hướng dẫn hiện hành.

### 2.6. Mức lương và hình thức việc làm

`employmentType` mô tả loại hợp đồng hoặc lịch làm việc, không phải cách làm việc từ xa. Một công việc từ xa vẫn có thể là `FULL_TIME`; một công việc tại văn phòng vẫn có thể là `PART_TIME`.

Nếu công bố lương, dùng `baseSalary` và `MonetaryAmount`/`QuantitativeValue` với đúng tiền tệ và đơn vị thời gian. Ví dụ mức lương theo tháng không được ghi như mức lương theo năm. Nếu chỉ có khoảng lương, thể hiện min/max đúng nội dung hiển thị.

Không tự suy ra mức lương từ thị trường hoặc đăng một con số để tăng cơ hội rich result. Nếu không công bố lương, bỏ qua property thay vì bịa dữ liệu.

## 3. Ví dụ JobPosting cho vị trí tại văn phòng

Ví dụ dưới đây mô tả một vị trí cụ thể có địa điểm làm việc, hạn ứng tuyển và khoảng lương. Tất cả dữ liệu chỉ mang tính minh họa.

```json
{
  "@context": "https://schema.org",
  "@type": "JobPosting",
  "title": "Chuyên viên SEO kỹ thuật",
  "description": "<p>Phụ trách kiểm tra khả năng crawl và index, phân tích Core Web Vitals, triển khai structured data và phối hợp xử lý lỗi SEO kỹ thuật.</p><p>Yêu cầu có kinh nghiệm SEO kỹ thuật, khả năng phân tích log và làm việc với nhóm phát triển.</p>",
  "datePosted": "2026-12-10",
  "validThrough": "2027-01-31T23:59:59+07:00",
  "employmentType": "FULL_TIME",
  "identifier": {
    "@type": "PropertyValue",
    "name": "Example Digital",
    "value": "SEO-2026-021"
  },
  "hiringOrganization": {
    "@type": "Organization",
    "name": "Example Digital",
    "sameAs": "https://www.example.com/",
    "logo": "https://www.example.com/images/company-logo.png"
  },
  "jobLocation": {
    "@type": "Place",
    "address": {
      "@type": "PostalAddress",
      "streetAddress": "12 Đường Số 3",
      "addressLocality": "Thành phố Hồ Chí Minh",
      "addressRegion": "TP. Hồ Chí Minh",
      "postalCode": "700000",
      "addressCountry": "VN"
    }
  },
  "baseSalary": {
    "@type": "MonetaryAmount",
    "currency": "VND",
    "value": {
      "@type": "QuantitativeValue",
      "minValue": 18000000,
      "maxValue": 25000000,
      "unitText": "MONTH"
    }
  }
}
```

Trong thực tế, `description`, `hiringOrganization`, địa điểm, mức lương và hạn ứng tuyển phải khớp nội dung hiển thị. Không đưa thông tin nội bộ hoặc yêu cầu tuyển dụng chưa công bố vào markup.

## 4. Điều kiện chọn Event

### 4.1. Một trang chi tiết tập trung vào một sự kiện

Đối với Event rich results của Google, trang nên tập trung vào một sự kiện cụ thể. Trang danh sách nhiều sự kiện hoặc lịch tổng hợp không phải là trang chi tiết của một sự kiện.

Trang chi tiết nên cung cấp:

- Tên sự kiện.
- Mô tả và hình ảnh phù hợp.
- Ngày giờ bắt đầu và kết thúc.
- Múi giờ rõ ràng.
- Địa điểm thực tế hoặc thông tin tham dự trực tuyến.
- Đơn vị tổ chức.
- Thông tin vé/đăng ký nếu có.
- Trạng thái hiện tại của sự kiện.

Mỗi sự kiện cần có URL riêng có thể truy cập. Nếu một chương trình có nhiều buổi diễn ra ở các ngày hoặc địa điểm khác nhau, cân nhắc URL riêng cho từng lần diễn ra để ngày, địa điểm và trạng thái không bị nhập nhằng.

### 4.2. Property thường dùng

| Property | Vai trò | Lưu ý |
| --- | --- | --- |
| `name` | Tên sự kiện | Tên thực tế, không nhồi lời kêu gọi hoặc từ khóa. |
| `startDate` | Thời điểm bắt đầu | ISO 8601, có múi giờ phù hợp. |
| `endDate` | Thời điểm kết thúc | Dùng nếu xác định được; không tự đặt thời lượng. |
| `eventStatus` | Trạng thái sự kiện | Scheduled, cancelled, postponed, rescheduled hoặc moved online theo đúng tình trạng. |
| `eventAttendanceMode` | Hình thức tham dự | Offline, online hoặc mixed. |
| `location` | Địa điểm | `Place` cho địa điểm vật lý; `VirtualLocation` cho sự kiện trực tuyến. |
| `organizer` | Đơn vị tổ chức | Tổ chức thực sự chịu trách nhiệm sự kiện. |
| `offers` | Vé hoặc đăng ký | Giá, tiền tệ, URL và tình trạng bán/đăng ký nếu có. |
| `performer` | Người/nhóm biểu diễn hoặc diễn giả khi phù hợp | Chỉ khai báo người thực sự tham gia. |
| `image` | Hình ảnh sự kiện | Ảnh liên quan trực tiếp, truy cập được. |
| `description` | Mô tả sự kiện | Khớp thông tin hiển thị và nêu nội dung người tham dự sẽ trải nghiệm. |

### 4.3. Ví dụ Event trực tiếp

```json
{
  "@context": "https://schema.org",
  "@type": "Event",
  "name": "Ngày hội tuyển dụng công nghệ 2027",
  "description": "Sự kiện kết nối ứng viên với các doanh nghiệp công nghệ và nhóm tuyển dụng.",
  "startDate": "2027-03-12T09:00:00+07:00",
  "endDate": "2027-03-12T16:30:00+07:00",
  "eventStatus": "https://schema.org/EventScheduled",
  "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
  "location": {
    "@type": "Place",
    "name": "Trung tâm Hội nghị Example",
    "address": {
      "@type": "PostalAddress",
      "streetAddress": "100 Đường Hội Nghị",
      "addressLocality": "Thành phố Hồ Chí Minh",
      "addressRegion": "TP. Hồ Chí Minh",
      "postalCode": "700000",
      "addressCountry": "VN"
    }
  },
  "organizer": {
    "@type": "Organization",
    "name": "Example Digital",
    "url": "https://www.example.com/"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/su-kien/ngay-hoi-tuyen-dung-2027/dang-ky/",
    "price": "0",
    "priceCurrency": "VND",
    "availability": "https://schema.org/InStock"
  }
}
```

Giá `0` chỉ phù hợp khi tham dự thực sự miễn phí. Nếu cần đăng ký nhưng không thu phí, URL đăng ký và nội dung trang vẫn phải nói rõ điều kiện. Nếu không có vé hoặc offer, không cần tạo `offers` chỉ để lấp schema.

### 4.4. Sự kiện trực tuyến và kết hợp

Với sự kiện hoàn toàn trực tuyến, `eventAttendanceMode` có thể dùng `OnlineEventAttendanceMode`, còn `location` mô tả `VirtualLocation` với URL tham dự phù hợp. Với sự kiện kết hợp, dùng `MixedEventAttendanceMode` và mô tả cả địa điểm vật lý lẫn cách tham dự online khi được hỗ trợ.

Không dùng `VirtualLocation` như một URL thay thế cho địa điểm vật lý nếu sự kiện chỉ diễn ra tại chỗ. Không công bố liên kết tham dự riêng tư hoặc token chưa dành cho công chúng trong structured data.

## 5. Phân biệt EventStatus và trạng thái đăng ký

`eventStatus` mô tả tình trạng tổ chức của sự kiện; `offers.availability` mô tả tình trạng vé hoặc offer. Hai khái niệm này không thay thế nhau.

| Trạng thái thực tế | `eventStatus` | Ngày và offer cần xử lý |
| --- | --- | --- |
| Sự kiện diễn ra theo kế hoạch | `EventScheduled` | Giữ ngày/giờ đúng; offer phản ánh đăng ký/vé hiện tại. |
| Sự kiện bị hủy | `EventCancelled` | Giữ ngày dự kiến ban đầu; thông báo hủy rõ ràng; ngừng bán/đăng ký và cập nhật offer. |
| Sự kiện bị hoãn, chưa có ngày mới | `EventPostponed` | Giữ `startDate` ban đầu cho đến khi xác định ngày mới; thông báo chưa có lịch mới. |
| Sự kiện được dời sang ngày mới | `EventRescheduled` | Cập nhật `startDate` mới và dùng `previousStartDate` để lưu ngày cũ theo hướng dẫn. |
| Sự kiện chuyển từ trực tiếp sang trực tuyến | `EventMovedOnline` | Cập nhật `eventAttendanceMode`, `location`/`VirtualLocation` và thông tin tham dự. |

Không dùng `SoldOut` để biểu thị sự kiện bị hủy. `SoldOut` chỉ nói vé đã bán hết; sự kiện vẫn có thể diễn ra. Tương tự, `EventCancelled` không có nghĩa mọi vé đều đã bán hết.

## 6. Xử lý khi JobPosting hết hạn hoặc đóng tuyển

### 6.1. Phân biệt hết hạn theo ngày và đóng tuyển thực tế

Một vị trí có thể ngừng nhận hồ sơ trước `validThrough` vì đã đủ ứng viên, hoặc tiếp tục tuyển sau ngày dự kiến nếu doanh nghiệp gia hạn. Do đó, không chỉ dựa vào ngày để xác định trạng thái.

Nguồn trạng thái chuẩn nên là hệ thống tuyển dụng/ATS hoặc quyết định của bộ phận tuyển dụng. Khi vị trí đóng:

- Dừng nhận hồ sơ hoặc vô hiệu hóa nút ứng tuyển.
- Cập nhật nội dung hiển thị để nói rõ vị trí đã đóng.
- Gỡ khỏi danh sách việc làm đang tuyển.
- Cập nhật hoặc loại bỏ `JobPosting` theo chính sách của công cụ tìm kiếm.
- Đồng bộ sitemap và các liên kết nội bộ phù hợp.

### 6.2. Khi vị trí đã hết hạn

Google yêu cầu trang không tiếp tục trình bày một việc làm đã đóng như cơ hội đang tuyển. Khi không còn nhận hồ sơ, có thể:

1. **Xóa `JobPosting` structured data** khỏi trang đã đóng; hoặc
2. Cập nhật `validThrough` thành một thời điểm trong quá khứ theo đúng trạng thái thực tế.

Nếu vị trí không còn tồn tại và trang không còn giá trị, có thể trả `404` hoặc `410`. Nếu trang lưu trữ còn hữu ích cho người dùng, có thể giữ trang với mã `200`, ghi rõ “Đã đóng tuyển”, bỏ lời kêu gọi ứng tuyển và loại bỏ markup đang mô tả việc làm mở. Không giữ `validThrough` tương lai hoặc tạo ngày mới để trang tiếp tục xuất hiện như vị trí đang tuyển.

### 6.3. Khi gia hạn vị trí

Nếu doanh nghiệp thực sự tiếp tục tuyển cùng một vị trí:

- Xác nhận ATS vẫn nhận hồ sơ.
- Cập nhật `validThrough` thành hạn mới nếu có.
- Giữ `datePosted` là ngày đăng ban đầu; không đổi chỉ để làm mới kết quả.
- Cập nhật nội dung nếu yêu cầu, địa điểm hoặc mức lương thay đổi.
- Kiểm tra markup và sitemap sau khi phát hành.

Nếu đây là một đợt tuyển mới với vai trò, mã tuyển dụng hoặc điều kiện khác đáng kể, hãy đánh giá xem có cần một trang/vị trí mới thay vì tái sử dụng URL cũ.

### 6.4. Khi vị trí được thay thế

Không tự động redirect mọi URL việc làm cũ sang trang danh sách tuyển dụng. Chỉ redirect khi có trang thay thế tương đương và phù hợp với nhu cầu của người dùng. Nếu không có nội dung thay thế, dùng 404/410 hoặc giữ trang lưu trữ có thông báo rõ.

Không để một trang việc làm cũ trả 200 với nội dung trống, thông báo lỗi chung hoặc form ứng tuyển đã hỏng. Nếu giữ lại, cung cấp thông tin hữu ích như vị trí đã đóng, ngày đóng và liên kết đến các cơ hội hiện còn mở.

### 6.5. Ví dụ xử lý JobPosting đã đóng

Trước khi đóng, markup có:

```json
{
  "@type": "JobPosting",
  "title": "Chuyên viên SEO kỹ thuật",
  "datePosted": "2026-12-10",
  "validThrough": "2027-01-31T23:59:59+07:00"
}
```

Nếu bộ phận tuyển dụng đóng vị trí sớm vào ngày 2027-01-10, không chờ đến ngày 31-01 mới cập nhật. Dừng nhận hồ sơ, gỡ `JobPosting` hoặc đặt `validThrough` về thời điểm đóng thực tế theo lựa chọn triển khai, cập nhật nội dung và bỏ trang khỏi danh sách việc làm đang mở.

## 7. Xử lý sự kiện bị hủy, hoãn, dời lịch hoặc đã diễn ra

### 7.1. Sự kiện bị hủy

Khi ban tổ chức hủy sự kiện:

- Cập nhật `eventStatus` thành `https://schema.org/EventCancelled`.
- Giữ `startDate` ban đầu để người dùng hiểu lịch dự kiến đã bị hủy.
- Hiển thị thông báo hủy nổi bật trên trang.
- Dừng đăng ký/bán vé và cập nhật hoặc bỏ offer không còn hợp lệ.
- Cung cấp hướng dẫn hoàn vé/hoàn phí nếu có.
- Cập nhật thông tin trong lịch, sitemap và các kênh phân phối liên quan.

Không đổi ngày thành ngày khác để tránh trạng thái cancelled. Không xóa trang ngay nếu người dùng cần thông tin về việc hủy hoặc quyền lợi vé.

### 7.2. Sự kiện bị hoãn nhưng chưa xác định ngày mới

Khi sự kiện bị hoãn và chưa có lịch mới:

- Dùng `EventPostponed`.
- Giữ `startDate` ban đầu cho đến khi ngày mới được xác nhận.
- Ghi rõ “Hoãn, đang cập nhật lịch mới” trên trang.
- Dừng hoặc điều chỉnh đăng ký theo quyết định ban tổ chức.
- Không tự đặt ngày dự kiến mới khi chưa có xác nhận.

### 7.3. Sự kiện được dời sang ngày mới

Khi ngày mới đã xác nhận:

- Dùng `EventRescheduled`.
- Cập nhật `startDate` và `endDate` mới.
- Dùng `previousStartDate` để lưu ngày bắt đầu cũ theo cấu trúc Schema.org.
- Thông báo ngày cũ và ngày mới trong nội dung để người đã đăng ký hiểu thay đổi.
- Cập nhật vé, đăng ký, địa điểm và các thông tin liên quan.

Không chỉ sửa ngày trên giao diện mà quên cập nhật JSON-LD. Ngược lại, không chỉ đổi JSON-LD trong khi trang vẫn hiển thị lịch cũ.

### 7.4. Sự kiện chuyển sang trực tuyến

Nếu sự kiện chuyển từ địa điểm vật lý sang online:

- Dùng `EventMovedOnline` nếu phù hợp với tình trạng.
- Cập nhật `eventAttendanceMode` sang online.
- Thay hoặc bổ sung `location` bằng `VirtualLocation` và thông tin tham dự công khai phù hợp.
- Cập nhật hướng dẫn truy cập, thời gian và yêu cầu kỹ thuật.
- Thông báo cho người đã đăng ký.

Nếu sự kiện kết hợp online và offline, mô tả đúng hình thức mixed và cả hai phương thức tham dự. Không để structured data nói online trong khi trang vẫn yêu cầu đến địa điểm cũ.

### 7.5. Sự kiện đã kết thúc

Khi sự kiện thực sự đã diễn ra:

- Giữ ngày bắt đầu/kết thúc lịch sử đúng thực tế.
- Dừng đăng ký và bỏ offer/vé không còn bán.
- Không đổi `eventStatus` thành một giá trị tự đặt như `EventCompleted`; Schema.org không định nghĩa trạng thái này trong tập EventStatus chuẩn.
- Có thể giữ trang như bài lưu trữ nếu còn giá trị: kết quả, hình ảnh, tài liệu hoặc thông tin tổng kết.
- Không mô tả sự kiện cũ như sắp diễn ra hoặc mở đăng ký.

Google Event experiences hướng đến các sự kiện sắp diễn ra. Trang sự kiện đã qua có thể còn hữu ích như nội dung lưu trữ, nhưng không nên kỳ vọng rich result sự kiện sắp tới cho ngày đã ở quá khứ. Nếu trang không còn giá trị, xử lý URL theo nội dung thay thế và nhu cầu người dùng.

## 8. Quyết định giữ, cập nhật, bỏ markup hay xóa URL

### 8.1. Ma trận xử lý vòng đời

| Tình trạng | Nội dung trang | Structured data | URL và liên kết |
| --- | --- | --- | --- |
| Vị trí đang mở | Mô tả đầy đủ và nhận hồ sơ | `JobPosting` chính xác, `validThrough` nếu có | URL 200, có trong danh sách việc làm đang mở và sitemap phù hợp. |
| Vị trí gia hạn | Cập nhật hạn và điều kiện mới | Giữ `JobPosting`, cập nhật property thay đổi | Giữ URL nếu cùng vị trí; đồng bộ liên kết/sitemap. |
| Vị trí đóng nhưng trang lưu trữ còn hữu ích | Hiển thị rõ đã đóng, bỏ form ứng tuyển | Gỡ `JobPosting` hoặc đặt `validThrough` trong quá khứ | Có thể giữ 200; bỏ khỏi danh sách việc làm đang mở. |
| Vị trí không còn và không có giá trị lưu trữ | Trang không còn nội dung hữu ích | Gỡ markup | 404/410; redirect chỉ khi có trang thay thế thực sự tương đương. |
| Sự kiện theo lịch | Hiển thị lịch, địa điểm và đăng ký | `EventScheduled` | URL 200 và thông tin đăng ký đúng. |
| Sự kiện hủy | Hiển thị thông báo hủy | `EventCancelled`, giữ lịch gốc | Giữ URL để thông báo/hoàn vé nếu cần. |
| Sự kiện hoãn chưa có ngày mới | Hiển thị đang hoãn | `EventPostponed`, giữ ngày gốc | Giữ URL và cập nhật khi có lịch mới. |
| Sự kiện dời lịch | Hiển thị ngày mới và lịch cũ | `EventRescheduled`, `startDate` mới, `previousStartDate` cũ | Giữ URL nếu vẫn là cùng sự kiện. |
| Sự kiện chuyển online | Hiển thị cách tham dự online | `EventMovedOnline`, cập nhật attendance mode/location | Giữ URL và cập nhật hướng dẫn tham dự. |
| Sự kiện đã diễn ra | Lưu trữ tổng kết hoặc thông tin lịch sử | Giữ `Event` phản ánh ngày thực tế nếu còn phù hợp; bỏ offer hết hạn | Giữ 200 nếu có giá trị; nếu không, xử lý 404/410 hoặc thay thế phù hợp. |

### 8.2. Khi nào dùng noindex?

`noindex` không phải trạng thái vòng đời bắt buộc cho mọi việc làm đã đóng hoặc sự kiện đã qua. Quyết định index phụ thuộc giá trị trang:

- Trang lưu trữ hữu ích có thể tiếp tục được index nếu nội dung đáp ứng nhu cầu tìm kiếm và không vi phạm chính sách.
- Trang hết hạn mỏng, trùng lặp hoặc không còn giá trị có thể được cân nhắc `noindex` hoặc gỡ khỏi website.
- Không dùng robots.txt để cố gắng loại URL khỏi index khi crawler cần đọc `noindex`.
- Không giữ markup việc làm đang mở chỉ vì URL vẫn được index.

Tách quyết định index khỏi quyết định trạng thái nghiệp vụ. Một trang có thể còn được index như tư liệu lịch sử nhưng không còn là một JobPosting đang tuyển.

## 9. Quản lý dữ liệu từ hệ thống nguồn

### 9.1. Nguồn dữ liệu chuẩn cho tuyển dụng

Hệ thống ATS hoặc quy trình tuyển dụng cần là nguồn xác định:

- Mã vị trí và chức danh.
- Trạng thái mở/đóng/tạm dừng.
- Ngày đăng và hạn nhận hồ sơ.
- Địa điểm và hình thức làm việc.
- Tổ chức tuyển dụng.
- Mức lương và hình thức hợp đồng.
- URL ứng tuyển và thời điểm dừng nhận hồ sơ.

CMS nên lấy trạng thái từ nguồn này hoặc có quy trình đồng bộ được kiểm soát. Không để một người sửa trạng thái trên ATS nhưng trang web và schema vẫn báo đang tuyển.

### 9.2. Nguồn dữ liệu chuẩn cho sự kiện

Hệ thống quản lý sự kiện cần lưu:

- Mã sự kiện.
- Tên, mô tả và URL.
- Ngày/giờ, múi giờ và thời lượng.
- Địa điểm vật lý/online/hybrid.
- Organizer và diễn giả khi có.
- Trạng thái scheduled/cancelled/postponed/rescheduled/moved online.
- Giá vé, tình trạng đăng ký và hạn đăng ký.
- Lịch sử thay đổi và người phê duyệt.

Khi ban tổ chức thay đổi lịch, dữ liệu nguồn phải cập nhật trước hoặc cùng lúc với trang và JSON-LD.

### 9.3. Đồng bộ các thành phần liên quan

Khi trạng thái thay đổi, kiểm tra đồng thời:

- Nội dung hiển thị và nút ứng tuyển/đăng ký.
- JSON-LD.
- Sitemap XML và `lastmod` khi nội dung thực sự thay đổi đáng kể.
- Trang danh sách việc làm/sự kiện.
- Liên kết nội bộ và banner quảng bá.
- Feed hoặc API gửi cho đối tác tuyển dụng/sự kiện.
- Cache/CDN và dữ liệu có cấu trúc được render.

Không cập nhật riêng một lớp. Ví dụ, xóa nút ứng tuyển nhưng vẫn giữ `JobPosting` với hạn tương lai là trạng thái không nhất quán.

## 10. Quy trình vận hành khi hết hạn hoặc thay đổi lịch

### 10.1. Quy trình đóng một vị trí tuyển dụng

1. ATS xác nhận vị trí đã đóng hoặc hết hạn.
2. Dừng nhận hồ sơ và cập nhật trạng thái trong CMS.
3. Xác định trang có giá trị lưu trữ hay không.
4. Nếu giữ trang, hiển thị thông báo đóng và bỏ CTA ứng tuyển.
5. Gỡ `JobPosting` hoặc đặt `validThrough` về thời điểm quá khứ theo phương án đã chọn.
6. Bỏ vị trí khỏi danh sách đang tuyển và cập nhật sitemap/lastmod nếu phù hợp.
7. Nếu xóa trang, trả 404/410 hoặc redirect đến nội dung thay thế tương đương.
8. Kiểm tra URL thực tế, rendered HTML và JSON-LD sau khi cache cập nhật.
9. Theo dõi Search Console và công cụ tuyển dụng để xác nhận dữ liệu cũ được làm mới.

### 10.2. Quy trình thay đổi trạng thái sự kiện

1. Ban tổ chức phê duyệt thay đổi: hủy, hoãn, dời lịch, chuyển online hoặc kết thúc.
2. Cập nhật nguồn dữ liệu sự kiện và thông báo cho người đã đăng ký.
3. Chọn `eventStatus` và `eventAttendanceMode` phù hợp.
4. Cập nhật ngày, `previousStartDate`, địa điểm, VirtualLocation và offer nếu cần.
5. Sửa nội dung hiển thị để người dùng thấy cùng trạng thái.
6. Cập nhật lịch tổng hợp, sitemap và các liên kết liên quan.
7. Kiểm tra JSON-LD bằng công cụ phù hợp và URL thực tế.
8. Lưu thời điểm, người phê duyệt và bằng chứng xác nhận.

## 11. Kiểm định structured data

### 11.1. Kiểm tra JobPosting

- Trang chỉ mô tả một vị trí cụ thể.
- Chức danh và mô tả khớp nội dung.
- `hiringOrganization` là bên tuyển dụng thực tế.
- `datePosted` và `validThrough` chính xác.
- `jobLocation` hoặc cấu hình remote đúng với cách làm việc.
- `employmentType`, lương và mã vị trí không bị bịa.
- Vị trí đã đóng không còn được mô tả như đang tuyển.
- URL ứng tuyển thực sự hoạt động khi vị trí còn mở.

### 11.2. Kiểm tra Event

- Trang tập trung vào một sự kiện cụ thể.
- `startDate`/`endDate` đúng và có múi giờ.
- `eventStatus` phản ánh trạng thái thật.
- `eventAttendanceMode` khớp offline/online/mixed.
- Địa điểm và organizer chính xác.
- Offer/đăng ký phản ánh tình trạng vé thực tế.
- Sự kiện bị hủy/hoãn/dời lịch đã cập nhật đồng bộ.
- Sự kiện đã qua không còn được mô tả như sắp diễn ra.

### 11.3. Công cụ và theo dõi

- Dùng Rich Results Test để kiểm tra các tính năng Google hỗ trợ.
- Dùng Schema Markup Validator để kiểm tra vocabulary Schema.org.
- Dùng URL Inspection để xem khả năng crawl/index và dữ liệu Google nhìn thấy khi phù hợp.
- Theo dõi báo cáo Job posting hoặc Event enhancement trong Search Console nếu loại tính năng và property có báo cáo.
- Kiểm tra HTML/rendered page sau khi deploy, không chỉ kiểm tra JSON trong môi trường phát triển.

Markup hợp lệ không bảo đảm rich result xuất hiện. Google có thể không hiển thị nếu trang không đáp ứng chính sách, không còn phù hợp với truy vấn hoặc tính năng không được kích hoạt.

## 12. Những sai lầm thường gặp

- **Dùng JobPosting cho trang danh sách việc làm:** trang không tập trung vào một vị trí cụ thể.
- **Dùng Event cho hạn ứng tuyển:** deadline của một vị trí không biến nó thành sự kiện.
- **Dùng JobPosting cho ngày hội tuyển dụng:** ngày hội là Event; từng vị trí bên trong có trang riêng.
- **Dùng Event cho trang lịch tổng hợp:** gộp nhiều sự kiện thành một thực thể sai.
- **Để JobPosting sau khi đóng tuyển:** dữ liệu tìm kiếm tiếp tục mô tả cơ hội không còn tồn tại.
- **Đổi datePosted khi cập nhật nhỏ:** làm sai lịch sử đăng tuyển.
- **Đặt validThrough giả:** kéo dài vị trí không còn nhận hồ sơ.
- **Dùng TELECOMMUTE cho hybrid:** mô tả sai hình thức làm việc.
- **Ghi employmentType là REMOTE:** nhầm loại hợp đồng với nơi làm việc.
- **Khai báo tổ chức đăng tin là hiringOrganization:** sai bên tuyển dụng thực tế.
- **Dùng EventCancelled cho vé sold out:** nhầm trạng thái sự kiện với tình trạng vé.
- **Không cập nhật eventStatus khi hủy/hoãn:** trang và markup mâu thuẫn.
- **Đổi startDate khi hoãn chưa có lịch mới:** đưa ra ngày chưa được xác nhận.
- **Dời lịch nhưng quên previousStartDate:** mất thông tin ngày cũ cần thiết.
- **Giữ offer đăng ký sau khi sự kiện đã qua:** cho phép người dùng đi vào quy trình không còn hiệu lực.
- **Xóa URL mọi trang hết hạn:** bỏ mất giá trị lịch sử và liên kết còn hữu ích.
- **Redirect mọi URL cũ về trang chủ:** đích không tương đương với nhu cầu người dùng.
- **Chỉ sửa JSON-LD hoặc chỉ sửa giao diện:** tạo hai phiên bản trạng thái khác nhau.
- **Tin rằng Rich Results Test bảo đảm hiển thị:** công cụ kiểm tra không phải cam kết xuất hiện.

## 13. Checklist nghiệm thu

### Chọn type

- [ ] URL mô tả một vị trí cụ thể hay một sự kiện cụ thể?
- [ ] Trang chi tiết hay chỉ là danh sách/tổng hợp?
- [ ] `JobPosting` hoặc `Event` phản ánh đúng thực thể chính?
- [ ] Trang tuyển dụng sự kiện và từng vị trí có URL phù hợp riêng?

### JobPosting

- [ ] Trang chi tiết có chức danh, mô tả và cách ứng tuyển thực tế.
- [ ] `hiringOrganization` là bên tuyển dụng.
- [ ] `datePosted`, `validThrough` và `employmentType` đúng.
- [ ] Địa điểm hoặc thông tin remote/hybrid được mô tả chính xác.
- [ ] Lương, mã vị trí và các property khác có căn cứ.
- [ ] Vị trí đã đóng được gỡ markup hoặc đặt `validThrough` trong quá khứ.
- [ ] Trang lưu trữ hiển thị rõ đã đóng và không nhận hồ sơ.

### Event

- [ ] Trang tập trung vào một sự kiện và có URL riêng.
- [ ] Ngày, giờ, múi giờ và địa điểm chính xác.
- [ ] `eventStatus` và `eventAttendanceMode` khớp tình trạng.
- [ ] Hủy/hoãn/dời lịch/chuyển online được xử lý đúng.
- [ ] `previousStartDate` được cập nhật khi dời lịch theo yêu cầu.
- [ ] Offer và đăng ký không còn hoạt động khi đã đóng.
- [ ] Sự kiện đã qua không bị trình bày như sự kiện sắp diễn ra.

### URL, kỹ thuật và theo dõi

- [ ] Nội dung hiển thị và JSON-LD đồng nhất.
- [ ] Sitemap và trang danh sách phản ánh trạng thái mới.
- [ ] URL trả HTTP status phù hợp với việc giữ/xóa/thay thế.
- [ ] Không redirect đến trang không tương đương.
- [ ] Đã kiểm tra bằng Rich Results Test/Schema Markup Validator và URL Inspection phù hợp.
- [ ] Có quy trình đồng bộ từ ATS hoặc hệ thống quản lý sự kiện.
- [ ] Có người chịu trách nhiệm và log thay đổi trạng thái.

## Kết luận

Chọn `JobPosting` khi URL mô tả một vị trí tuyển dụng cụ thể đang nhận hồ sơ; chọn `Event` khi URL mô tả một sự kiện cụ thể có lịch và thông tin tham dự. Trang danh sách việc làm và lịch sự kiện cần được xử lý như trang tổng hợp, còn vị trí hoặc sự kiện chi tiết có URL và markup riêng. Khi đóng tuyển, gỡ `JobPosting` hoặc đặt `validThrough` trong quá khứ, đồng thời cập nhật nội dung và CTA. Khi sự kiện hủy, hoãn, dời lịch hoặc chuyển online, cập nhật `eventStatus`, ngày, địa điểm, hình thức tham dự và offer đồng bộ. Trang hết hạn có thể được giữ làm tư liệu nếu còn giá trị, nhưng structured data luôn phải mô tả đúng trạng thái hiện tại.
