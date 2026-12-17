# Kiểm tra image, gắn phiên bản và quản lý artifact trong registry

> **Trọng tâm bài học:** đọc kiểm kê và bằng chứng ngoại tuyến để xác định đúng image Python được xét, phiên bản được duyệt và các artifact phải giữ. **Nguyên tắc cốt lõi:** quyết định phải gắn với digest, snapshot và chính sách cụ thể; tag dễ đọc, số tuổi hay việc có một báo cáo riêng lẻ không thay thế toàn bộ chuỗi bằng chứng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập bảng kiểm kê phân biệt tag, index, manifest theo nền tảng, config và artifact đi kèm.
- Chọn định danh phù hợp để ghi hồ sơ phiên bản, thay vì chỉ ghi một tag dễ đọc.
- Phân biệt kiểm tra tính toàn vẹn, xác minh nguồn gốc và phê duyệt phát hành.
- Đánh giá một release theo danh sách được phép và bằng chứng đã cung cấp.
- Lập kế hoạch lưu giữ có bảo vệ bản đang dùng, bản quay lui và bằng chứng liên quan.

## Phạm vi bài học

Một ứng dụng Python đã được đóng gói chưa chắc đã có đủ hồ sơ để phát hành. Nhóm vận hành còn cần biết chính xác image nào được duyệt, nó có nguồn gốc gì, hỗ trợ nền tảng nào và phải được giữ lại bao lâu. Bài học này tập trung vào việc đọc bằng chứng và ra quyết định phòng vệ cho image của chính nhóm, không thao tác với registry.

**Giới hạn thực hành:** toàn bộ tên kho, tên repository, digest, mã revision và báo cáo trong ví dụ đều là dữ liệu tổng hợp ngoại tuyến. Ứng dụng minh họa là dịch vụ sổ tay Python vô hại do nhóm sở hữu. Không có địa chỉ registry, thông tin đăng nhập hay khóa. Không đăng nhập, tải image, gửi image, sửa registry, xây dựng hoặc thực thi container. Các khối dữ liệu chỉ để đọc và đối chiếu trên giấy; không phải cấu hình triển khai hay kết quả quan sát hệ thống thật.

Kiến thức tiên quyết: hiểu image khác container, biết mục đích của đóng gói ứng dụng Python và đọc được cấu trúc YAML/JSON cơ bản.

## 1. Những đối tượng thường bị gọi chung là “image”

### Tag và digest

Tag là tên dễ nhớ gắn với nội dung, chẳng hạn `2.4.1` hoặc `stable`. Digest định danh nội dung bằng hàm băm. Một tag có thể được gán lại nếu chính sách kho cho phép; digest không phải bí danh có thể gán sang nội dung khác. Vì vậy hồ sơ phát hành cần giữ cả tên dễ đọc lẫn digest đã duyệt. [Docker: Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/).

Ví dụ ký hiệu, không phải địa chỉ để truy cập:

```text
Tên repository trong bài: nhom-so-tay/so-tay-api
Tên phiên bản để trao đổi: 2.4.1
Đối tượng được chấp thuận: I241, có digest đầy đủ ở mục 6
Nền tảng cần đánh giá: linux/amd64 và linux/arm64
```

Nếu ghi “bản stable đã kiểm thử”, người đọc sau này chưa biết nội dung nào được kiểm thử. Nếu ghi “I241 trong snapshot S0 đã được duyệt theo P1”, họ có một điểm tham chiếu cụ thể để kiểm tra hồ sơ.

### Manifest, index và descriptor

Theo OCI Image Spec **v1.1.1**, image manifest mô tả config cùng các layer của một image theo kiến trúc và hệ điều hành cụ thể. `schemaVersion` của manifest ở phiên bản đặc tả này là `2`; đừng diễn giải số đó thành phiên bản ứng dụng. [OCI Image Manifest v1.1.1](https://github.com/opencontainers/image-spec/blob/v1.1.1/manifest.md).

Image index là lớp mô tả cao hơn, tham chiếu đến các manifest; từng mục có thể mang thông tin nền tảng. Digest của index và digest của manifest con định danh những đối tượng khác nhau. [OCI Image Index v1.1.1](https://github.com/opencontainers/image-spec/blob/v1.1.1/image-index.md).

Descriptor chứa loại nội dung, digest và kích thước byte của đối tượng được tham chiếu. Không dùng kích thước hiển thị hoặc một đoạn digest rút gọn để thay thế việc đối chiếu định danh đầy đủ. [OCI Descriptor v1.1.1](https://github.com/opencontainers/image-spec/blob/v1.1.1/descriptor.md).

Sơ đồ tư duy cho ví dụ trong bài:

```text
Tag 2.4.1 ──> I241 (index)
                 ├──> M241A (manifest linux/amd64)
                 │       ├──> config của amd64
                 │       └──> các layer của amd64
                 └──> M241R (manifest linux/arm64)
                         ├──> config của arm64
                         └──> các layer của arm64

Hồ sơ bằng chứng:
  M241A <── SBOM-A, provenance-A, báo cáo kiểm thử-A
  M241R <── SBOM-R, provenance-R, báo cáo kiểm thử-R
  I241  <── phiếu phê duyệt release của nhóm
```

Đây là sơ đồ hồ sơ học tập, không quy định mọi loại bằng chứng phải được lưu bằng cùng một cơ chế registry.

Sơ đồ Mermaid dưới đây biểu diễn cùng quan hệ, để thấy một release được bảo vệ kéo theo cả thành viên và hồ sơ bằng chứng, không chỉ các tag:

```mermaid
flowchart TD
    T["Tag 2.4.1 tại S0"] --> I["I241: index"]
    P["APPROVAL-241: phê duyệt release"] --> I
    I --> A["M241A: manifest linux/amd64"]
    I --> R["M241R: manifest linux/arm64"]
    A --> CA["C241A: config amd64"]
    A --> LA["Các layer amd64"]
    R --> CR["Config arm64"]
    R --> LR["Các layer arm64"]
    EA["SBOM-A, provenance-A, kiểm thử-A"] --> A
    ER["SBOM-R, provenance-R, kiểm thử-R"] --> R
```

### Image ID không thay cho mọi digest

Trong OCI Image Spec v1.1.1, ImageID là SHA-256 của config JSON. Config còn có các giá trị như `User`, `Env`, `Entrypoint`, `Cmd` và `WorkingDir`. Do đó cần ghi rõ đang đọc config digest hay manifest/index digest. [OCI Image Configuration v1.1.1](https://github.com/opencontainers/image-spec/blob/v1.1.1/config.md).

Trong biên bản của bài, cột `định danh phát hành` dành cho index hoặc manifest được duyệt; cột `config_digest` phục vụ kiểm tra cấu hình. Hai cột có mục đích riêng, không yêu cầu giá trị phải giống nhau.

## 2. Kiểm kê phòng vệ trước khi đánh giá phiên bản

Một bản kiểm kê hữu ích trả lời được ba câu hỏi: **đang nói đến đối tượng nào, biết gì về nó và thông tin còn thiếu ở đâu?** Đối với bài tập ngoại tuyến, chỉ đọc các trường đã cho. Không tự suy dữ kiện vắng mặt thành kết quả đạt.

Mẫu bảng làm việc do bài học đề xuất:

| Nhóm thông tin | Nội dung cần ghi | Câu hỏi kiểm tra |
|---|---|---|
| Phạm vi | Chủ sở hữu, nhãn kho, repository | Có đúng image do nhóm chịu trách nhiệm không? |
| Mốc quan sát | Mã snapshot, thời điểm, phạm vi bao phủ | Có đang trộn dữ liệu của nhiều thời điểm không? |
| Định danh | Loại đối tượng, digest đầy đủ, tag tại mốc đó | Digest thuộc index, manifest hay config? |
| Nền tảng | OS, kiến trúc, biến thể nếu có | Có đủ biến thể được yêu cầu không? |
| Nguồn | Revision, mã hồ sơ quy trình, phụ thuộc đã ghi nhận | Có khớp kỳ vọng của release không? |
| Cấu hình | Danh tính chạy mặc định, thư mục làm việc, nhãn phiên bản | Có trường nào chưa được người có trách nhiệm xem xét? |
| Bằng chứng | Mã SBOM, provenance, kiểm thử, đánh giá bảo mật | Có liên kết rõ đến đúng đối tượng không? |
| Quyết định | Chính sách áp dụng, trạng thái, lý do | Ai duyệt, cho môi trường nào, còn hiệu lực không? |
| Lưu giữ | Tham chiếu sử dụng, vai trò quay lui, giữ đặc biệt | Có lý do giữ lại cao hơn quy tắc tuổi không? |

Quy ước ba trạng thái trong bài:

- **Đạt:** đủ bằng chứng cho đúng điều kiện đang xét.
- **Không đạt:** có dữ kiện mâu thuẫn rõ với điều kiện.
- **Chưa đủ bằng chứng:** dữ kiện không có, quá cũ hoặc không bao phủ đúng đối tượng.

“Chưa đủ bằng chứng” không được tự nâng lên thành “đạt”. Ví dụ, không thấy biến môi trường trong bản xuất đã lược bớt không chứng minh image không chứa giá trị nhạy cảm. Ngược lại, việc nhãn ứng dụng ghi phiên bản đúng chỉ giải quyết câu hỏi về nhãn, chưa giải quyết toàn bộ câu hỏi phát hành.

## 3. Gắn phiên bản như một phần của hồ sơ phát hành

Bài học sử dụng quy ước nội bộ sau, không tuyên bố đây là quy tắc bắt buộc của OCI hoặc mọi nhà cung cấp:

| Dạng tên | Vai trò trong nhóm minh họa | Thông tin phải đi cùng |
|---|---|---|
| `2.4.1` | Tên release cụ thể, nhóm không cho gán lại | Digest, mã phê duyệt và revision |
| `2.4` | Tên thuận tiện để tìm dòng phiên bản | Snapshot và digest tại thời điểm xem |
| `stable` | Nhãn kênh đã được nhóm duyệt | Digest được duyệt cho môi trường đích |
| `2.4.2-rc.1` | Ứng viên đang đánh giá | Trạng thái thử nghiệm, thiếu sót còn mở |
| `rollback` | Tên tìm nhanh bản quay lui | Digest cố định trong kế hoạch quay lui |

Quy ước số phiên bản không thay thế danh tính artifact. Một lần đóng gói mới từ cùng mã nguồn vẫn cần hồ sơ định danh riêng nếu nội dung đầu ra khác. Trong chính sách minh họa, nhóm lập release mới thay vì đổi ý nghĩa của tên release đã công bố. Phụ thuộc Python hoặc image nền được cập nhật cũng phải đi qua đánh giá lại theo chính sách của nhóm.

Cần tách **cam kết quy trình** với **tính năng được thực thi ở kho**. Chẳng hạn Docker Hub có tài liệu riêng về immutable tags, bao gồm các chế độ lựa chọn tag; không vì tên tag trông như phiên bản mà suy ra tính năng khóa tag đã được bật. Bài này không cấu hình hay kiểm tra một kho thật. [Docker Hub: Immutable tags](https://docs.docker.com/docker-hub/repos/manage/hub-images/immutable-tags/).

Ví dụ lịch sử tổng hợp:

| Snapshot | `stable` | `2.4.1` | Diễn giải trong bài |
|---|---|---|---|
| S-1 | I240 | I241 | Hồ sơ I241 đã có nhưng kênh chưa được chuyển |
| S0 | I241 | I241 | Kênh đã trỏ đến bản được duyệt |

Hai tên cùng trỏ I241 ở S0 không tạo thành hai image nội dung khác nhau. Khi so sánh hai mốc, phải so sánh ánh xạ tên sang định danh; chỉ đếm số tag sẽ bỏ lỡ thông tin quan trọng.

## 4. Nguồn gốc, thành phần và quyền phát hành là các lớp khác nhau

Trong bài học, ba loại hồ sơ có vai trò riêng:

| Hồ sơ | Câu hỏi phục vụ | Điều không được tự suy ra |
|---|---|---|
| SBOM | Thành phần nào đã được ghi nhận cho đối tượng? | Có SBOM không đồng nghĩa mọi thành phần đều được chấp thuận |
| Provenance | Artifact được tạo theo nguồn và quy trình nào? | Có bản mô tả không đồng nghĩa nguồn gốc đã được xác minh |
| Phê duyệt release | Đối tượng nào được phép dùng trong phạm vi nào? | Được phép ở thử nghiệm không tự mở rộng sang vận hành chính |

SLSA **v1.2** mô tả Build Provenance với `buildDefinition`, `runDetails` và các đầu ra ở `subject`. Predicate type của định dạng này là `https://slsa.dev/provenance/v1`, không phải URL trang tài liệu chứa `v1.2`. `resolvedDependencies` ghi nhận phụ thuộc khi biết; không nên coi trường này mặc nhiên là danh sách phụ thuộc đầy đủ. [SLSA v1.2: Build Provenance](https://slsa.dev/spec/v1.2/build-provenance).

Việc xác minh cần ràng buộc bằng chứng với digest của artifact, danh tính được tin cậy và kỳ vọng về nguồn/quy trình. Chữ ký hợp lệ chỉ có ý nghĩa trong phạm vi tin cậy được cấu hình; việc đọc một trường văn bản không thay thế xác minh. [SLSA v1.2: Verifying artifacts](https://slsa.dev/spec/v1.2/verifying-artifacts).

OCI Image Spec v1.1.1 có trường `subject` để liên kết yếu một manifest với manifest khác. OCI Distribution v1.1.1 mô tả khám phá referrers. Đừng coi việc nhìn thấy một artifact liên quan là kết quả xác minh nội dung artifact đó. [OCI Manifest: subject](https://github.com/opencontainers/image-spec/blob/v1.1.1/manifest.md#image-manifest-property-descriptions), [OCI Distribution: Listing Referrers](https://github.com/opencontainers/distribution-spec/blob/v1.1.1/spec.md#listing-referrers).

Các quyết định tiếp theo sử dụng **báo cáo xác minh giả định đã được cung cấp**. Người học không tự tạo chữ ký, truy cập dịch vụ hay thực hiện xác minh mật mã. Nếu chuyển bài tập thành quy trình thật, phải xác định nguồn tin cậy và công cụ phù hợp trước; không dùng trạng thái giả định trong bài làm bằng chứng cho hệ thống thật.

## 5. Chính sách học tập P1

Các con số và mã định danh sau là lựa chọn của tình huống, không phải ngưỡng an toàn phổ quát hay mặc định của sản phẩm.

### Điều kiện release cho môi trường CHINH

P1 yêu cầu đồng thời:

1. Đúng chủ sở hữu `NHOM-SO-TAY` và repository `nhom-so-tay/so-tay-api`.
2. Có mục phê duyệt hiệu lực cho **đúng digest index** và tập manifest con được xét.
3. Phủ đủ `linux/amd64` và `linux/arm64`.
4. Hồ sơ từng nền tảng có liên kết đúng digest; báo cáo nguồn gốc đã xác minh theo kỳ vọng `NGUON-01`, revision được duyệt và cặp danh tính `BUILDER-01` / `SIGNER-01`.
5. Kiểm thử cho từng nền tảng đạt; báo cáo thành phần và đánh giá bảo mật được chấp thuận. Báo cáo đánh giá bảo mật không quá 7 ngày tại mốc xét.
6. Phiếu tương thích ứng dụng và cơ sở dữ liệu đã được duyệt cho kế hoạch này.

Tất cả các điều kiện trên tạo thành cổng xét hồ sơ. Không có yêu cầu thực thi ứng dụng trong bài. Chính sách chỉ định mã kỳ vọng, không cung cấp khóa hoặc thông tin truy cập. `BUILDER-01`, `SIGNER-01` và `NGUON-01` là nhãn trong phiếu tổng hợp, không phải giá trị nguyên bản của schema SLSA.

### Điều kiện lưu giữ

P1 đặt thứ tự ưu tiên:

- Giữ mọi release đang được tham chiếu sử dụng hoặc được chọn làm bản quay lui.
- Giữ bản đang có yêu cầu bảo toàn đặc biệt.
- Giữ ứng viên còn trong cửa sổ đánh giá.
- Giữ release và bằng chứng ít nhất 30 ngày tuổi; bảo vệ theo các lý do trên vẫn ưu tiên hơn tuổi.
- Với đối tượng được giữ, giữ các thành phần cần thiết và bằng chứng bắt buộc liên quan.
- Chỉ đề xuất xét hết hạn release khi đủ bằng chứng rằng mọi điều kiện bảo vệ đều không còn. Đây là **đề xuất trên hồ sơ**, không phải quyền xóa.

## 6. Bộ metadata tổng hợp ngoại tuyến S0

### Bối cảnh

Ứng dụng `so-tay-api` là API Python phục vụ sổ tay minh họa của nhóm. Nó có kết nối cơ sở dữ liệu và có thể phối hợp với tác vụ nền, nhưng bài không cung cấp dữ liệu người dùng hay cấu hình kết nối. Nhóm muốn xét release `2.4.1` cho hai nền tảng nêu trong P1.

Mốc S0 giả định là `2030-05-20T09:00:00Z`. Đây không phải thời gian kiểm tra hệ thống thật. Tuổi và số ngày của báo cáo ở bảng dưới đã được cung cấp sẵn, cùng tính tại S0.

### Từ điển digest

Mỗi chuỗi dưới có dạng `sha256:` cùng 64 ký tự hex. Chúng chỉ là định danh mô phỏng, **không phải hash đã được tính từ nội dung OCI thật**. Các mã I/M/C là bí danh để đọc bảng ngắn gọn; quyết định cuối phải tham chiếu từ điển đầy đủ.

```yaml
# Du lieu hoc tap; khong phai tai lieu OCI hay cau hinh registry.
snapshot: S0
owner_label: NHOM-SO-TAY
registry_label: KHO-HOC-TAP
repository_label: nhom-so-tay/so-tay-api
digest_dictionary:
  I241: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  M241A: sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  M241R: sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc
  I240: sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd
  I242: sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee
  I231: sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff
  C241A: sha256:1111111111111111111111111111111111111111111111111111111111111111
index_members:
  I241:
    linux/amd64: M241A
    linux/arm64: M241R
config_links:
  M241A: C241A
```

Bản rút gọn này chỉ liệt kê chi tiết nhánh I241 cần xét. Không có đủ danh sách blob để tính dung lượng thu hồi hoặc lập quyết định cho từng blob ở các release khác.

### Kiểm kê release tại S0

Trong bảng, “tham chiếu sử dụng” và “vai trò quay lui” lấy từ hồ sơ nhóm giả định, không được suy ra từ số lượt tải. “Giữ đặc biệt” nghĩa là yêu cầu bảo toàn riêng, độc lập với tuổi.

| Đối tượng | Loại | Tag tại S0 | Tuổi | Tham chiếu sử dụng | Vai trò quay lui | Giữ đặc biệt | Cửa sổ đánh giá |
|---|---|---|---:|---|---|---|---|
| I241 | Index | `2.4.1`, `2.4`, `stable` | 10 ngày | Có, trong kế hoạch CHINH | Không | Không | Đã hoàn tất |
| I240 | Index | `2.4.0`, `rollback` | 45 ngày | Không | Có, được chỉ định | Không | Đã hoàn tất |
| I242 | Index | `2.4.2-rc.1` | 2 ngày | Không | Không | Không | Còn mở |
| I231 | Index | Không có tag | 75 ngày | Không | Không | Không | Đã đóng |
| M241A | Manifest | Không có tag riêng | 10 ngày | Được I241 tham chiếu | Theo I241 | Không | Theo I241 |
| M241R | Manifest | Không có tag riêng | 10 ngày | Được I241 tham chiếu | Theo I241 | Không | Theo I241 |

Phạm vi S0 đã được xác nhận **đầy đủ cho các cột quyết định lưu giữ ở cấp release trong bảng**. Phạm vi này không phải kiểm kê blob toàn kho. Không có bản đang dùng, vai trò quay lui hay yêu cầu bảo toàn nào khác đối với I231 trong bài tập.

### Hồ sơ ứng viên và bằng chứng

| Trường trong phiếu tổng hợp | M241A | M241R |
|---|---|---|
| Nền tảng | `linux/amd64` | `linux/arm64` |
| App version được ghi nhận | `2.4.1` | `2.4.1` |
| Nguồn kỳ vọng | `NGUON-01` | `NGUON-01` |
| Revision được ghi nhận | `REV-241` | `REV-241` |
| Cặp danh tính trong báo cáo xác minh | `BUILDER-01` / `SIGNER-01` | `BUILDER-01` / `SIGNER-01` |
| Provenance và subject | Có, khớp M241A | Có, khớp M241R |
| Kết quả xác minh được cung cấp | Đạt P1 | Đạt P1 |
| Kiểm thử | Đạt | Đạt |
| SBOM liên kết đúng đối tượng và được chấp thuận | `SBOM-A`, có | `SBOM-R`, có |
| Đánh giá bảo mật | Được chấp thuận, tuổi 2 ngày | Được chấp thuận, tuổi 2 ngày |

Thông tin bổ sung đã cho:

- `APPROVAL-241` có hiệu lực tại S0 cho I241, hai thành viên M241A/M241R, revision `REV-241`, môi trường CHINH và chính sách P1.
- Phiếu `DB-COMPAT-241` chấp thuận tương thích ứng dụng và dữ liệu cho kế hoạch 2.4.1, có xét phương án quay lui được chỉ định.
- Phiếu review cấu hình M241A ghi `config_digest=C241A`, `User=10001:10001`, `WorkingDir=/app`; các trường khác không được trích lại. Đây là quan sát metadata, không phải bằng chứng ứng dụng đã chạy.
- I242 chưa có mục cho phép vào CHINH; bằng chứng nền tảng arm64 còn thiếu. Không có kết luận xấu về nội dung I242, chỉ có hồ sơ chưa đủ cho mục đích này.
- Bằng chứng của I241 được quản lý theo cả hai manifest con. Với các đối tượng cần giữ khác, P1 yêu cầu giữ gói bằng chứng tương ứng, dù bài không chép chi tiết các gói đó.

## 7. Đọc S0 theo một trình tự có thể kiểm tra lại

### Bước A: Xác định đúng câu hỏi

Câu hỏi là “I241 có đạt cổng hồ sơ P1 cho CHINH ở S0 không?”, không phải “tag stable nói chung có an toàn không?”. Viết phạm vi này ở đầu phiếu giúp tránh mở rộng một kết quả sang artifact hay thời điểm khác.

### Bước B: Chốt chuỗi định danh

Theo S0, `2.4.1` tương ứng I241. Từ điển cho digest index đầy đủ; I241 có hai thành viên M241A và M241R. C241A chỉ nằm trên nhánh cấu hình của M241A nên không thay I241 trong ô định danh release.

Khi tự đối chiếu, người học phải đi qua cả ba liên kết:

```text
APPROVAL-241 -> I241 -> M241A và M241R
Bằng chứng A -> M241A
Bằng chứng R -> M241R
```

Nếu một báo cáo chỉ nêu tên `2.4.1` mà không chỉ rõ digest, phiếu P1 sẽ ghi “chưa đủ bằng chứng liên kết”. Trong bộ dữ liệu hiện tại, liên kết đã được cung cấp rõ.

### Bước C: Kiểm tra hai nền tảng riêng

Mỗi cột nền tảng có nguồn, revision, báo cáo xác minh, kiểm thử và đánh giá được chấp thuận. Tuổi báo cáo là 2 ngày, nhỏ hơn hoặc bằng ngưỡng 7 ngày của P1. Không dùng kết quả M241A để điền hộ cột M241R.

Một nhãn Python hay một kiểm thử đơn vị đạt không tự đáp ứng toàn bộ cổng hồ sơ của chính sách minh họa. P1 còn yêu cầu nguồn gốc, thành phần, nền tảng và tương thích dữ liệu. Việc xem xét tác vụ nền cũng phải nằm trong phạm vi kiểm thử đã duyệt nếu release thực tế bao gồm vai trò đó; bài này không tự bổ sung một kết quả kiểm thử chưa có.

### Bước D: Kết luận đúng mức

I241 **đạt cổng hồ sơ P1 tại S0** theo các dữ kiện giả định. Kết luận không có nghĩa người học đã phát hành hay thực thi image. Cũng không tạo ra bảo đảm vô thời hạn: khi mốc xét, bằng chứng, thành viên index hoặc chính sách thay đổi, phải lập đánh giá tương ứng.

I242 **chưa được phép vào CHINH** theo P1 vì chưa có mục phê duyệt và còn thiếu bằng chứng arm64. Không thay thế điều kiện thiếu bằng lý do “số phiên bản cao hơn”.

## 8. Lập kế hoạch lưu giữ theo quan hệ, không theo tuổi đơn lẻ

Điểm xuất phát của P1 là tập đối tượng cần giữ. Trong S0, tập gốc gồm I241, I240 và I242. Sau đó mở rộng sang các thành phần cần thiết và bằng chứng tương ứng. M241A/M241R phải được giữ vì còn thuộc I241, dù chúng không có tag riêng.

| Đối tượng | Kết luận trên hồ sơ S0 | Lý do ưu tiên |
|---|---|---|
| I241 | Giữ | Kế hoạch CHINH tham chiếu, tuổi chưa đủ 30 ngày |
| M241A, M241R | Giữ | Là thành viên của I241 đang được bảo vệ |
| C241A | Giữ | Thuộc nhánh M241A được bảo vệ |
| I240 | Giữ | Bản quay lui được chỉ định, dù đã 45 ngày |
| I242 | Giữ trong cửa sổ đánh giá | Ứng viên 2 ngày tuổi, hồ sơ còn mở |
| I231 | Đề xuất xét hết hạn ở cấp release | 75 ngày, không có các lý do bảo vệ trong phạm vi đầy đủ đã cho |

Đề xuất cho I231 chưa phải quyết định xử lý các blob bên dưới. Bản trích không chứa danh sách blob dùng chung, nên không tính được số byte sẽ giải phóng. P1 yêu cầu người chịu trách nhiệm kiểm tra quan hệ còn dùng chung và khả năng khôi phục trước mọi quyết định ngoài bài tập.

OCI Distribution v1.1.1 phân biệt tag, manifest và blob; khả năng xóa do triển khai có thể cho phép hoặc vô hiệu hóa. Vì vậy không đánh đồng bỏ tên tag, bỏ manifest và thu hồi dung lượng vật lý. Bài không thực hiện bất kỳ việc nào trong số đó. [OCI Distribution v1.1.1: Content Management](https://github.com/opencontainers/distribution-spec/blob/v1.1.1/spec.md#content-management).

Mẫu quy trình ra quyết định lưu giữ của nhóm minh họa:

1. Cố định snapshot và chính sách đang dùng; ghi rõ phần nào của kiểm kê đã đầy đủ.
2. Đánh dấu lý do giữ ở cấp release trước khi xét ngưỡng tuổi.
3. Đi theo quan hệ đến thành phần và bằng chứng cần bảo vệ.
4. Ghi danh sách **ứng viên xem xét**, lý do và dữ liệu còn thiếu.
5. Chuyển người có thẩm quyền xem xét theo quy trình riêng; không coi báo cáo là thao tác registry.

Bảo toàn hồ sơ quay lui cần đi cùng câu hỏi về dữ liệu. Một digest cũ còn tồn tại không tự chứng minh dữ liệu hiện tại tương thích. Trong S0, điều kiện này có phiếu `DB-COMPAT-241`; nếu phiếu đó thiếu, kết luận phát hành sẽ khác dù quyết định giữ I240 vẫn hợp lý.

## 9. Sản phẩm mẫu: Biên bản đánh giá hoàn chỉnh

Khối sau là bản ghi minh họa, không phải schema tiêu chuẩn hay cấu hình có thể áp dụng trực tiếp. Nó dùng digest đầy đủ cho release để tránh chỉ ghi `stable`.

**Kịch bản đầu-cuối:** nhóm sở hữu `so-tay-api` nhận bộ S0 và chính sách P1 ở mục 5–6, cần một biên bản xét `2.4.1` cho CHINH và danh sách lưu giữ. Người rà soát chốt phạm vi, nối I241 với hai manifest, đối chiếu từng cột bằng chứng theo mục 7, rồi lập tập giữ theo mục 8. Sản phẩm bàn giao là toàn bộ bản ghi dưới đây; không có bước liên hệ hay thao tác với một registry.

```yaml
record_type: offline_learning_review
snapshot: S0
policy: P1
scope:
  owner: NHOM-SO-TAY
  repository_label: nhom-so-tay/so-tay-api
  environment_label: CHINH
release:
  human_version: 2.4.1
  object_kind: index
  digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  platforms_reviewed: [linux/amd64, linux/arm64]
  members: [M241A, M241R]
evidence:
  release_approval: APPROVAL-241
  source_label: NGUON-01
  revision_label: REV-241
  verification_reports: [PROVENANCE-A-REPORT, PROVENANCE-R-REPORT]
  sbom_records: [SBOM-A, SBOM-R]
  security_report_age_days: 2
  data_compatibility: DB-COMPAT-241
result:
  release_gate: PASS_ON_SUPPLIED_SYNTHETIC_RECORDS
  registry_actions_performed: false
retention_plan:
  protected_release_roots: [I241, I240, I242]
  include_required_members_and_evidence: true
  release_expiry_review_candidates: [I231]
  blob_deletion_decision: NOT_IN_SCOPE
  storage_reclaim_estimate: NOT_AVAILABLE
```

Hai mã `PROVENANCE-A-REPORT` và `PROVENANCE-R-REPORT` đặt tên cho hai kết quả xác minh đã được cho ở bảng bằng chứng. Chúng không đại diện cho tệp thật cần đi tìm. Khi dùng cách ghi này trong công việc, mã báo cáo phải dẫn tới hồ sơ được quản lý của nhóm và người đọc được quyền truy cập; không đưa bí mật vào biên bản.

Các lựa chọn thiết kế trong sản phẩm mẫu:

1. **Ghi snapshot, policy và môi trường ngay trong hồ sơ:** kết quả chỉ áp dụng cho S0/P1/CHINH, tránh tái dùng kết luận cho một thời điểm hay môi trường chưa xét.
2. **Tách digest index khỏi danh sách thành viên và bằng chứng:** phê duyệt release không che mất yêu cầu kiểm tra riêng amd64/arm64. Digest đầy đủ của các mã thành viên vẫn tra được từ từ điển S0.
3. **Tách cổng phát hành khỏi lưu giữ:** I242 chưa được phép vào CHINH nhưng vẫn cần giữ trong cửa sổ đánh giá; I240 tiếp tục được giữ cho quay lui dù quá 30 ngày.
4. **Ghi rõ giới hạn thay vì bịa một con số:** `NOT_AVAILABLE` cho dung lượng và `NOT_IN_SCOPE` cho xử lý blob phản ánh đúng phần kiểm kê chưa có, không biến đề xuất thành quyền thao tác.

**Nhánh ngoại lệ độc lập:** nếu không nhận được `DB-COMPAT-241`, ghi điều kiện tương thích dữ liệu là “chưa đủ bằng chứng” và không ghi cổng release PASS. Không tự điền một mã phê duyệt mới. Tập giữ I241/I240/I242 vẫn được bảo vệ theo các lý do đã có trong S0; thiếu điều kiện phát hành không tự tạo quyền xét hết hạn.

## Lỗi thường gặp và cách sửa

| Kết luận dễ sai / biểu hiện | Nguyên nhân và hệ quả | Cách ghi đúng trong bài |
|---|---|---|
| “Có tag stable nên được phép dùng.” | Nhầm tên kênh với phê duyệt; kết luận có thể áp sang nội dung khác khi ánh xạ đổi. | Tra ánh xạ ở snapshot và mục cho phép đúng digest, môi trường, chính sách. |
| “M241A không có tag, vậy không cần giữ.” | Chỉ kiểm kê tên tag, bỏ quan hệ index–manifest; có nguy cơ bỏ sót thành viên còn cần dùng. | M241A còn là thành viên của I241 được bảo vệ. |
| “I240 quá 30 ngày nên phải hết hạn.” | Coi tuổi là điều kiện duy nhất; mất bảo vệ cho bản quay lui đã chỉ định. | Vai trò quay lui ưu tiên hơn ngưỡng tuổi của P1. |
| “Có SBOM thì đánh giá bảo mật đã đạt.” | Nhầm danh sách thành phần với kết quả đánh giá; bỏ qua điều kiện chấp thuận và độ mới. | P1 có các điều kiện riêng cho thành phần và báo cáo đánh giá. |
| “Có chuỗi builder trong provenance thì đã xác minh.” | Nhầm văn bản tự mô tả với báo cáo xác minh được chấp nhận; chưa có căn cứ về nguồn tin cậy. | Bài chỉ chấp nhận báo cáo xác minh theo kỳ vọng và cặp danh tính được cho. |
| “Kiểm thử amd64 đạt nên cả release đa nền tảng đạt.” | Dùng bằng chứng một manifest cho manifest khác; cột arm64 vẫn chưa được bao phủ. | Cần bằng chứng riêng cho cả hai nền tảng P1 yêu cầu. |
| “Có ImageID nên không cần digest index.” | Nhầm config với đối tượng được duyệt; không nối được biên bản với phê duyệt release. | Ghi đúng loại định danh cho từng cột hồ sơ. |
| “Tổng kích thước các hàng là dung lượng sẽ thu hồi.” | Bỏ qua blob dùng chung và giới hạn bản trích; tạo ước tính không có căn cứ. | S0 không có đủ dữ liệu blob và quan hệ dùng chung để kết luận. |
| “Đạt hồ sơ tức là đã triển khai.” | Nhầm đánh giá tài liệu với kết quả thực hiện; báo cáo sai trạng thái hệ thống. | Bài chỉ hoàn thành đánh giá ngoại tuyến, không thay đổi hệ thống. |

## Bài thực hành

Các bài độc lập, tăng dần từ phân loại đến tổng hợp. Mỗi bài dùng bản S0 gốc và P1, trừ biến thể được nêu riêng; không cộng dồn biến thể giữa các bài. Chỉ lập tài liệu ngoại tuyến từ dữ liệu đã cho, không cần chạy chương trình hay truy cập kho.

1. **Lập bảng định danh.** Đầu vào là từ điển digest, `index_members`, `config_links` và tag tại S0. Xuất bảng đúng bốn hàng I241, M241A, M241R, C241A; mỗi hàng ghi loại đối tượng, digest đầy đủ, quan hệ cha trực tiếp trong nhánh I241 và vai trò trong hồ sơ. Phân biệt tag `2.4.1` với digest index, không điền giá trị chưa được trích cho config arm64.
2. **Xét ranh giới độ mới.** Dùng hai biến thể độc lập của S0: E2-A chỉ đổi tuổi báo cáo bảo mật M241R thành **7 ngày**; E2-B chỉ đổi thành **8 ngày**. Mọi điều kiện khác giữ nguyên. Xuất bảng hai hàng với kết quả điều kiện độ mới, kết luận cổng P1 và một câu giải thích. Ghi riêng quyết định giữ I241 có thay đổi không.
3. **Lập bảng lưu giữ có giới hạn phạm vi.** Đầu vào là toàn bộ bảng kiểm kê release S0, từ điển quan hệ và chính sách lưu giữ P1. Xuất bảng cho I241, I240, I242, I231, M241A, M241R, C241A gồm quyết định và lý do ưu tiên. Kèm danh sách loại bằng chứng phải giữ cho các release được bảo vệ, cùng hai điều chưa thể kết luận về blob/dung lượng từ bản trích này.
4. **Thiết kế phiếu bàn giao để người khác rà lại.** Đầu vào là S0 gốc, P1 và yêu cầu bàn giao một phiếu ngắn cho I241 vào CHINH. Xuất một phiếu có phạm vi, định danh đầy đủ, bảng đối chiếu sáu điều kiện release P1, kết luận phát hành trên hồ sơ, tập gốc lưu giữ và giới hạn dữ liệu. Thêm một dòng quy tắc xử lý khi một báo cáo chưa liên kết được với manifest đang xét. Không bổ sung phê duyệt hay kết quả xác minh ngoài bộ đã cho.

## Câu hỏi tự kiểm tra

Chỉ sử dụng S0 và P1. Với mỗi câu, nêu kết luận, dữ kiện hỗ trợ và điều còn chưa biết. Không tìm hay truy cập một registry.

1. Ghi định danh release 2.4.1 được xét và hai manifest nền tảng. Tại sao C241A không điền vào ô digest release?
2. Một đồng nghiệp chỉ đưa tên `stable`, không nêu snapshot. Hồ sơ đó còn thiếu gì để liên hệ với kết quả ở S0?
3. Đánh giá I242 cho CHINH. Phân biệt “chưa được phép” với việc kết luận về chất lượng nội dung chưa biết.
4. Chọn các release phải giữ, rồi giải thích riêng trường hợp I240 và M241R.
5. I231 có đủ điều kiện để tính một con số dung lượng chắc chắn sẽ thu hồi không?
6. Xét hai biến thể **độc lập**, mỗi biến thể bắt đầu lại từ S0:
   - V1: tuổi báo cáo bảo mật của M241R là 9 ngày thay vì 2 ngày; dữ kiện khác giữ nguyên.
   - V2: I231 có yêu cầu giữ đặc biệt; dữ kiện khác giữ nguyên.
7. Nếu phiếu tương thích dữ liệu của I241 chưa được cung cấp, có nên tự coi điều kiện đó đạt vì các phiếu còn lại đều đạt không?

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành (1–4)</summary>

1. Bảng định danh cần có các hàng sau. Quan hệ cha chỉ xét đồ thị nhánh I241 trong S0, không suy rằng một đối tượng chỉ có thể có một tham chiếu trên toàn kho.

   | Mã | Loại | Digest đầy đủ | Cha trực tiếp trong nhánh | Vai trò |
   |---|---|---|---|---|
   | I241 | Index | `sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` | Không có cha index trong bản trích; tag `2.4.1` ánh xạ tới nó | Định danh release được phê duyệt |
   | M241A | Manifest | `sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb` | I241 | Thành viên `linux/amd64`, nối với bằng chứng A |
   | M241R | Manifest | `sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc` | I241 | Thành viên `linux/arm64`, nối với bằng chứng R |
   | C241A | Config | `sha256:1111111111111111111111111111111111111111111111111111111111111111` | M241A | Metadata cấu hình amd64, không thay digest release |

   Tag là tên ở snapshot, còn digest nhận diện đúng loại đối tượng. Không có digest config arm64 trong từ điển nên không tự tạo thêm một hàng cấu hình đó.
2. E2-A: **đạt độ mới và đạt cổng P1**, vì “không quá 7 ngày” bao gồm đúng 7 và các điều kiện còn lại đều đạt. E2-B: **không đạt độ mới và chưa đạt cổng P1**, vì 8 lớn hơn 7 dù các hồ sơ khác giữ nguyên. Cả hai vẫn giữ I241 do đang được kế hoạch CHINH tham chiếu và mới 10 ngày tuổi; cổng phát hành và lý do giữ là hai quyết định khác nhau.
3. Bảng lưu giữ:

   | Đối tượng | Quyết định | Lý do ưu tiên |
   |---|---|---|
   | I241 | Giữ | Kế hoạch CHINH tham chiếu và tuổi 10 ngày |
   | I240 | Giữ | Vai trò quay lui, ưu tiên hơn tuổi 45 ngày |
   | I242 | Giữ | Cửa sổ đánh giá còn mở, tuổi 2 ngày |
   | I231 | Đề xuất xét hết hạn cấp release | Tuổi 75 ngày và không còn lý do bảo vệ theo phạm vi đầy đủ đã cho |
   | M241A | Giữ | Thành viên của I241 được bảo vệ |
   | M241R | Giữ | Thành viên của I241 được bảo vệ |
   | C241A | Giữ | Config thuộc nhánh M241A được bảo vệ |

   Giữ bằng chứng nguồn gốc đã xác minh, kiểm thử, SBOM, đánh giá bảo mật và các phiếu phê duyệt/tương thích bắt buộc theo từng release được bảo vệ; S0 chỉ chép chi tiết gói I241. Chưa xác định được từng blob có thể xét hết hạn vì thiếu quan hệ dùng chung, và chưa tính được số byte thu hồi vì không có kiểm kê blob toàn kho hay dữ liệu thu hồi vật lý. Vì vậy bảng chỉ là kế hoạch hồ sơ, không phải danh sách thao tác.
4. Một phiếu đạt yêu cầu có thể trình bày như sau:

   **Phạm vi:** S0, P1, NHOM-SO-TAY, `nhom-so-tay/so-tay-api`, CHINH. **Release:** `2.4.1`, I241, index digest `sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`; thành viên M241A/amd64 và M241R/arm64 theo từ điển.

   | Điều kiện P1 | Dữ kiện đối chiếu | Kết quả |
   |---|---|---|
   | 1. Chủ sở hữu và repository | Hai nhãn khớp S0 | Đạt |
   | 2. Phê duyệt đúng digest và thành viên | APPROVAL-241 có hiệu lực cho I241, M241A, M241R tại S0 | Đạt |
   | 3. Nền tảng | Có cả linux/amd64 và linux/arm64 | Đạt |
   | 4. Nguồn gốc từng manifest | Cả hai báo cáo khớp subject, NGUON-01, REV-241, BUILDER-01/SIGNER-01 | Đạt theo báo cáo đã cung cấp |
   | 5. Kiểm thử, thành phần, bảo mật | Cả hai đạt kiểm thử, SBOM được chấp thuận, đánh giá bảo mật 2 ngày | Đạt |
   | 6. Tương thích dữ liệu | DB-COMPAT-241 được chấp thuận | Đạt |

   **Kết luận:** I241 đạt cổng hồ sơ P1 tại S0, không xác nhận triển khai. **Tập gốc giữ:** I241, I240, I242, mở rộng đến thành phần và bằng chứng bắt buộc. **Giới hạn:** chỉ I231 là ứng viên xét hết hạn release; chưa đủ dữ liệu quyết định từng blob hay dung lượng. **Quy tắc báo cáo thiếu liên kết:** ghi “chưa đủ bằng chứng” cho manifest liên quan, không mượn kết quả của manifest kia để kết luận cổng đạt. Các trường này giúp người đọc kiểm tra lại được phạm vi lẫn căn cứ thay vì chỉ nhận một chữ PASS.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra (1–7)</summary>

1. Release là I241 với digest `sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`. Hai nền tảng tương ứng M241A/M241R; tra digest đầy đủ trong từ điển. C241A định danh config ở nhánh amd64, không phải đối tượng index được `APPROVAL-241` duyệt.
2. Thiếu mốc quan sát, ánh xạ từ tên sang digest và phạm vi áp dụng. Có thể viện dẫn S0 nếu đó chính là mốc đang được hỏi; không tự gán kết quả S0 cho một mốc chưa biết.
3. I242 chưa được P1 cho phép vào CHINH: thiếu mục phê duyệt và bằng chứng arm64. Chưa có dữ kiện để khẳng định nội dung của nó tốt hay xấu.
4. Giữ I241, I240, I242 cùng các thành phần và bằng chứng bắt buộc. I240 được giữ vì vai trò quay lui dù quá 30 ngày. M241R được giữ vì quan hệ thành viên với I241, không phụ thuộc việc có tag riêng.
5. Không. Có thể đề xuất xét hết hạn I231 ở cấp release theo dữ kiện S0, nhưng chưa có kiểm kê blob dùng chung hay thông tin thu hồi vật lý.
6. V1: cổng hồ sơ I241 không đạt điều kiện độ mới của P1, vì 9 lớn hơn 7; kết quả lưu giữ I241 vẫn là giữ. V2: I231 phải giữ theo yêu cầu đặc biệt, không còn thuộc danh sách đề xuất xét hết hạn. Không cộng hai biến thể thành một ca mới.
7. Không. Ghi “chưa đủ bằng chứng” cho điều kiện tương thích dữ liệu và chưa kết luận đạt toàn bộ cổng P1.

</details>

## Checklist trước khi xuất bản

- [ ] Phiếu ghi rõ S0, P1, chủ sở hữu, repository và môi trường CHINH, không trộn dữ liệu các snapshot.
- [ ] Release ghi loại index cùng digest đầy đủ; tag và config digest nằm ở vai trò riêng.
- [ ] I241 được nối đến cả M241A và M241R theo đúng nền tảng đã cho.
- [ ] Mỗi manifest có bằng chứng đúng subject và báo cáo xác minh theo nguồn, revision, cặp danh tính kỳ vọng của P1.
- [ ] Kiểm thử, SBOM và đánh giá bảo mật được kiểm tra riêng ở cả hai nền tảng; tuổi báo cáo không quá 7 ngày.
- [ ] APPROVAL-241 bao phủ đúng release, thành viên, môi trường và còn hiệu lực ở S0; có DB-COMPAT-241.
- [ ] Mọi trường còn thiếu được ghi “chưa đủ bằng chứng”, không tự điền PASS từ nhãn phiên bản hay cột nền tảng khác.
- [ ] Tập giữ bao gồm bản đang được tham chiếu, bản quay lui, ứng viên đang đánh giá và các thành phần/bằng chứng bắt buộc.
- [ ] I231 chỉ được ghi là ứng viên xét hết hạn release; không tuyên bố từng blob có thể bỏ hay số byte thu hồi.
- [ ] Bản bàn giao chỉ chứa dữ liệu học tập ngoại tuyến, không có bí mật, địa chỉ kho thật hay tuyên bố đã thao tác hệ thống.

## Kết luận

Một hồ sơ image tốt làm rõ tên gọi, đối tượng, nền tảng, bằng chứng và phạm vi được phép. Trong tình huống S0, I241 đạt cổng hồ sơ P1; I242 chưa được phép vào CHINH; I240 và các manifest con không có tag vẫn có lý do phải giữ. I231 chỉ là ứng viên xem xét hết hạn release, chưa phải quyết định xử lý blob.

Kỷ luật quan trọng nhất là ghi kết luận đúng mức bằng chứng: thông tin thiếu vẫn là thiếu, kết quả ở một snapshot không tự mở rộng ra mọi thời điểm, và một đánh giá ngoại tuyến không thay thế thao tác đã được xác nhận trên hệ thống thật.

## Tài liệu tham khảo

Các khái niệm OCI trong bài đối chiếu với **Image Spec v1.1.1** và **Distribution Spec v1.1.1**. Phần nguồn gốc đối chiếu **SLSA v1.2**, với predicate type Build Provenance mang major version `v1`. Những nhãn, ngưỡng ngày và quyết định P1 là dữ liệu tình huống do bài học đặt ra, không lấy làm mặc định của các đặc tả.

- [OCI Image Spec v1.1.1: Manifest](https://github.com/opencontainers/image-spec/blob/v1.1.1/manifest.md), [Index](https://github.com/opencontainers/image-spec/blob/v1.1.1/image-index.md), [Descriptor](https://github.com/opencontainers/image-spec/blob/v1.1.1/descriptor.md), [Configuration](https://github.com/opencontainers/image-spec/blob/v1.1.1/config.md).
  Tra cấu trúc đối tượng và quan hệ index–manifest–config, ý nghĩa digest, descriptor và ImageID.
- [OCI Distribution Spec v1.1.1](https://github.com/opencontainers/distribution-spec/blob/v1.1.1/spec.md).
  Tra mô hình phân phối nội dung, quan hệ referrers và giới hạn của các khái niệm tag, manifest, blob khi lập kế hoạch lưu giữ.
- [SLSA v1.2: Build Provenance](https://slsa.dev/spec/v1.2/build-provenance) và [Verifying artifacts](https://slsa.dev/spec/v1.2/verifying-artifacts).
  Tra các trường nguồn gốc, subject và các kỳ vọng cần đối chiếu trong báo cáo xác minh artifact.
- [Docker: Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/) và [Docker Hub: Immutable tags](https://docs.docker.com/docker-hub/repos/manage/hub-images/immutable-tags/). Đây là tài liệu sản phẩm có thể thay đổi; bài không giả định phiên bản CLI hay cấu hình registry cụ thể.
  Tra cách phân biệt tên tag với định danh nội dung và phạm vi tính năng bất biến tag của sản phẩm.
