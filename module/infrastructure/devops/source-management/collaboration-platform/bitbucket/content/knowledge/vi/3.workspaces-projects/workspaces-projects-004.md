# Đưa repository vào project và tổ chức danh mục kho mã

Trong Bitbucket, **workspace** là không gian làm việc chứa các thành viên và tài nguyên cộng tác; **project** giúp nhóm các Git repository có liên quan trong workspace; **repository** là nơi lưu mã nguồn, lịch sử commit, branch và tag. Đưa repository vào đúng project giúp nhóm tìm kho mã theo sản phẩm hoặc miền nghiệp vụ, hiểu mục đích của từng kho và xác định nhóm chịu trách nhiệm.

Bài học thuộc mô-đun **`COLLABORATION_BITBUCKET`**, tập trung vào cách tổ chức kho mã trong Bitbucket. Ví dụ và đường dẫn giao diện chủ yếu dựa trên Bitbucket Cloud; tên menu và khả năng phân quyền có thể khác theo phiên bản, gói dịch vụ hoặc Bitbucket Data Center.

## 1. Hiểu đúng workspace, project và repository

Ba khái niệm này có phạm vi khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Workspace** | Ranh giới cộng tác cấp cao, quản lý thành viên và chứa các project/repository của một tổ chức hoặc nhóm. | `acme-engineering` |
| **Project** | Nhóm các repository có quan hệ với nhau, thường theo sản phẩm, miền nghiệp vụ hoặc một chương trình kỹ thuật. | `Payments Platform` |
| **Repository** | Kho Git cụ thể chứa mã, lịch sử thay đổi, nhánh, tag và các thiết lập cộng tác. | `payments-api` |

Ví dụ cấu trúc:

```mermaid
flowchart TD
    W["Workspace: acme-engineering"]
    W --> P1["Project: Payments Platform"]
    W --> P2["Project: Identity Platform"]
    W --> P3["Project: Developer Platform"]
    P1 --> R1["payments-api"]
    P1 --> R2["payments-web"]
    P1 --> R3["payments-infra"]
    P2 --> R4["identity-service"]
    P2 --> R5["identity-web"]
    P3 --> R6["build-tooling"]
    P3 --> R7["platform-templates"]
```

Project là lớp tổ chức repository. Nó không thay thế Git, không chứa lịch sử commit riêng và không phải một repository cha có thể clone. Người phát triển vẫn clone, fetch, push và tạo pull request trên từng repository cụ thể.

Một số điểm cần nhớ:

- Project thuộc một workspace. Khi cần gom các repository đang ở nhiều workspace, trước hết phải xác định ranh giới workspace và phương án chuyển repository phù hợp; chọn project không tự chuyển repository sang workspace khác.
- Gán repository vào project là thao tác tổ chức trong Bitbucket. Nó không gộp lịch sử Git của nhiều repository thành một kho.
- Project trong Bitbucket khác với project trong Jira. Hai sản phẩm có thể được liên kết qua tích hợp, nhưng việc tạo hoặc đổi tên project ở sản phẩm này không mặc nhiên tạo hoặc đổi project ở sản phẩm kia.
- Quyền truy cập workspace, project và repository có thể được cấu hình ở những phạm vi khác nhau tùy gói và phiên bản. Luôn kiểm tra quyền hiệu lực trên repository và nhánh cần bảo vệ.

## 2. Chọn cách chia project trước khi di chuyển repository

Một danh mục kho mã tốt trả lời nhanh bốn câu hỏi: **kho này phục vụ sản phẩm nào, chứa thành phần gì, ai sở hữu và đang ở trạng thái nào?** Nếu project được chia tùy tiện, người dùng sẽ phải tìm kiếm qua nhiều nhóm nhỏ hoặc không biết nên tạo repository mới ở đâu.

### 2.1. Các cách phân nhóm thường gặp

| Cách phân nhóm | Khi phù hợp | Ưu điểm | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Theo sản phẩm/miền nghiệp vụ** | Một sản phẩm có nhiều dịch vụ, giao diện và hạ tầng cùng phục vụ một mục tiêu. | Nhìn được các repository tạo nên một sản phẩm; dễ xác định phạm vi thay đổi. | Sản phẩm lớn có thể cần quy ước tên và owner rõ để tránh project quá rộng. |
| **Theo nền tảng kỹ thuật** | Nhiều nhóm dùng chung công cụ build, thư viện nền, mẫu CI hoặc hạ tầng phát triển. | Tập trung thành phần dùng chung và người duy trì. | Không đưa mọi repository có cùng ngôn ngữ lập trình vào một project nếu chúng không có quan hệ quản lý thực tế. |
| **Theo chương trình/dự án có thời hạn** | Nhiều repository cùng phục vụ một sáng kiến có mốc bắt đầu và kết thúc rõ. | Dễ theo dõi phạm vi và quá trình bàn giao. | Cần kế hoạch chuyển kho sang project vận hành lâu dài khi chương trình kết thúc. |
| **Theo đơn vị/nhóm sở hữu** | Quyền quản trị và trách nhiệm vận hành được tổ chức chủ yếu theo nhóm. | Dễ tìm người phụ trách. | Cơ cấu nhân sự thay đổi có thể khiến danh mục không còn phản ánh kiến trúc sản phẩm. |

Với phần lớn nhóm phát triển sản phẩm, nên bắt đầu từ **miền sản phẩm hoặc nghiệp vụ**, rồi dùng owner và metadata để thể hiện đội phụ trách. Chỉ chọn cách chia theo nhóm khi ranh giới trách nhiệm đó ổn định và thực sự giúp quản trị quyền. Tránh tạo một project cho mỗi repository; cách đó làm mất lợi ích gom nhóm.

### 2.2. Đặt ranh giới và quy ước tên

Trước khi tạo project, hãy thống nhất:

1. **Phạm vi:** project chứa những repository nào và loại repository nào không thuộc phạm vi.
2. **Chủ sở hữu:** nhóm chịu trách nhiệm nội dung, người liên hệ kỹ thuật và người có quyền quản trị.
3. **Tên project:** ngắn, có nghĩa với người ngoài nhóm; tránh tên tạm như `misc`, `new-project` hoặc tên cá nhân.
4. **Project key:** nếu workspace sử dụng key, chọn chuỗi ngắn, duy nhất và dễ nhận diện, ví dụ `PAY`, `IDN`, `PLAT`. Kiểm tra quy tắc và tính duy nhất trong workspace trước khi dùng.
5. **Quy ước repository:** dùng tên mô tả thành phần và nhất quán, ví dụ `payments-api`, `payments-web`, `payments-infra`.
6. **Vòng đời:** xác định cách xử lý repository thử nghiệm, đã ngừng phát triển, được thay thế hoặc cần lưu trữ.

Không nên mã hóa quá nhiều thông tin vào tên. Tên như `team-a-prod-java-payments-api-v2` nhanh chóng lỗi thời khi đội, môi trường hoặc công nghệ đổi. Nên để tên repository mô tả chức năng chính; các thuộc tính biến động được ghi trong mô tả hoặc danh mục kỹ thuật.

## 3. Thiết kế danh mục kho mã dễ tìm và dễ quản lý

### 3.1. Cấu trúc ví dụ

Giả sử workspace `acme-engineering` phát triển nền tảng thanh toán. Có thể tổ chức như sau:

| Project | Repository | Mục đích | Owner minh họa |
| --- | --- | --- | --- |
| `PAY` — Payments Platform | `payments-api` | API và quy tắc xử lý thanh toán/hoàn tiền. | Payments Backend |
| `PAY` — Payments Platform | `payments-web` | Giao diện người vận hành và khách hàng. | Payments Experience |
| `PAY` — Payments Platform | `payments-infra` | Mã hạ tầng và cấu hình triển khai của sản phẩm. | Payments Platform |
| `PAY` — Payments Platform | `payments-contracts` | Định nghĩa API/schema dùng chung. | Payments Architecture |
| `IDN` — Identity Platform | `identity-service` | Xác thực và quản lý danh tính. | Identity Team |
| `PLAT` — Developer Platform | `build-tooling` | Công cụ build và tự động hóa dùng chung. | Developer Productivity |

Đây là ví dụ minh họa, không phải cấu trúc bắt buộc. Một repository chỉ nên nằm trong project phản ánh đúng quan hệ quản lý của nó. Nếu một thư viện dùng chung cho nhiều sản phẩm, hãy quyết định nơi sở hữu chính thức và liên kết tài liệu từ các sản phẩm sử dụng thư viện đó; tránh sao chép repository chỉ để nó xuất hiện ở nhiều danh mục.

### 3.2. Trường thông tin nên chuẩn hóa

Project và repository có thể có các trường mô tả khác nhau tùy giao diện Bitbucket. Nếu giao diện không có trường riêng, nhóm có thể duy trì danh mục kỹ thuật trong hệ thống tài liệu được chỉ định làm nguồn chuẩn.

| Thuộc tính | Ví dụ | Mục đích |
| --- | --- | --- |
| Tên project / key | Payments Platform / `PAY` | Nhận diện nhóm repository. |
| Tên repository | `payments-api` | Nhận diện kho Git và thành phần. |
| Mô tả ngắn | API xử lý thanh toán và hoàn tiền. | Giúp người mới hiểu repository trước khi clone. |
| Owner | Payments Backend | Biết ai tiếp nhận câu hỏi và sự cố. |
| Kênh hỗ trợ/tài liệu | Liên kết tài liệu vận hành và kênh hỗ trợ của nhóm. | Tìm hướng dẫn, runbook và người liên hệ. |
| Phân loại dữ liệu | Nội bộ, hạn chế hoặc công khai theo chính sách tổ chức. | Hỗ trợ quyết định quyền truy cập và xử lý dữ liệu. |
| Nhánh mặc định | `main` | Thống nhất điểm bắt đầu khi clone và tạo PR. |
| Trạng thái vòng đời | Active, maintenance, archived | Tránh sử dụng nhầm kho đã ngừng phát triển. |
| CI/CD và tích hợp | Pipeline, runner, webhook liên quan | Xác định các quy trình tự động phụ thuộc repository. |

Ví dụ phần mô tả ngắn cho repository:

```text
Repository: payments-api
Project: Payments Platform (PAY)
Purpose: API xử lý thanh toán, hoàn tiền và đối soát.
Owner: Payments Backend
Default branch: main
Lifecycle: Active
Documentation: tài liệu kiến trúc và runbook của Payments
Change process: pull request và các merge checks của nhánh main
```

Không đưa secret, token, URL có chứa thông tin xác thực hoặc dữ liệu khách hàng vào mô tả. Danh mục kho mã phải giúp khám phá tài nguyên mà không trở thành nơi lưu bí mật.

### 3.3. Quy tắc đặt tên repository

Một quy ước đơn giản có thể dùng mẫu:

```text
<domain>-<component>

payments-api
payments-web
payments-infra
identity-service
identity-contracts
```

Quy tắc nên nhất quán về chữ thường, dấu gạch nối, từ viết tắt và cách đặt tên thành phần. Trước khi tạo repository, tìm tên gần giống trong workspace để tránh `payment-api`, `payments-api` và `payments-backend` cùng tồn tại mà không có lý do. Nếu repository là thư viện hoặc template dùng chung, hãy thể hiện điều đó trong tên và mô tả.

## 4. Tạo project và đưa repository vào project

Tên mục trên giao diện có thể thay đổi theo phiên bản Bitbucket Cloud. Người thao tác cần có quyền tạo/quản lý project hoặc thay đổi thông tin repository tương ứng.

### 4.1. Tạo project mới

1. Mở đúng **workspace** chứa các repository dự kiến được tổ chức.
2. Đi tới khu vực **Projects** của workspace và chọn thao tác tạo project (*Create project* hoặc tên tương đương).
3. Nhập tên có ý nghĩa, ví dụ `Payments Platform`; nhập project key nếu giao diện yêu cầu hoặc cung cấp trường này.
4. Thêm mô tả nêu phạm vi sản phẩm, repository dự kiến và nhóm sở hữu nếu có trường phù hợp.
5. Xác nhận tạo project, sau đó kiểm tra tên và key hiển thị trong workspace.

Không tạo project chỉ vì một repository mới xuất hiện. Trước tiên xác định repository có thuộc miền hiện hữu hay không; nếu đã có project phù hợp, sử dụng project đó để danh mục không bị phân mảnh.

### 4.2. Gán repository hiện có vào project

Với repository đã tồn tại trong cùng workspace, quy trình phổ biến trên Bitbucket Cloud là:

1. Mở repository cần tổ chức và xác nhận đúng workspace, tên kho và owner.
2. Mở **Repository settings** (Cài đặt repository).
3. Tìm phần **Repository details** hoặc thông tin chi tiết repository.
4. Tại trường **Project**, chọn project đích đã được phê duyệt.
5. Lưu thay đổi nếu giao diện yêu cầu.
6. Quay lại trang project hoặc danh sách repository trong project và xác nhận repository đã xuất hiện đúng vị trí.

Nếu giao diện đang dùng không có trường Project ở vị trí trên, hãy tìm chức năng chỉnh sửa thông tin repository trong phần cài đặt hoặc dùng hướng dẫn tương ứng với phiên bản đang triển khai. Không xóa và tạo lại repository chỉ để đổi project: thao tác đó có thể làm mất hoặc đứt liên kết lịch sử, PR, issue và cấu hình. Nếu repository ở workspace khác, đây là bài toán chuyển workspace/ownership riêng; việc chọn project trong workspace hiện tại không thực hiện chuyển workspace.

### 4.3. Tạo repository mới trong project

Khi tạo repository mới, bắt đầu từ workspace đúng, chọn thao tác tạo repository và điền tên, mô tả, quyền riêng tư cùng project đích nếu giao diện cung cấp lựa chọn này. Trước khi hoàn tất, kiểm tra:

- Tên repository theo quy ước và không trùng với kho hiện có.
- Project đích phản ánh đúng sản phẩm hoặc miền sở hữu.
- Visibility và quyền truy cập phù hợp với phân loại mã nguồn.
- Nhánh mặc định và README/mô tả giúp thành viên biết mục đích kho.
- Các thiết lập ban đầu như branch restrictions, PR workflow, Pipelines và thông báo được áp dụng theo chuẩn nhóm.

Nếu công cụ tạo repository không cho chọn project ngay lúc tạo, có thể hoàn tất tạo kho rồi gán project bằng phần cài đặt repository như quy trình trên.

## 5. Kiểm tra sau khi tổ chức lại

Đưa repository vào đúng project mới chỉ hoàn thành phần phân loại. Trước khi thông báo cho nhóm, cần kiểm tra những điểm có thể ảnh hưởng đến khả năng làm việc.

| Hạng mục | Cách xác minh | Kết quả mong đợi |
| --- | --- | --- |
| **Workspace và project** | Mở trang project, xem danh sách repository. | Đúng workspace, project và repository. |
| **Quyền truy cập** | Dùng tài khoản/nhóm đại diện hoặc trang quyền để kiểm tra khả năng đọc/ghi. | Người cần làm việc có quyền; người không liên quan không được cấp thừa quyền. |
| **Clone URL** | Kiểm tra URL clone trên trang repository và đối chiếu tài liệu/CI hiện có. | Thành viên và hệ thống tự động vẫn trỏ tới repository đúng. |
| **Pull request và branch** | Mở PR hiện có, kiểm tra nhánh nguồn/đích, branch restrictions và merge checks. | Quy trình review và bảo vệ nhánh vẫn phù hợp. |
| **Pipelines/runner** | Kiểm tra trạng thái build gần nhất và các runner được sử dụng. | Pipeline chạy trong phạm vi quyền dự kiến. |
| **Webhook/tích hợp** | Xác minh endpoint nhận sự kiện và lịch sử giao nhận nếu có. | Công cụ liên quan vẫn nhận được sự kiện cần thiết. |
| **Tài liệu và liên kết** | Tìm tài liệu onboarding, runbook, badge CI hoặc liên kết ngoài trỏ tới kho. | Liên kết còn đúng và mô tả chỉ tới project/repository mới. |
| **Owner và vòng đời** | Xác nhận nhóm phụ trách, trạng thái active/maintenance/archive. | Có người nhận trách nhiệm và trạng thái rõ ràng. |

Việc thay đổi project trong cùng workspace thường là thay đổi phân loại repository, không phải thao tác Git chuyển lịch sử sang một kho khác. Tuy vậy, hãy kiểm tra clone URL và tích hợp thực tế sau thay đổi, đặc biệt khi đồng thời đổi workspace, slug, quyền hoặc cấu hình repository. Không suy luận rằng mọi liên kết bên ngoài đều tự cập nhật.

## 6. Quyền truy cập và ranh giới quản lý

Danh mục dễ tìm cần đi cùng quyền phù hợp. Một project có tên rõ ràng không có nghĩa mọi thành viên trong workspace đều cần quyền đọc hoặc ghi tất cả repository trong đó.

Các nguyên tắc nên áp dụng:

- **Ít quyền nhất:** chỉ cấp quyền cần thiết cho công việc; tách người đọc mã, người đóng góp, người quản trị và người có quyền thay đổi chính sách khi phù hợp.
- **Nhóm thay vì tài khoản rời rạc:** ưu tiên nhóm được quản lý tập trung để cấp và thu hồi quyền khi thành viên đổi nhiệm vụ.
- **Kiểm tra kế thừa và quyền hiệu lực:** nếu gói/phiên bản hỗ trợ quyền ở workspace hoặc project, xác minh cách quyền đó kết hợp với quyền repository. Không giả định project luôn tự động cấp cùng một mức quyền cho mọi kho.
- **Bảo vệ repository quan trọng:** cấu hình branch restrictions, yêu cầu pull request, reviewer và merge checks theo mức độ rủi ro.
- **Tách quyền quản trị:** người có quyền quản lý workspace/project không nhất thiết cần quyền ghi mã vào mọi repository; người phát triển không mặc nhiên cần quyền thay đổi quyền truy cập.
- **Rà soát định kỳ:** xem lại thành viên, nhóm, token, khóa SSH, quyền truy cập và repository công khai/riêng tư theo lịch của tổ chức.

Nếu một repository chứa mã hoặc cấu hình nhạy cảm, đánh giá quyền ở cấp repository và các tích hợp liên quan một cách riêng biệt. Việc đưa nó vào một project có nhiều người tham gia không phải lý do để mở rộng quyền truy cập ngoài chủ đích.

## 7. Quản lý thay đổi và vòng đời danh mục

Danh mục kho mã cần được duy trì khi sản phẩm, nhóm và kiến trúc thay đổi.

### 7.1. Khi tạo repository mới

Trước khi tạo, tìm kiếm workspace theo tên, từ khóa chức năng và project. Nếu đã có repository cùng mục đích, trao đổi với owner để quyết định mở rộng kho hiện có hay tạo kho riêng. Khi tạo mới, điền mô tả và owner, chọn project, áp dụng quyền và quy trình PR/CI/CD theo chuẩn.

### 7.2. Khi repository đổi chủ sở hữu

Nếu repository chuyển từ nhóm này sang nhóm khác nhưng vẫn thuộc cùng sản phẩm, có thể chỉ cần cập nhật owner và quyền. Nếu phạm vi sản phẩm cũng thay đổi, cân nhắc chuyển repository sang project phản ánh đúng ownership mới. Trước khi thay đổi, thống nhất ai duy trì pipeline, webhook, secret, branch restrictions, release và runbook.

### 7.3. Khi sản phẩm kết thúc hoặc repository ngừng hoạt động

Đánh dấu trạng thái maintenance hoặc archived trong danh mục và mô tả phù hợp. Thông báo repository thay thế nếu có, ghi lại owner lưu trữ, chính sách bảo quản và cách yêu cầu truy cập. Chỉ archive hoặc xóa theo quy trình của tổ chức; không xóa repository chỉ để làm sạch danh sách. Xóa là hành động có thể ảnh hưởng lâu dài đến lịch sử, liên kết và khả năng khôi phục.

### 7.4. Khi cần chuyển repository sang workspace khác

Đây là thay đổi phạm vi sở hữu và truy cập, khác với việc gán repository vào một project khác trong cùng workspace. Cần lập kế hoạch cho quyền thành viên, slug/URL, clone URL, PR đang mở, webhook, Pipelines, biến môi trường, runner, SSH key, token, tích hợp và tài liệu. Thực hiện theo quy trình chuyển repository được hỗ trợ bởi phiên bản Bitbucket đang dùng, rồi xác minh lại từng phụ thuộc. Không giả định project, quyền hoặc cấu hình sẽ tự chuyển nguyên trạng.

## 8. Tình huống thực hành: chuẩn hóa project Payments

Nhóm có workspace `acme-engineering` với ba repository `payments-api`, `payments-web` và `payments-infra`. Trước đây các kho chưa được gắn project nhất quán nên thành viên mới không biết đâu là thành phần của sản phẩm Payments.

**Bước 1 — Kiểm kê.** Nhóm ghi nhận tên kho, mục đích, owner, visibility, nhánh mặc định, quyền truy cập, pipeline và tích hợp hiện có. Nhóm phát hiện cả ba repository đều phục vụ cùng sản phẩm nhưng do ba nhóm con duy trì.

**Bước 2 — Chọn ranh giới.** Nhóm thống nhất project `Payments Platform`, key `PAY` nếu workspace yêu cầu key, và mô tả rõ phạm vi thanh toán. Mỗi repository giữ owner kỹ thuật riêng; project giúp tìm các kho cùng sản phẩm.

**Bước 3 — Tạo project.** Người có quyền phù hợp tạo project trong đúng workspace, kiểm tra tên và key rồi thông báo cho các owner.

**Bước 4 — Gán từng repository.** Owner hoặc người được phân quyền mở cài đặt từng repository, chọn project `Payments Platform`, lưu và xác nhận repository xuất hiện trong danh sách project.

**Bước 5 — Xác minh vận hành.** Nhóm kiểm tra quyền, PR đang mở, branch restrictions, merge checks, clone URL, pipeline, runner và webhook. Nếu có tài liệu onboarding trỏ tới danh sách kho cũ, nhóm cập nhật liên kết.

**Bước 6 — Công bố danh mục.** Mỗi repository có mô tả và owner; trang project giới thiệu các thành phần chính và liên kết runbook. Nhóm thống nhất quy trình để repository mới phục vụ Payments được đưa vào project sau khi xác định owner.

Kết quả mong đợi: người mới có thể mở project Payments, nhận biết các repository thuộc sản phẩm, hiểu mục đích từng kho và tìm được nhóm chịu trách nhiệm mà không phải hỏi nhiều người.

## 9. Checklist quản trị danh mục

**Trước khi tạo project**

- [ ] Đã xác định workspace sở hữu các repository.
- [ ] Đã kiểm tra project hiện có để tránh tạo nhóm trùng lặp.
- [ ] Ranh giới project gắn với sản phẩm, miền nghiệp vụ hoặc trách nhiệm ổn định.
- [ ] Tên, key và mô tả có nghĩa, không phải tên tạm.
- [ ] Có owner chịu trách nhiệm duy trì danh mục.

**Khi gán repository vào project**

- [ ] Đúng repository, workspace và project đích.
- [ ] Owner đồng ý với cách phân loại mới.
- [ ] Đã lưu thay đổi và xác nhận repository xuất hiện trong project.
- [ ] Đã kiểm tra quyền truy cập và visibility.
- [ ] Đã kiểm tra PR, branch restrictions, merge checks, clone URL và tích hợp CI/CD/webhook liên quan.
- [ ] Tài liệu và liên kết khám phá repository đã được cập nhật khi cần.

**Khi duy trì danh mục**

- [ ] Repository có mô tả, owner và trạng thái vòng đời.
- [ ] Kho trùng lặp hoặc không còn owner được đưa ra xử lý.
- [ ] Repository đã ngừng phát triển được đánh dấu và lưu trữ theo quy trình.
- [ ] Thành viên, nhóm, token và quyền truy cập được rà soát định kỳ.
- [ ] Có quy trình riêng cho việc chuyển workspace hoặc xóa repository.

## 10. Ghi nhớ

Workspace xác định không gian cộng tác; project nhóm các repository liên quan; repository giữ mã nguồn và lịch sử Git. Hãy thiết kế project theo sản phẩm hoặc miền nghiệp vụ ổn định, đặt tên nhất quán, ghi owner và mô tả cho từng repository. Khi gán repository vào project, xác minh đúng workspace và project, sau đó kiểm tra quyền truy cập, nhánh bảo vệ, PR, Pipelines, runner, webhook và tài liệu phụ thuộc. Duy trì danh mục cùng vòng đời repository giúp nhóm tìm đúng kho mã, biết ai chịu trách nhiệm và quản lý thay đổi an toàn khi tổ chức phát triển.
