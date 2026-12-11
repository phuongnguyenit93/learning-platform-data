# Xác định phiên bản phần mềm và phạm vi được kiểm tra

Một kết quả kiểm thử chỉ có ý nghĩa khi biết chính xác **phần mềm nào đã được kiểm tra** và **những nội dung nào nằm trong phạm vi kiểm thử**. Cùng một bộ test có thể cho kết quả khác nhau giữa hai bản build, giữa hai cấu hình hoặc giữa hai môi trường. Nếu nhóm chỉ ghi “đã kiểm thử bản 3.12” mà không xác định build, artifact và cấu hình thực tế, người khác khó tái lập kết quả hoặc xác định liệu lỗi mới có xuất hiện sau một thay đổi hay không.

Trong một đợt kiểm thử, cần thiết lập một đường cơ sở (baseline) gồm phiên bản phần mềm, artifact được triển khai, cấu hình liên quan, môi trường và phạm vi kiểm thử đã thống nhất. Đường cơ sở này giúp nhóm thực thi, phân tích lỗi, quản lý defect và quyết định kiểm thử hồi quy dựa trên cùng một đối tượng.

## 1. Phân biệt phiên bản phát hành, build và artifact

Các nhãn phiên bản thường được dùng thay thế cho nhau trong trao đổi hằng ngày, nhưng chúng mô tả những thông tin khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ thông tin cần ghi |
|---|---|---|
| Phiên bản sản phẩm (release version) | Nhãn thể hiện dòng phát hành hoặc mức thay đổi mà người dùng nhận biết | `3.12.0`, `3.12.0-rc.1` |
| Build ID | Định danh một lần tạo bản build trong CI | `build-1842` |
| Source revision | Commit hoặc revision dùng để tạo build | Git commit SHA, tag hoặc revision ID |
| Artifact | Gói cài đặt, binary, image hoặc gói triển khai được tạo ra | Tên gói, repository, image tag |
| Artifact digest | Dấu kiểm tra nội dung artifact, giúp phân biệt hai artifact dù có thể dùng cùng một tag | SHA-256 digest |
| Cấu hình chạy | Các thiết lập làm thay đổi hành vi của phần mềm khi chạy | Config profile, feature flag, biến cấu hình, schema cơ sở dữ liệu |

Phiên bản phát hành trả lời câu hỏi “đây là dòng phát hành nào?”. Build ID và source revision cho biết “nó được tạo từ lần build và mã nguồn nào?”. Artifact digest xác nhận “gói thực tế là gói nào?”. Cấu hình chạy cho biết “gói đó đang hoạt động với những thiết lập nào?”.

Vì vậy, chỉ ghi nhãn phiên bản như `3.12.0` thường chưa đủ. Hai build có thể cùng mang nhãn đó nhưng được tạo từ hai commit khác nhau; một image tag có thể bị đẩy lại; hoặc cùng một artifact có thể hoạt động khác nhau khi feature flag hay schema thay đổi. Với dự án dùng Semantic Versioning, có thể ghi phiên bản theo dạng `MAJOR.MINOR.PATCH` và nhãn tiền phát hành như `-rc.1`, nhưng cần tuân theo quy ước phát hành thực tế của dự án.

## 2. Xác định chính xác đối tượng được kiểm thử

Trước khi chạy test, người phụ trách cần xác định bản build được nhóm phát triển hoặc pipeline phát hành bàn giao. Thông tin nên lấy từ nguồn có thể truy vết như bản ghi pipeline, kho artifact, manifest triển khai hoặc hệ thống quản lý release. Không nên suy ra phiên bản đang chạy chỉ từ tên nhánh hay tên tag.

Quy trình xác định đối tượng kiểm thử có thể thực hiện theo các bước sau:

1. **Chọn release candidate hoặc build mục tiêu.** Ghi phiên bản phát hành, Build ID, source revision và thời điểm tạo build. Nếu kiểm thử một bản vá, cần xác định đó là build mới nào và thay đổi nào đã được đưa vào.
2. **Định danh artifact.** Ghi tên gói hoặc image, vị trí trong artifact repository và digest nếu có. Với container, ưu tiên ghi image digest bên cạnh tag vì tag có thể được cập nhật để trỏ sang nội dung khác.
3. **Ghi nhận thành phần phụ thuộc có ảnh hưởng.** Với hệ thống nhiều dịch vụ, ghi phiên bản của các dịch vụ hoặc adapter liên quan đến luồng đang kiểm thử. Khi phù hợp, lưu cả phiên bản thư viện, runtime, base image hoặc lockfile được dùng để tạo build.
4. **Ghi cấu hình làm thay đổi hành vi.** Ghi config profile, feature flag, biến cấu hình quan trọng, phiên bản schema và migration đã áp dụng. Không đưa bí mật như mật khẩu, token hoặc khóa riêng vào hồ sơ kiểm thử; chỉ ghi tên cấu hình hoặc tham chiếu an toàn.
5. **Xác minh bản đã triển khai.** Đối chiếu bản ghi triển khai với artifact đã chọn. Có thể kiểm tra version endpoint, thông tin image đang chạy, deployment record hoặc metadata của tiến trình. Việc triển khai thành công chưa tự chứng minh môi trường đang chạy đúng artifact mục tiêu.
6. **Khóa đường cơ sở cho lần chạy.** Gắn các thông tin trên với một Test Run ID hoặc Execution ID. Nếu artifact hoặc cấu hình thay đổi, cập nhật baseline và xác định lại phạm vi ảnh hưởng trước khi tiếp tục.

Ví dụ dưới đây minh họa một manifest tối giản. Các giá trị chỉ là dữ liệu mẫu; nhóm cần dùng định danh thực tế của dự án.

```yaml
test_run:
  run_id: "QA-2026-041"
  target:
    product: "commerce-api"
    release_version: "3.12.0-rc.1"
    build_id: "build-1842"
    source_commit: "7f3c2a1"
    artifact:
      repository: "registry.example.internal/commerce-api"
      digest: "sha256:<artifact-digest>"
  deployment:
    environment: "staging"
    deployed_at: "2026-12-11T08:30:00+07:00"
    config_profile: "staging"
    database_schema: "2026.12.04"
    feature_flags:
      new_coupon_engine: true
  dependencies:
    payment_adapter: "5.4.1"
```

Manifest không cần chứa mọi thiết lập của hệ thống. Nó cần đủ thông tin để một người khác xác định lại artifact, môi trường và những cấu hình có thể làm thay đổi kết quả. Các giá trị nhạy cảm nên được thay bằng tên tham chiếu đến secret store hoặc hệ thống quản lý cấu hình được cấp quyền.

## 3. Xác định phạm vi kiểm thử từ thay đổi và rủi ro

Phạm vi kiểm thử mô tả phần nào của sản phẩm sẽ được kiểm tra trong đợt hiện tại, ở mức sâu đến đâu và bằng loại kiểm thử nào. Phạm vi cần được xác định từ mục tiêu phát hành, yêu cầu thay đổi, phân tích tác động và rủi ro. Chỉ kiểm thử các màn hình hoặc module vừa sửa có thể bỏ sót lỗi lan sang luồng phụ thuộc; ngược lại, kiểm thử toàn bộ hệ thống ở cùng một mức độ trong mọi lần phát hành có thể tốn thời gian mà không cải thiện tương xứng mức bảo đảm.

Có thể xác định phạm vi theo trình tự sau:

### 3.1. Thu thập đầu vào

Tập hợp các thông tin liên quan đến build mục tiêu: yêu cầu mới, bug fix, pull request hoặc change request, danh sách module thay đổi, ghi chú phát hành, thay đổi API, migration dữ liệu, thay đổi dependency và cấu hình. Với thay đổi chưa có tài liệu đầy đủ, cần làm rõ với người phụ trách trước khi chốt phạm vi.

### 3.2. Phân tích tác động

Lần theo quan hệ giữa thành phần thay đổi và các luồng sử dụng nó. Xem xét ít nhất:

- Chức năng hoặc thành phần được sửa trực tiếp.
- Dữ liệu đầu vào, dữ liệu lưu trữ và kết quả đầu ra có thể bị ảnh hưởng.
- API, dịch vụ, hàng đợi, tác vụ nền hoặc hệ thống bên ngoài có tương tác với thành phần đó.
- Luồng nghiệp vụ phụ thuộc, quyền truy cập và vai trò người dùng liên quan.
- Nền tảng, trình duyệt, thiết bị hoặc cấu hình triển khai có thể làm hành vi khác đi.
- Các khu vực từng có defect nghiêm trọng hoặc có mức độ ảnh hưởng cao nếu xảy ra lỗi.

Phân tích tác động cần chỉ ra được lý do cho từng khu vực được đưa vào phạm vi. Nếu không có đủ thông tin để loại trừ một thành phần phụ thuộc, hãy ghi nhận giả định và yêu cầu xác minh thay vì mặc nhiên xem thành phần đó không bị ảnh hưởng.

### 3.3. Chọn nội dung và mức kiểm thử

Với từng khu vực bị ảnh hưởng, quyết định loại kiểm thử phù hợp. Ví dụ: smoke test để xác nhận bản triển khai có thể sử dụng; kiểm thử chức năng để xác minh yêu cầu; kiểm thử tích hợp cho ranh giới giữa các dịch vụ; kiểm thử hồi quy cho luồng hiện có; hoặc kiểm thử hiệu năng, bảo mật và tương thích khi thay đổi tạo ra rủi ro tương ứng. Không phải mọi đợt phát hành đều cần tất cả loại kiểm thử, nhưng quyết định bỏ qua một loại kiểm thử quan trọng cần có lý do và người chấp nhận rủi ro.

### 3.4. Ghi rõ nội dung ngoài phạm vi

Ghi các khu vực không kiểm thử, lý do loại trừ, giả định liên quan và rủi ro còn lại. “Không thay đổi” không tự động đồng nghĩa với “không bị ảnh hưởng”. Chỉ đưa một khu vực ra ngoài phạm vi khi phân tích tác động cho thấy mối liên hệ đủ thấp hoặc khi có người có thẩm quyền chấp nhận rủi ro đó.

## 4. Biểu diễn phạm vi bằng ma trận

Ma trận phạm vi giúp người viết test, người thực thi và người phê duyệt hiểu cùng một cách về nội dung cần kiểm tra. Một ma trận thực tế có thể gồm khu vực, quyết định phạm vi, lý do, loại kiểm thử và bằng chứng dự kiến.

Ví dụ: một bản phát hành thay đổi cách tính mã giảm giá trong hệ thống thương mại điện tử.

| Khu vực | Phạm vi | Lý do và nội dung cần xác minh |
|---|---|---|
| Áp dụng mã giảm giá | Trong phạm vi | Thành phần thay đổi trực tiếp; kiểm tra điều kiện hợp lệ, giới hạn sử dụng, thời hạn và giá trị giảm |
| Tổng tiền giỏ hàng và đơn hàng | Trong phạm vi | Phụ thuộc vào kết quả tính giảm giá; kiểm tra số tiền, thuế, phí và làm tròn |
| Chuyển sang thanh toán | Trong phạm vi | Cần xác nhận số tiền gửi sang cổng thanh toán khớp với đơn hàng sau giảm giá |
| Hoàn tiền hoặc hủy đơn | Trong phạm vi có mục tiêu | Kiểm tra cách tính số tiền hoàn khi đơn hàng đã dùng mã giảm giá |
| Báo cáo quản trị không liên quan | Ngoài phạm vi có điều kiện | Chỉ loại trừ khi phân tích tác động xác nhận không dùng chung logic tính giá hoặc dữ liệu bị thay đổi; ghi rõ rủi ro còn lại |

Phạm vi có thể được chia nhỏ theo yêu cầu, module, luồng nghiệp vụ, nền tảng hoặc loại kiểm thử. Với từng mục trong phạm vi, nên liên kết đến requirement, ticket, test case và kết quả thực thi. Nhờ vậy, khi một yêu cầu thay đổi hoặc một test thất bại, nhóm có thể xác định nhanh phần nào của phạm vi cần xem xét lại.

## 5. Xác định điều kiện bắt đầu và hoàn tất

Trước khi thực thi, nhóm nên thống nhất các điều kiện đầu vào để tránh chạy test trên một đối tượng chưa rõ ràng. Những điều kiện thường gặp gồm:

- Build và artifact đã được định danh; bản triển khai trong môi trường kiểm thử đã được xác minh.
- Phạm vi trong và ngoài kiểm thử đã được ghi nhận, có người chịu trách nhiệm xác nhận các ngoại lệ quan trọng.
- Môi trường, cấu hình, feature flag và phiên bản schema cần thiết đã sẵn sàng.
- Dữ liệu kiểm thử và tài khoản cần thiết đã được chuẩn bị, có thể sử dụng an toàn và có thể tái lập.
- Test case và tiêu chí chấp nhận đã được liên kết với các yêu cầu thuộc phạm vi.

Điều kiện hoàn tất cần phản ánh mục tiêu của đợt kiểm thử: các test bắt buộc đã có kết quả; lỗi nghiêm trọng đã được phân loại và xử lý theo quy trình; các test bị chặn hoặc không chạy được đã được ghi nhận; ngoại lệ và rủi ro còn lại có người chấp nhận. Không nên kết luận đạt chỉ dựa trên tỷ lệ test pass nếu các luồng rủi ro cao chưa được chạy hoặc có test bị bỏ qua mà không giải thích.

## 6. Xử lý khi phiên bản hoặc phạm vi thay đổi giữa đợt kiểm thử

Trong thực tế, nhóm có thể nhận build mới sau khi đã bắt đầu kiểm thử. Build mới phải được xem là một đối tượng kiểm thử có định danh riêng, kể cả khi chỉ sửa một lỗi nhỏ hoặc vẫn dùng cùng phiên bản phát hành.

Khi có thay đổi, thực hiện các việc sau:

1. Ghi nhận Build ID, source revision, artifact digest và cấu hình mới; tạo Test Run ID mới hoặc một lần thực thi mới theo quy ước của công cụ.
2. So sánh thay đổi giữa baseline cũ và mới, bao gồm mã nguồn, dependency, schema, cấu hình và feature flag.
3. Đánh giá lại các test bị ảnh hưởng trực tiếp, các luồng phụ thuộc và mức kiểm thử hồi quy cần thiết.
4. Đánh dấu rõ kết quả nào thuộc build cũ và kết quả nào thuộc build mới. Không gộp chúng thành một báo cáo duy nhất mà không giữ thông tin nguồn.
5. Cập nhật phạm vi, tiêu chí và người phê duyệt nếu thay đổi làm phát sinh hoặc loại bỏ rủi ro.

Ví dụ, nếu nhóm đã kiểm thử `3.12.0-rc.1` rồi nhận `3.12.0-rc.2` để sửa lỗi tính giảm giá, kết quả của `rc.1` vẫn có giá trị lịch sử cho build đó. Tuy nhiên, các test liên quan đến tính giá, tổng đơn hàng và thanh toán cần được chạy lại trên `rc.2`; phạm vi hồi quy rộng hơn tùy thuộc vào tác động của bản sửa. Báo cáo cuối cùng phải cho biết quyết định phát hành dựa trên build nào.

Nếu chỉ cấu hình hoặc feature flag thay đổi mà artifact không đổi, vẫn cần ghi nhận cấu hình mới và đánh giá tác động. Một kết quả kiểm thử với flag tắt không chứng minh chức năng hoạt động đúng khi flag bật. Tương tự, nếu môi trường vô tình được triển khai lại bằng artifact khác, các kết quả từ thời điểm đó phải được rà soát theo đúng baseline thực tế.

## 7. Luồng công việc đề xuất

```mermaid
flowchart TD
    A[Nhận yêu cầu và build mục tiêu] --> B[Định danh source, build và artifact]
    B --> C[Xác minh artifact đã triển khai]
    C --> D[Ghi cấu hình, môi trường và dependency]
    D --> E[Phân tích thay đổi và rủi ro]
    E --> F[Chốt phạm vi trong và ngoài kiểm thử]
    F --> G[Liên kết yêu cầu, test case và tiêu chí]
    G --> H[Tạo baseline và Test Run ID]
    H --> I[Thực thi và lưu bằng chứng]
    I --> J{Build hoặc phạm vi thay đổi?}
    J -- Không --> K[Phân tích kết quả theo baseline]
    J -- Có --> B
```

Luồng này tạo một điểm kiểm soát rõ ràng trước khi chạy test: nhóm biết mình đang kiểm tra artifact nào, trong điều kiện nào và theo phạm vi đã thống nhất nào. Nếu có thay đổi, quy trình quay lại bước định danh và phân tích tác động để kết quả tiếp theo vẫn có thể truy vết.

## 8. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi phiên bản phát hành, không ghi Build ID hoặc revision | Không xác định được mã nguồn tạo ra kết quả | Ghi phiên bản, Build ID và source revision trong hồ sơ lần chạy |
| Dùng tag như `latest` làm định danh duy nhất | Tag có thể trỏ sang artifact khác sau này | Lưu artifact digest và tham chiếu repository |
| Giả định môi trường đang chạy đúng build vừa bàn giao | Kết quả có thể thuộc một artifact khác | Đối chiếu deployment record hoặc metadata runtime trước khi test |
| Chỉ kiểm thử phần vừa sửa | Bỏ sót lỗi ở luồng phụ thuộc hoặc dữ liệu liên quan | Thực hiện impact analysis và chọn regression test theo rủi ro |
| Không ghi nội dung ngoài phạm vi | Người đọc báo cáo có thể hiểu nhầm rằng toàn bộ hệ thống đã được kiểm tra | Ghi rõ phần loại trừ, lý do và người chấp nhận rủi ro |
| Trộn kết quả của nhiều build | Không thể biết build nào thực sự đạt hoặc gây lỗi | Tách Test Run ID và liên kết mỗi kết quả với baseline tương ứng |
| Không ghi feature flag hoặc schema | Không tái lập được điều kiện đã tạo ra kết quả | Ghi cấu hình có ảnh hưởng và phiên bản schema trong manifest |

## 9. Checklist trước khi bắt đầu thực thi

- [ ] Đã ghi phiên bản phát hành, Build ID và source revision.
- [ ] Đã xác định artifact và digest hoặc định danh bất biến tương đương.
- [ ] Đã xác minh môi trường kiểm thử đang chạy đúng artifact mục tiêu.
- [ ] Đã ghi cấu hình, feature flag, schema và dependency có ảnh hưởng.
- [ ] Đã xác định yêu cầu, thành phần và luồng nghiệp vụ nằm trong phạm vi.
- [ ] Đã ghi các nội dung ngoài phạm vi cùng lý do và rủi ro còn lại.
- [ ] Đã chọn loại kiểm thử và test case theo mức độ tác động.
- [ ] Đã thống nhất tiêu chí bắt đầu, hoàn tất và người xác nhận ngoại lệ.
- [ ] Đã tạo Test Run ID và liên kết kết quả với baseline.

Khi các thông tin này được ghi nhận nhất quán, nhóm có thể trả lời ba câu hỏi quan trọng cho mọi kết quả kiểm thử: **đã kiểm tra build nào, đã kiểm tra những gì, và kết quả đó được tạo ra trong điều kiện nào**. Đây là nền tảng để tái lập test, truy vết defect, chọn phạm vi hồi quy và đưa ra quyết định phát hành có căn cứ.
