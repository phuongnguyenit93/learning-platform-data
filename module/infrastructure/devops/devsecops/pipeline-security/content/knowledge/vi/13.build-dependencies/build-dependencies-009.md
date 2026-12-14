# Kiểm tra giấy phép và lỗ hổng theo chính sách của tổ chức

Mỗi dependency được đưa vào sản phẩm đều có thể mang theo nghĩa vụ giấy phép và rủi ro bảo mật. Một thư viện có lỗ hổng đã biết có thể tạo đường tấn công vào ứng dụng; một package có giấy phép không phù hợp có thể khiến tổ chức vi phạm điều kiện phân phối hoặc sử dụng. Các rủi ro này không chỉ nằm ở thư viện mà nhóm phát triển khai báo trực tiếp. Chúng còn xuất hiện trong dependency bắc cầu, plugin build, action CI, image nền, công cụ đóng gói và thành phần được vendoring vào repository.

Kiểm tra giấy phép và lỗ hổng (Software Composition Analysis - SCA) cần được tích hợp vào pipeline để xác định thành phần thực tế, đối chiếu dữ liệu giấy phép và lỗ hổng, áp dụng chính sách của tổ chức rồi lưu bằng chứng cho từng artifact. Một công cụ quét chỉ cung cấp dữ liệu và cảnh báo; quyết định cho phép, yêu cầu xem xét hay chặn phát hành phải dựa trên chính sách đã được phê duyệt, phạm vi sử dụng và bối cảnh của sản phẩm.

## 1. Hai nhóm rủi ro cần được đánh giá riêng

Giấy phép và lỗ hổng bảo mật đều liên quan đến dependency nhưng trả lời hai câu hỏi khác nhau:

- **Giấy phép:** Tổ chức có được phép sử dụng, sửa đổi, phân phối hoặc cung cấp thành phần này theo cách sản phẩm dự định sử dụng hay không? Có nghĩa vụ thông báo, giữ bản quyền, cung cấp mã nguồn hoặc đáp ứng điều kiện khác nào không?
- **Lỗ hổng:** Thành phần này có điểm yếu đã biết hoặc dấu hiệu rủi ro bảo mật nào, phiên bản đang dùng có bị ảnh hưởng không và điểm yếu đó có thể tác động đến sản phẩm trong bối cảnh thực tế ra sao?

Một package có thể không có lỗ hổng đã biết nhưng có giấy phép bị cấm theo chính sách. Ngược lại, một dependency có giấy phép được chấp thuận vẫn có thể chứa lỗ hổng nghiêm trọng. Không nên gộp hai kết quả thành một điểm số duy nhất mà không giữ được lý do riêng của từng quyết định.

| Trục đánh giá | Dữ liệu đầu vào | Kết quả chính sách có thể có |
|---|---|---|
| Giấy phép | License identifier, license expression, văn bản license, copyright notice, cách phân phối và sử dụng | Cho phép, cho phép kèm nghĩa vụ, cần review hoặc không được dùng |
| Lỗ hổng | Package URL, phiên bản, advisory, mức độ, trạng thái khai thác, khả năng ảnh hưởng và bản sửa | Cho phép có theo dõi, yêu cầu nâng cấp/giảm thiểu, cần chấp thuận ngoại lệ hoặc chặn |
| Nguồn và tính toàn vẹn | Registry, repository nguồn, checksum/digest, chữ ký, lockfile và provenance | Chấp nhận nguồn, yêu cầu xác minh hoặc từ chối thành phần không truy nguyên được |

Chính sách của tổ chức cần xác định ai có thẩm quyền quyết định cho từng trục. Nhóm bảo mật có thể quản lý ngưỡng lỗ hổng; nhóm pháp chế hoặc người phụ trách tuân thủ có thể xác định cách xử lý license; chủ sở hữu sản phẩm chịu trách nhiệm về quyết định đưa dependency vào sản phẩm. Pipeline thực thi các quy tắc đã được thống nhất, không tự diễn giải nghĩa vụ pháp lý từ một nhãn license đơn lẻ.

## 2. Xác định đầy đủ những thành phần cần quét

Phạm vi SCA phải bao gồm những gì thực sự tham gia vào quá trình build và sản phẩm cuối. Chỉ quét file khai báo dependency trực tiếp thường bỏ sót phần lớn chuỗi phụ thuộc.

Các nguồn thành phần cần xem xét:

- Dependency trực tiếp được khai báo trong manifest.
- Dependency bắc cầu được package manager giải quyết từ dependency trực tiếp.
- Dependency phát triển, kiểm thử và build, bao gồm compiler plugin, test framework và công cụ đóng gói.
- Thành phần được vendoring hoặc copy trực tiếp vào repository mà không đi qua package manager.
- Thư viện native, binary, runtime module và package được tải trong bước build.
- Base image, package hệ điều hành và thư viện trong container image.
- CI action, plugin, reusable workflow, build extension và tool được pipeline gọi.
- Thành phần được tải động hoặc lấy từ registry riêng trong lúc build.

Không phải mọi thành phần đều có cùng vai trò trong runtime. Một dependency chỉ dùng để test có thể không nằm trong sản phẩm phát hành, nhưng vẫn có thể thực thi trên runner và ảnh hưởng đến tính an toàn của pipeline. Chính sách nên phân loại dependency theo mục đích: runtime, build, test, development, tooling và CI. Việc phân loại giúp quyết định mức ưu tiên và nghĩa vụ phân phối, nhưng không nên bỏ qua thành phần chỉ vì nó không được đóng gói vào ứng dụng.

Một inventory tốt cần ghi được tên thành phần, hệ sinh thái, namespace, phiên bản, nguồn, quan hệ phụ thuộc, phạm vi sử dụng và artifact mà nó tham gia tạo ra. Với thành phần không nhận diện được, cần giữ trạng thái `unknown` để xử lý theo chính sách thay vì mặc định rằng nó không có license hoặc không có lỗ hổng.

## 3. Dùng lockfile và định danh ổn định để quét đúng phiên bản

Manifest thường khai báo dải phiên bản cho phép, còn lockfile ghi lại phiên bản cụ thể đã được giải quyết. Quét theo manifest mà không đối chiếu lockfile có thể không phản ánh chính xác dependency thực sự được build. Một lần build khác thời điểm có thể giải quyết ra phiên bản khác nếu không khóa phiên bản hoặc nguồn tải không ổn định.

Các thực hành nên áp dụng:

- Commit lockfile phù hợp với hệ sinh thái và cập nhật lockfile cùng thay đổi dependency.
- Dùng chế độ cài đặt tái lập từ lockfile, chẳng hạn chế độ frozen/locked khi package manager hỗ trợ.
- Ghi nhận checksum hoặc integrity metadata của package khi hệ sinh thái cung cấp.
- Không dùng wildcard hoặc tag thay đổi được cho dependency và action nhạy cảm.
- Ghi lại nguồn registry và repository; hạn chế việc package manager âm thầm chuyển sang nguồn không được phê duyệt.
- Quét dependency đã giải quyết và đối chiếu với thành phần thực tế trong artifact.

Lockfile giúp tái lập nhưng không tự chứng minh package an toàn hoặc có nguồn đáng tin. Một lockfile có thể khóa một phiên bản chứa lỗ hổng, package độc hại hoặc license không phù hợp. Cần kiểm tra cả phiên bản, digest, nguồn và policy.

## 4. Xác định giấy phép và hiểu đúng license expression

Thông tin giấy phép có thể đến từ trường metadata của package, file `LICENSE`, header bản quyền trong mã nguồn, manifest, SPDX identifier hoặc dữ liệu do scanner suy luận. Những nguồn này có thể không thống nhất. Một package có thể chứa nhiều thư mục với license khác nhau, có file không thuộc cùng license hoặc sử dụng ngoại lệ riêng.

Nên ưu tiên định danh theo SPDX khi upstream cung cấp chính xác. SPDX license expression biểu diễn các lựa chọn và kết hợp license bằng toán tử:

- `AND`: các license được kết hợp và nghĩa vụ liên quan có thể cùng áp dụng.
- `OR`: có nhiều lựa chọn cấp phép; người sử dụng có thể chọn một phương án theo điều kiện của license và cách phân phối.
- `WITH`: một ngoại lệ được áp dụng cho license đứng trước theo định danh ngoại lệ được công nhận.

Ví dụ minh họa:

```text
MIT
Apache-2.0
GPL-2.0-only WITH Classpath-exception-2.0
MIT OR Apache-2.0
GPL-3.0-only AND MIT
```

Các biểu thức trên chỉ minh họa cú pháp. Không suy ra rằng một package có thể tự do phân phối chỉ vì biểu thức chứa `OR`, hoặc một ngoại lệ luôn loại bỏ mọi nghĩa vụ. Cần xác định lựa chọn thực tế, cách thành phần được liên kết/tích hợp, cách sản phẩm được phân phối và chính sách tổ chức. Những trường hợp có diễn giải pháp lý phức tạp cần được chuyển cho người có thẩm quyền.

Không đồng nhất tên license hiển thị với SPDX identifier. Ví dụ, nhãn `GPLv2` có thể không nói rõ `only` hay `or later`; sự khác biệt có thể quan trọng. Một scanner có thể chuẩn hóa tên gần đúng, nhưng người review cần xác nhận văn bản license và metadata upstream khi quyết định có tác động lớn.

## 5. Xây dựng danh mục license theo chính sách tổ chức

Tổ chức nên duy trì danh mục license được chấp thuận và cách xử lý tương ứng. Danh mục này cần được quản lý tập trung, có chủ sở hữu, phiên bản, ngày hiệu lực và quy trình thay đổi. Không nên để mỗi repository tự định nghĩa một danh sách riêng không được kiểm soát.

Một mô hình phân loại tham khảo:

| Nhóm chính sách | Cách xử lý | Ví dụ về kết quả |
|---|---|---|
| Allowed | Được dùng khi metadata đầy đủ và không có điều kiện đặc biệt khác | Pipeline cho phép sau khi ghi nhận license |
| Allowed with obligations | Được dùng nếu thực hiện nghĩa vụ thông báo, giữ notice, cung cấp bản license hoặc điều kiện phân phối đã xác định | Tạo notice bundle và kiểm tra trước phát hành |
| Review required | Chưa thể tự động kết luận hoặc có điều kiện phụ thuộc cách sử dụng | Chặn release gate cho đến khi có quyết định được ghi nhận |
| Restricted/prohibited | Không được đưa vào sản phẩm hoặc phạm vi sử dụng đã xác định | Chặn merge hoặc phát hành theo policy |
| Unknown/unclassified | Không có dữ liệu đủ tin cậy để xác định | Yêu cầu bổ sung thông tin hoặc review; không tự động coi là allowed |

Danh mục thực tế phụ thuộc mô hình kinh doanh, sản phẩm, thị trường và nghĩa vụ hợp đồng. Một license có thể được phép trong công cụ nội bộ nhưng không được phép trong sản phẩm phân phối cho khách hàng. Một license có thể được chấp thuận nếu đáp ứng nghĩa vụ nhất định. Do đó, policy nên xét cả mục đích sử dụng, hình thức phân phối và loại sản phẩm, không chỉ tên license.

Các quy tắc cần được phiên bản hóa để có thể giải thích vì sao cùng một dependency được chấp thuận ở lần phát hành trước nhưng bị review ở lần sau. Thay đổi danh mục license cần có người phê duyệt và thông tin về ngày bắt đầu áp dụng.

## 6. Phân biệt license của package và license của từng file

Metadata package thường mô tả license chính, nhưng package có thể bao gồm tài liệu, font, dữ liệu, fixture, binary hoặc thư mục con có điều kiện riêng. Một repository vendoring mã nguồn có thể chỉ copy một phần thành phần; license của phần được copy có thể khác với license package tổng thể.

Khi scanner phát hiện license không rõ hoặc mâu thuẫn:

1. Kiểm tra trường license trong manifest và nguồn upstream.
2. Đọc file license thực tế được phân phối cùng package.
3. Xác định file hoặc thư mục nào thuộc thành phần được sử dụng.
4. Kiểm tra copyright notice, header và các ngoại lệ đi kèm.
5. Ghi nhận cách thành phần được sử dụng và phân phối.
6. Chuyển trường hợp chưa thể kết luận cho người phụ trách license.

Không nên tự động gán license của repository gốc cho mọi file được copy vào sản phẩm. Với mã vendored, hãy lưu nguồn, commit/version, license và các thay đổi đã thực hiện. Điều này giúp tái xác định nghĩa vụ khi cập nhật hoặc loại bỏ thành phần.

## 7. Thực hiện nghĩa vụ license trong artifact phát hành

Cho phép sử dụng dependency có thể đi kèm nghĩa vụ khi phân phối. Pipeline cần có cơ chế tạo và kiểm tra notice bundle, danh sách license hoặc văn bản cần kèm theo artifact theo policy. Việc tạo file notice chỉ là một phần; cần bảo đảm nội dung đầy đủ, đúng phiên bản và được đưa vào gói phát hành hoặc kênh phân phối phù hợp.

Quy trình có thể gồm:

- Thu thập license và copyright notice từ các dependency đã giải quyết.
- Chuẩn hóa tên, phiên bản, nguồn và license expression.
- Xử lý trùng lặp nhưng không làm mất notice riêng của từng thành phần.
- Xác định thành phần cần cung cấp văn bản license hoặc source offer theo chính sách đã được phê duyệt.
- Tạo `THIRD_PARTY_NOTICES`, thư mục license hoặc tài liệu tương đương theo cấu trúc sản phẩm.
- Kiểm tra artifact cuối có chứa các tài liệu cần thiết.
- Lưu báo cáo cùng phiên bản policy và danh sách thành phần đã đánh giá.

Ví dụ cấu trúc gói phát hành:

```text
release/
  bin/service
  licenses/
    THIRD_PARTY_NOTICES.txt
    Apache-2.0.txt
    MIT.txt
  sbom.spdx.json
  release-manifest.json
```

Đây là cấu trúc minh họa, không phải yêu cầu pháp lý áp dụng cho mọi dự án. Nội dung và vị trí notice cần được xác định theo license, hình thức phân phối và policy của tổ chức. Không tự động sao chép một file license chung cho mọi dependency nếu package có ngoại lệ hoặc notice riêng.

## 8. Phát hiện lỗ hổng theo định danh thành phần và phiên bản

Để đối chiếu advisory chính xác, scanner cần nhận diện được package và phiên bản. Tên package đơn thuần có thể trùng giữa hệ sinh thái hoặc namespace. Package URL (PURL), CPE khi phù hợp, ecosystem, namespace, version và digest giúp giảm nhầm lẫn.

Một bản ghi vulnerability hữu ích cần chứa:

- Định danh thành phần và phiên bản được phát hiện.
- Advisory/CVE/GHSA hoặc mã tham chiếu tương ứng.
- Dải phiên bản bị ảnh hưởng và phiên bản đã sửa nếu có.
- Mức độ nghiêm trọng và nguồn đánh giá.
- Điều kiện khai thác hoặc trạng thái khai thác đã biết.
- Đường dẫn phụ thuộc và vị trí thành phần trong artifact.
- Kết quả đánh giá khả năng ảnh hưởng đến sản phẩm.
- Biện pháp xử lý, người phụ trách và thời hạn.

Không nên chỉ so tên package với một danh sách CVE. Một advisory có thể chỉ ảnh hưởng một phiên bản, một cấu hình hoặc một tính năng nhất định. Ngược lại, package có thể bị nhận diện sai do tên gần giống. Hãy xác minh định danh, version range, ecosystem và nội dung advisory trước khi tạo quyết định chặn.

## 9. Đánh giá mức độ và khả năng khai thác trong bối cảnh thực tế

CVSS là một thước đo mức độ nghiêm trọng kỹ thuật theo các đặc tính của lỗ hổng. Nó hữu ích để sắp xếp ưu tiên nhưng không phản ánh đầy đủ khả năng khai thác trong môi trường cụ thể hoặc tác động đến tổ chức. Policy nên kết hợp nhiều tín hiệu:

- **CVSS severity/score:** mức độ nghiêm trọng theo hệ thống chấm điểm đã chọn.
- **Exploit availability:** có mã khai thác công khai hoặc bằng chứng khai thác thực tế hay không.
- **Known exploited status:** lỗ hổng có nằm trong danh mục đã được xác nhận đang bị khai thác hay không.
- **EPSS hoặc tín hiệu xác suất khai thác:** hỗ trợ ước lượng khả năng khai thác, không phải xác nhận chắc chắn.
- **Reachability:** thành phần hoặc hàm dễ bị ảnh hưởng có thể được gọi trong ứng dụng hay không.
- **Exposure:** chức năng dễ bị ảnh hưởng có thể được truy cập từ mạng, người dùng hoặc dữ liệu không tin cậy không.
- **Impact:** dữ liệu, dịch vụ và môi trường nào có thể bị ảnh hưởng.
- **Fix availability:** đã có phiên bản vá hoặc biện pháp giảm thiểu được xác nhận chưa.
- **Runtime/build scope:** dependency có nằm trong runtime artifact, chỉ dùng khi build hay chỉ phục vụ test.

Reachability analysis có thể giúp ưu tiên nhưng cũng có giới hạn: phân tích tĩnh có thể bỏ sót reflection, dynamic loading, plugin hoặc đường gọi được tạo lúc chạy. Không nên tự động bỏ qua lỗ hổng chỉ vì scanner không tìm thấy đường gọi. Nếu dùng reachability để điều chỉnh gate, cần ghi phương pháp, độ bao phủ và lý do chấp nhận rủi ro.

Một lỗ hổng nghiêm trọng trong dependency runtime được phơi lộ ra Internet có thể cần xử lý nhanh hơn lỗ hổng tương tự trong công cụ chỉ chạy trong môi trường build cô lập. Tuy nhiên, dependency build cũng có thể thực thi mã trên runner và tiếp cận secret. Policy cần xét cả tác động đến pipeline và sản phẩm.

## 10. Xác định gate theo giai đoạn pipeline

Không nhất thiết mọi kiểm tra phải chặn ở cùng một thời điểm. Các gate nên đặt ở điểm mà nhóm có thể xử lý kết quả hiệu quả, đồng thời ngăn dependency không phù hợp đi đến phát hành.

| Giai đoạn | Kiểm tra | Mục đích |
|---|---|---|
| Pull request | Dependency diff, license mới, advisory nghiêm trọng, nguồn package | Phát hiện sớm thay đổi có rủi ro trước khi hợp nhất |
| Resolve/build | Lockfile, dependency trực tiếp/bắc cầu, plugin và công cụ build | Đánh giá đúng phiên bản thực tế được dùng |
| Package/image | Thành phần thực sự có trong artifact, license notices, vulnerability scan | Phát hiện sai lệch giữa manifest và đầu ra |
| Trước release | Policy đầy đủ, ngoại lệ còn hiệu lực, SBOM, notice bundle và kết quả scan | Quyết định artifact có đủ điều kiện phát hành không |
| Trước deploy | Artifact digest đã được duyệt, trạng thái advisory mới và policy hiện hành | Bảo đảm đúng artifact được triển khai và rủi ro chưa thay đổi ngoài ngưỡng |
| Sau release | Theo dõi advisory mới, inventory artifact và ảnh hưởng của phiên bản đã phát hành | Đánh giá lại sản phẩm khi dữ liệu lỗ hổng thay đổi |

Quét ở pull request giúp phản hồi nhanh nhưng chưa đủ vì dependency có thể thay đổi trong lúc resolve hoặc build. Quét artifact cuối giúp xác nhận thành phần được đóng gói, còn theo dõi sau phát hành giúp phát hiện advisory mới xuất hiện sau ngày release. Các gate cần dùng chung định danh và digest để liên kết kết quả với đúng sản phẩm.

## 11. Chính sách chặn, cảnh báo và ngoại lệ

Gate cần phân biệt các mức quyết định để nhóm phát triển biết phải làm gì. Một cảnh báo không rõ chủ sở hữu hoặc không có hạn xử lý thường trở thành nợ bảo mật lâu dài.

Mô hình quyết định tham khảo:

| Kết quả | Điều kiện điển hình | Hành động pipeline |
|---|---|---|
| Pass | Không có vi phạm policy; inventory và metadata đủ tin cậy | Tiếp tục và lưu bằng chứng |
| Warn | Rủi ro thấp hoặc nghĩa vụ đã được xử lý nhưng cần theo dõi | Cho tiếp tục, tạo issue hoặc ghi nhận owner |
| Review | License chưa rõ, advisory cần đánh giá ngữ cảnh hoặc dữ liệu không đầy đủ | Dừng gate phát hành cho đến khi có quyết định được ghi nhận |
| Fail | License bị cấm, lỗ hổng vượt ngưỡng chặn hoặc nguồn không được phép | Chặn hợp nhất/phát hành theo policy |
| Error/Unknown | Scanner lỗi, dữ liệu advisory không tải được hoặc kết quả không xác định | Áp dụng chính sách lỗi đã định; không tự coi là pass |

Ngưỡng cụ thể phải do tổ chức quy định theo loại sản phẩm, môi trường và mức độ rủi ro. Ví dụ, tổ chức có thể chặn lỗ hổng nghiêm trọng có khai thác đã biết trong artifact production, đồng thời đặt thời hạn xử lý cho mức thấp hơn. Đây chỉ là cách thiết kế policy; không nên sao chép ngưỡng minh họa mà không đánh giá khả năng vận hành và yêu cầu của tổ chức.

Ngoại lệ cần có lý do, phạm vi package/version/advisory, artifact hoặc repository được áp dụng, người phê duyệt, biện pháp giảm thiểu, thời hạn hết hiệu lực và điều kiện xem xét lại. Không dùng một suppression toàn cục theo tên package nếu chỉ một phiên bản hoặc một đường sử dụng được đánh giá. Ngoại lệ hết hạn phải làm gate đánh giá lại.

## 12. Chính sách khi scanner hoặc nguồn dữ liệu không khả dụng

Nếu scanner không chạy, nguồn advisory không truy cập được hoặc không tạo được inventory, pipeline không có đủ bằng chứng để kết luận dependency đạt policy. Trạng thái này khác với kết quả pass.

Tổ chức cần quy định theo mức độ quan trọng:

- Với release production hoặc artifact có rủi ro cao, có thể yêu cầu fail-closed khi không có kết quả bắt buộc.
- Với nhánh phát triển, có thể cho phép tiếp tục trong thời gian ngắn nếu tạo cảnh báo, lưu run ID và yêu cầu chạy bù trước gate phát hành.
- Với quy trình khẩn cấp, cần người có thẩm quyền chấp thuận, phạm vi hẹp, thời hạn rõ và kiểm tra bù sau đó.
- Không cache kết quả scan cũ rồi coi là hiện hành nếu dependency, artifact hoặc dữ liệu advisory đã thay đổi.
- Ghi rõ scanner version, feed timestamp, policy version và trạng thái dữ liệu để giải thích quyết định.

Không cấu hình kiểu “không có kết quả thì coi như sạch”. Một lỗi hạ tầng có thể khiến kiểm soát bảo mật biến mất mà pipeline vẫn báo thành công. Nếu cần chế độ suy giảm, phải được định nghĩa như một trạng thái riêng và có điều kiện sử dụng rõ ràng.

## 13. Quản lý false positive, false negative và dữ liệu thiếu

SCA dựa trên dữ liệu package, advisory và quy tắc nhận diện. Có thể xảy ra false positive khi package bị nhận diện nhầm, version không thuộc dải ảnh hưởng hoặc scanner suy luận license sai. False negative có thể xảy ra khi dependency không được phát hiện, binary không có metadata, package nội bộ không có advisory feed hoặc scanner chưa cập nhật dữ liệu.

Khi đánh giá cảnh báo:

1. Xác minh package identity, ecosystem, namespace, version và digest.
2. Đọc advisory hoặc license source gốc, không chỉ dựa vào mô tả tóm tắt của scanner.
3. Kiểm tra đường phụ thuộc và vị trí trong artifact.
4. Xác định điều kiện ảnh hưởng, cách sử dụng và khả năng khai thác.
5. Ghi rõ kết luận, bằng chứng, người đánh giá và thời hạn xem lại.

Không xóa cảnh báo khỏi hệ thống chỉ vì nhóm phát triển cho rằng không bị ảnh hưởng. Dùng suppression có phạm vi và lý do, để kết quả vẫn có thể kiểm toán. Nếu scanner không nhận diện được package, cần bổ sung metadata hoặc đánh giá thủ công; không biến `unknown` thành `no vulnerability`.

## 14. Ví dụ policy-as-code cho dependency gate

Policy-as-code giúp thực thi quy tắc thống nhất trên nhiều repository. Ví dụ dưới đây là pseudocode mô tả dữ liệu và quyết định; không phải schema của một scanner cụ thể.

```yaml
policy:
  version: "2026-01"
  license:
    allowed:
      - MIT
      - Apache-2.0
    allowed_with_obligations:
      - BSD-3-Clause
    review_required:
      - GPL-3.0-only
    prohibited:
      - LicenseRef-Company-Prohibited
    unknown: review

  vulnerability:
    block_when:
      - severity: critical
        scope: release-artifact
      - known_exploited: true
        scope: production
    review_when:
      - severity: high
        fix_available: false
    require_owner_and_due_date: true

  exceptions:
    require_approver: true
    require_expiry: true
    scope_to_component_version_and_finding: true
```

Đây là ví dụ để minh họa cách tách license policy, vulnerability policy và exception policy. Danh sách license và ngưỡng vulnerability phải do tổ chức phê duyệt; các giá trị trên không phải khuyến nghị pháp lý hoặc ngưỡng chung cho mọi môi trường. Khi triển khai, parser cần kiểm tra schema, policy phải được version hóa và thay đổi phải qua review.

Một pipeline có thể xử lý kết quả theo logic sau:

```text
inventory = resolve_components(lockfiles, build_outputs)
sbom = generate_sbom(inventory)
license_findings = identify_licenses(inventory)
vulnerability_findings = match_advisories(inventory)

license_decision = evaluate_license_policy(license_findings, policy.version)
vulnerability_decision = evaluate_vulnerability_policy(
    vulnerability_findings,
    artifact_context,
    policy.version
)

if inventory.is_incomplete or scanner.status != "success":
    decision = "UNKNOWN"
else:
    decision = combine_without_hiding_reasons(
        license_decision,
        vulnerability_decision
    )

record(sbom, findings, decision, policy.version, scanner.version)
if decision in ["FAIL", "REVIEW", "UNKNOWN"] and release_gate_requires_pass:
    stop_release()
```

Điểm quan trọng là giữ riêng lý do license và vulnerability trong kết quả. Hàm tổng hợp không nên làm mất thông tin thành phần nào vi phạm điều kiện nào. Trạng thái inventory thiếu hoặc scanner lỗi phải được thể hiện rõ để pipeline không nhầm lẫn với pass.

## 15. Liên kết kết quả scan với SBOM và artifact digest

SBOM (Software Bill of Materials) ghi nhận thành phần có trong một sản phẩm hoặc artifact. SBOM có thể dùng định dạng như SPDX hoặc CycloneDX. Nó giúp truy vấn ảnh hưởng khi có advisory mới, nhưng chỉ hữu ích nếu gắn với đúng artifact và phản ánh đủ thành phần.

Pipeline nên:

- Tạo SBOM từ dependency đã giải quyết và/hoặc artifact thực tế.
- Ghi phiên bản công cụ, thời điểm tạo, nguồn dữ liệu và phạm vi quét.
- Bao gồm định danh package, version, quan hệ phụ thuộc và thông tin license khi có.
- Gắn SBOM với artifact digest, build run, commit và provenance.
- Quét lại artifact cuối để phát hiện thành phần không xuất hiện trong lockfile.
- Lưu kết quả policy cùng digest, thay vì chỉ lưu một báo cáo không liên kết với file cụ thể.
- Bảo vệ SBOM và report khỏi bị thay đổi sau khi gate hoàn tất.

SBOM không phải chứng nhận an toàn, cũng không tự chứng minh mọi dependency đã được nhận diện. Thành phần động, file vendored hoặc binary không có metadata có thể bị bỏ sót. Cần ghi phạm vi và giới hạn của quá trình tạo SBOM.

Khi artifact được quảng bá qua nhiều môi trường, dùng cùng digest và cùng kết quả policy. Nếu artifact được rebuild, thay dependency hoặc thay nội dung, digest thay đổi và cần chạy lại kiểm tra tương ứng. Không dùng kết quả scan của một build để phê duyệt một artifact khác chỉ vì cùng tên version hoặc tag.

## 16. Theo dõi lỗ hổng mới sau khi phát hành

Một artifact đạt gate hôm nay vẫn có thể bị ảnh hưởng bởi advisory công bố ngày mai. Do đó, kiểm tra tại build-time phải được nối với inventory phát hành và quy trình theo dõi liên tục.

Quy trình hậu phát hành nên:

1. Lưu SBOM và digest cho mỗi phiên bản đã phát hành.
2. Theo dõi advisory mới từ các nguồn dữ liệu phù hợp với hệ sinh thái sử dụng.
3. Đối chiếu package/version trong advisory với SBOM của artifact đang được triển khai hoặc còn được hỗ trợ.
4. Đánh giá phạm vi, khả năng khai thác, exposure và bản sửa.
5. Tạo ticket hoặc sự cố theo mức độ, chỉ định owner và thời hạn.
6. Cập nhật dependency, build lại artifact và chạy lại gate khi cần.
7. Ghi nhận artifact cũ đã được thay thế, thu hồi hoặc tiếp tục được dùng theo ngoại lệ có thời hạn.

Không chỉ theo dõi branch mới nhất. Các phiên bản cũ có thể vẫn đang chạy ở production hoặc khách hàng chưa nâng cấp. SBOM theo từng digest giúp xác định chính xác artifact nào chứa dependency bị ảnh hưởng.

## 17. Quản lý dependency nội bộ và nguồn không công khai

Tổ chức có thể dùng package nội bộ, fork dependency hoặc bản vá riêng. Scanner công khai có thể không nhận diện được các thành phần này hoặc không có thông tin license/advisory đầy đủ. Cần duy trì metadata nội bộ gồm owner, nguồn upstream, version/fork base, thay đổi, license, quy trình cập nhật và người chịu trách nhiệm.

Với package nội bộ:

- Định danh namespace và repository nội bộ rõ ràng để tránh nhầm với package công khai cùng tên.
- Quét dependency bên trong package, không chỉ package wrapper.
- Ghi nhận license của mã upstream và phần sửa đổi nội bộ.
- Theo dõi advisory của upstream và đánh giá xem fork có chứa mã bị ảnh hưởng không.
- Ghim digest/version và bảo vệ quyền publish vào registry nội bộ.
- Không coi registry nội bộ là đáng tin tuyệt đối; kiểm tra quyền ghi, provenance và quy trình review.

Với package tải từ URL hoặc Git reference, cần khóa commit hoặc digest cụ thể, xác minh nguồn và lưu metadata. Dependency không có version ổn định hoặc không có thông tin license cần được xử lý theo nhóm unknown/review của policy.

## 18. Bảo vệ scanner, dữ liệu và chính sách

Kết quả SCA chỉ đáng tin trong phạm vi chất lượng scanner, feed và policy. Công cụ scanner, database advisory và file policy đều là thành phần quan trọng của pipeline. Nếu chúng có thể bị sửa bởi job không tin cậy, kẻ tấn công có thể làm mất cảnh báo hoặc thay đổi ngưỡng gate.

Các biện pháp:

- Ghim phiên bản scanner hoặc kiểm soát cập nhật theo quy trình.
- Cập nhật advisory feed có xác minh nguồn và ghi thời điểm dữ liệu.
- Lưu policy trong repository được bảo vệ hoặc dịch vụ policy có kiểm soát thay đổi.
- Review mọi thay đổi làm mềm ngưỡng, thêm license vào allowlist hoặc tạo suppression.
- Không để job pull request ghi đè database, policy hoặc kết quả scan dùng cho release.
- Giữ log quyết định và báo cáo ở kho có quyền ghi hạn chế.
- Tách quyền quản trị scanner/policy khỏi quyền build thông thường.
- Kiểm tra scanner version và policy version khi phân tích sự cố hoặc so sánh các lần build.

Nếu scanner chạy dưới dạng dịch vụ, xác thực API và giới hạn quyền upload/download. Không gửi source code hoặc metadata nhạy cảm đến dịch vụ ngoài phạm vi tổ chức cho phép. Cần xác định dữ liệu nào được gửi, nơi lưu, thời hạn và quyền truy cập.

## 19. Quy trình xử lý khi dependency vi phạm policy

Khi gate phát hiện license không phù hợp hoặc lỗ hổng vượt ngưỡng, pipeline cần tạo kết quả đủ chi tiết để nhóm phát triển xử lý. Một thông báo chung như “SCA failed” không cho biết thành phần nào cần thay thế.

Quy trình đề xuất:

1. Xác định package, version, dependency path và artifact liên quan.
2. Phân loại finding là license, vulnerability, source/provenance hay dữ liệu không đầy đủ.
3. Đối chiếu với policy version đang áp dụng và kiểm tra có exception hợp lệ không.
4. Đề xuất bản nâng cấp, thay thế, loại bỏ hoặc biện pháp giảm thiểu đã được xác nhận.
5. Chỉ định owner và thời hạn xử lý theo mức độ.
6. Nếu cần ngoại lệ, thu thập lý do, phạm vi, approver, thời hạn và biện pháp bù trừ.
7. Chạy lại scan trên dependency/artifact mới và xác minh finding đã được xử lý.
8. Lưu quyết định, digest, policy version và kết quả cuối cùng.

Không nên chỉ bỏ qua package hoặc tắt scanner để unblock build. Nếu cần tiếp tục công việc phát triển, có thể cho phép nhánh thử nghiệm chạy với trạng thái review theo policy; gate phát hành vẫn phải yêu cầu quyết định hợp lệ trước khi đưa artifact đến người dùng.

## 20. Chỉ số vận hành và cải tiến chính sách

Đo lường nên phản ánh mức bao phủ và thời gian xử lý, không chỉ đếm số lượng finding. Một số chỉ số hữu ích:

- Tỷ lệ repository có lockfile và quét dependency trực tiếp/bắc cầu.
- Tỷ lệ artifact phát hành có SBOM gắn với digest.
- Tỷ lệ dependency có license được nhận diện và phân loại.
- Số package có license unknown hoặc cần review còn tồn đọng.
- Số lỗ hổng vượt ngưỡng theo mức độ, trạng thái khai thác và phạm vi runtime.
- Thời gian trung vị từ khi advisory được phát hiện đến khi có quyết định hoặc bản sửa.
- Tỷ lệ ngoại lệ có owner, approver và thời hạn hợp lệ.
- Tỷ lệ release có kết quả scan gắn đúng artifact digest và policy version.
- Tỷ lệ artifact đang triển khai được đối chiếu với advisory mới.

Không đặt mục tiêu đơn giản là giảm số finding bằng cách tăng suppression. Theo dõi số ngoại lệ, tuổi của ngoại lệ và tỷ lệ finding được xác minh sẽ giúp nhận biết khi gate đang bị làm mềm quá mức. Chính sách cần được rà soát định kỳ cùng nhóm phát triển, bảo mật, pháp chế và chủ sở hữu sản phẩm để cân bằng rủi ro với khả năng vận hành.

## 21. Checklist trước khi cho phép dependency đi vào release

Trước khi phát hành artifact, hãy xác nhận:

- [ ] Inventory bao gồm dependency trực tiếp, bắc cầu, build/test, vendored và thành phần trong artifact/image.
- [ ] Lockfile và nguồn package được kiểm soát; phiên bản/digest có thể truy nguyên.
- [ ] License được xác định từ metadata và nguồn upstream; expression được diễn giải đúng.
- [ ] License unknown, restricted hoặc cần nghĩa vụ đã được xử lý theo policy và có quyết định được ghi nhận.
- [ ] Notice/license bundle được tạo và có mặt trong gói phát hành khi policy yêu cầu.
- [ ] Vulnerability được đối chiếu theo package identity, ecosystem và version range chính xác.
- [ ] Đánh giá severity có xét exploitability, exposure, reachability, impact và fix availability theo policy.
- [ ] Ngoại lệ có phạm vi cụ thể, approver, biện pháp giảm thiểu và ngày hết hạn.
- [ ] Scanner/feed hoạt động; phiên bản công cụ, thời điểm dữ liệu và policy version được ghi lại.
- [ ] SBOM phản ánh artifact thực tế và gắn với digest, commit, run và provenance.
- [ ] Artifact cuối đã được quét; kết quả scan thuộc đúng digest sẽ phát hành.
- [ ] Không có trạng thái unknown hoặc scanner error bị chuyển thành pass mặc định.
- [ ] Có quy trình theo dõi advisory mới sau khi artifact được phát hành.

## 22. Nguyên tắc áp dụng

Hãy kiểm tra giấy phép và lỗ hổng như hai trục chính sách riêng biệt nhưng cùng gắn với inventory dependency và artifact. Xác định đầy đủ dependency trực tiếp, bắc cầu, build/test, vendored, plugin và thành phần trong image; khóa phiên bản và nguồn; nhận diện license theo metadata và văn bản thực tế; đối chiếu advisory theo package identity cùng version range; rồi đánh giá rủi ro trong bối cảnh sản phẩm.

Pipeline cần đưa ra trạng thái pass, warn, review, fail hoặc unknown theo policy đã được phê duyệt. Mọi ngoại lệ phải có phạm vi, người chịu trách nhiệm và thời hạn. SBOM, kết quả scan, license notice, provenance và quyết định gate phải gắn với artifact digest cụ thể để có thể kiểm toán và đánh giá lại khi chính sách hoặc dữ liệu lỗ hổng thay đổi.
