# Duyệt cây thư mục và chuyển nhánh hoặc tag trên giao diện

Khi nhận nhiệm vụ review một pull request hoặc điều tra một lỗi đã xuất hiện trong bản phát hành, lập trình viên thường cần **xem đúng tệp ở đúng phiên bản mã nguồn**. Trong Bitbucket, chỉ mở tên repository chưa đủ: tệp `src/config.ts` trên nhánh `main` có thể khác trên nhánh `feature/new-checkout` hoặc tag `v1.2.0`. Trang **Source** của Bitbucket Cloud giúp duyệt cấu trúc repository ngay trong trình duyệt, mở tệp và chọn phiên bản để kiểm tra mà không phải clone toàn bộ kho mã.

Bài học thuộc mô-đun **COLLABORATION_BITBUCKET** về cộng tác phát triển bằng workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật. Nội dung chính hướng tới **Bitbucket Cloud**; giao diện và cách bố trí menu của **Bitbucket Data Center** có thể khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mở đúng repository và nhận diện các thành phần trên trang **Source**.
2. Duyệt cây thư mục, lọc theo tên tệp, mở nội dung, quan sát đường dẫn và lịch sử tệp.
3. Chọn nhánh khác trong giao diện và kiểm tra cấu trúc/tệp thay đổi theo nhánh.
4. Tìm tag phát hành, đọc trạng thái mã nguồn tại tag hoặc commit tương ứng.
5. Phân biệt trạng thái **branch**, **tag**, **commit** và **default branch** khi xem trên web.
6. Chia sẻ đường dẫn trỏ tới đúng phiên bản mã, nhận biết giới hạn do quyền truy cập và các tệp không được Git theo dõi.

## 2. Nắm rõ thứ đang được xem

Git lưu lịch sử dưới dạng các **commit**. Mỗi commit xác định một ảnh chụp nội dung repository tại thời điểm đó; mỗi **branch** là tham chiếu có thể dịch chuyển tới commit mới, còn **tag** thường được dùng để đánh dấu một phiên bản phát hành cụ thể. Trang Source hiển thị **cây thư mục tại commit mà tham chiếu đang chọn trỏ tới**, không hiển thị trạng thái đang sửa dở trên máy của người khác.

| Khái niệm | Ý nghĩa khi duyệt trên Bitbucket | Có thay đổi theo commit mới không? |
| --- | --- | --- |
| **Default branch** | Nhánh được repository chọn làm mặc định khi mở Source, ví dụ `main` hoặc `develop`. | Có; khi nhánh có commit mới, nội dung Source mặc định thay đổi. |
| **Feature branch** | Nhánh phát triển riêng, ví dụ `feature/new-checkout`. | Có; người phát triển có thể push thêm commit. |
| **Tag** | Tham chiếu tên phiên bản, ví dụ `v1.2.0`, thường dùng để tra cứu bản phát hành. | Theo quy ước nên giữ ổn định; về mặt Git vẫn có thể bị thay thế/dời hoặc xóa nếu quyền và chính sách cho phép. |
| **Commit SHA** | Mã định danh commit cụ thể, ví dụ `9c2e7d1...`. | Không đổi nội dung của commit được nhận diện; phù hợp để tạo liên kết tra cứu ổn định. |

> **Quan trọng:** Chọn một branch hay tag trong trình duyệt chỉ thay đổi **phiên bản đang được xem trên web**. Thao tác này không chạy `git switch`, không đổi nhánh trong bản clone của bạn, không tạo commit và không kích hoạt merge hay phát hành.

```mermaid
flowchart LR
    A["Repository<br/>checkout-api"]
    B["Branch main<br/>→ commit C3"]
    C["Branch feature/new-checkout<br/>→ commit C4"]
    D["Tag v1.2.0<br/>→ commit C2"]
    E["Cây tệp tại C3"]
    F["Cây tệp tại C4"]
    G["Cây tệp tại C2"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> F
    D --> G
```

Sơ đồ là ví dụ khái niệm. Một tệp chỉ có ở commit C4 sẽ xuất hiện khi chọn feature branch, nhưng có thể **không tồn tại** khi chọn `main` hoặc tag `v1.2.0`.

## 3. Mở repository và nhận diện trang Source

Giả sử công ty có workspace `acme-eng`, project `PAYMENTS` và repository private `checkout-api`. Các tên này chỉ phục vụ ví dụ; người học cần sử dụng tài nguyên thật được nhóm cấp quyền.

### 3.1. Mở đúng repository

1. Đăng nhập **Bitbucket Cloud** tại `https://bitbucket.org` bằng tài khoản có quyền truy cập.
2. Chọn workspace của nhóm, tìm project phù hợp, rồi mở repository `checkout-api`. Nếu có nhiều repository tên tương tự, đối chiếu **workspace + repository slug**.
3. Trong vùng điều hướng repository, chọn **Source**. Tùy phiên bản giao diện, mục điều hướng có thể nằm bên trái hoặc trong menu repository.
4. Kiểm tra tên repository và **branch/tag đang được chọn** phía trên danh sách tệp trước khi mở một đường dẫn.

Địa chỉ repository giả định:

```text
https://bitbucket.org/acme-eng/checkout-api
```

Với repository private, người không có quyền đọc có thể gặp thông báo không tìm thấy hoặc không được truy cập. **Biết URL không đồng nghĩa có quyền đọc mã.** Thành viên thường cần quyền **Read** trở lên tại repository hoặc quyền kế thừa từ project.

### 3.2. Các vùng thường thấy trên trang Source

| Vùng giao diện | Dùng để làm gì? | Điều cần kiểm tra |
| --- | --- | --- |
| **Tên workspace / repository** | Xác nhận kho mã đang xem. | Tránh nhầm repository có tên gần giống. |
| **Branch selector** | Chuyển nhánh và, tùy giao diện, chọn tham chiếu khác. | Nhánh hiện được chọn có đúng yêu cầu không? |
| **Cây thư mục / file list** | Mở folder, xem file tại phiên bản đang chọn. | Tệp thuộc đường dẫn và phiên bản nào? |
| **Filter files** | Lọc theo **tên tệp** khi duyệt. | Không nhầm lọc tên với tìm chuỗi trong nội dung mã. |
| **Breadcrumb / đường dẫn** | Biết đang ở cấp thư mục nào và quay về thư mục cha. | Đường dẫn có đúng chỗ cần kiểm tra không? |
| **Nội dung tệp** | Xem mã, văn bản hoặc bản xem trước được hỗ trợ. | Tệp có phải dạng văn bản và được Git theo dõi? |
| **History / Diff / Commits** | Tra cứu thay đổi của tệp hoặc các commit. | Muốn xem một snapshot hay muốn so sánh thay đổi? |

Tên và vị trí một số nút có thể được Atlassian điều chỉnh. Hãy dựa vào **chức năng** và nhãn gần nhất trong giao diện thật thay vì ghi nhớ tọa độ một nút từ ảnh chụp cũ.

## 4. Duyệt cây thư mục và mở tệp

Repository ví dụ có cấu trúc như sau tại nhánh `main`:

```text
checkout-api/
├── README.md
├── package.json
├── package-lock.json
├── bitbucket-pipelines.yml
├── docs/
│   ├── architecture.md
│   └── api-contract.md
├── src/
│   ├── index.ts
│   ├── config.ts
│   └── checkout/
│       ├── calculate-total.ts
│       └── validate-cart.ts
└── test/
    └── checkout.spec.ts
```

### 4.1. Đi từ thư mục gốc tới tệp cần xem

1. Mở **Source** và chọn `main` trong bộ chọn nhánh.
2. Tại thư mục gốc, nhấp `src` để mở danh sách con.
3. Nhấp `checkout`, sau đó chọn `validate-cart.ts`.
4. Đọc đường dẫn/breadcrumb để xác nhận tệp: `src/checkout/validate-cart.ts`.
5. Đọc nội dung hiển thị, dùng số dòng nếu cần thảo luận về một đoạn code.
6. Dùng breadcrumb hoặc đường dẫn điều hướng trở lại `src` hoặc gốc repository.

Các bước này là **đọc mã**, không thay đổi commit hay tạo pull request. Khi nhấp vào một thư mục, bạn đang chuyển vị trí trong **cùng snapshot**; khi chọn branch/tag khác, bạn yêu cầu hiển thị **snapshot khác**.

### 4.2. Lọc tên tệp và tìm nội dung mã là hai việc khác nhau

Nếu biết tên tệp nhưng không nhớ thư mục, hãy dùng trường **Filter files** trên Source để tìm theo tên. Ví dụ tìm `validate-cart.ts` hoặc `package.json`. Lọc tên tệp hữu ích khi repository có nhiều thư mục.

Nếu cần tìm **ký tự trong nội dung** như `calculateTotal`, sử dụng khả năng **Code search** của Bitbucket khi có trong giao diện và phạm vi quyền/gói sử dụng. Bitbucket Cloud có thể cho chọn loại tìm kiếm **Files** hoặc **Code** trong ô tìm kiếm. Kết quả tìm kiếm và khả năng lập chỉ mục có thể khác với những gì trang Source đang hiển thị.

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Biết `README.md`, muốn mở nhanh. | Source → Filter files → chọn tên tệp. |
| Muốn biết `src/checkout` chứa những gì. | Source → mở thư mục và xem cây con. |
| Muốn tìm chỗ gọi `calculateTotal(` trong mã. | Code search; kiểm tra lại branch và tệp được trả về. |
| Muốn xem chỉ các tệp đã thay đổi bởi một PR. | Pull requests → PR cần xem → **Files changed**; đây là diff, không phải toàn bộ cây mã. |
| Muốn xem nội dung của repository tại một commit cụ thể. | Dùng commit trên trang Commits hoặc URL Source tham chiếu commit SHA. |

### 4.3. Những tệp có thể không hiện hoặc không xem trước được

- **Tệp chưa commit hoặc chưa push:** Chỉ có trên máy cá nhân thì chưa nằm trong Source của Bitbucket.
- **Tệp bị loại khỏi Git:** Thư mục `node_modules/`, tệp `.env` hoặc tệp trong `.gitignore` thường không xuất hiện nếu chưa từng được Git theo dõi. Bản thân `.gitignore` có thể có trong repository.
- **Thư mục trống:** Git không theo dõi thư mục trống độc lập, nên thư mục chưa chứa tệp được commit sẽ không xuất hiện.
- **Tệp nhị phân, tệp rất lớn hoặc tệp Git LFS:** Bộ xem trước có thể không render toàn bộ nội dung; việc thấy một pointer LFS hoặc tùy chọn tải xuống không có nghĩa dữ liệu nhị phân đã bị mất.
- **Git submodule:** Có thể được trình bày như một tham chiếu tới repository/commit khác, không phải một thư mục tệp thông thường của repository đang xem.
- **Tệp đã bị xóa trên nhánh đang chọn:** Có thể vẫn nằm ở commit/tag trước đó; cần đổi phiên bản để tra cứu.

Khi không thấy tệp, hãy kiểm tra **đường dẫn → branch/tag → commit → quyền truy cập**, rồi mới kết luận file không tồn tại.

## 5. Chuyển nhánh trên giao diện Source

Đây là tình huống sử dụng phổ biến nhất khi muốn xác minh code mà một thành viên mới push nhưng chưa được merge vào `main`.

### 5.1. Quy trình chọn branch

1. Trên trang **Source** của repository, mở **branch selector** ở phía trên danh sách tệp.
2. Kiểm tra nhánh đang được chọn, ví dụ `main`.
3. Tìm/chọn nhánh cần xem, ví dụ `feature/new-checkout`. Nếu có ô tìm kiếm, nhập một phần tên nhánh.
4. Đợi trang Source hiển thị lại; đối chiếu nhãn nhánh đang chọn.
5. Duyệt lại đường dẫn `src/checkout/validate-cart.ts` và quan sát nội dung ở **feature branch**.
6. Chọn lại `main` nếu muốn trở về cây thư mục của nhánh chính.

Theo tài liệu Atlassian, các nhánh được push lên repository có thể được chọn qua **branches dropdown** trên trang Source. Nếu danh sách dài, có thể vào **Branches** trong điều hướng repository để lọc, tìm và mở thông tin nhánh. Xem thêm: [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/).

### 5.2. Ví dụ: tệp có trên feature branch nhưng chưa có trên main

Giả sử tại `main`:

```text
src/checkout/
├── calculate-total.ts
└── validate-cart.ts
```

Nhưng trên `feature/new-checkout`:

```text
src/checkout/
├── calculate-total.ts
├── validate-cart.ts
└── checkout-controller.ts
```

Sau khi chọn feature branch, người học nhìn thấy `checkout-controller.ts`. Khi chọn lại `main`, tệp đó không còn trong cây hiển thị nếu chưa được merge. Đây là kết quả mong đợi của việc xem **hai snapshot Git khác nhau**.

**Không nhầm với thao tác local:** Chọn nhánh trong Source không làm cập nhật bản clone. Khi muốn chạy hoặc sửa mã của nhánh ấy trên máy, bạn vẫn cần Git:

```bash
git fetch origin
git switch --track origin/feature/new-checkout
```

Lệnh trên **chỉ là minh họa**, giả sử nhánh cục bộ cùng tên chưa tồn tại và remote tên `origin`; nếu nhánh đã tồn tại, dùng `git switch feature/new-checkout` sau khi fetch. Bài học này tập trung vào việc **xem trên web**, nên không bắt buộc chạy lệnh Git.

### 5.3. Mối liên hệ giữa Source và Pull request

Một pull request thường đề xuất đưa **source branch** vào **destination branch**. Ví dụ:

```text
Source branch      feature/new-checkout
Destination branch main
```

- Mở Source tại `feature/new-checkout` giúp xem **toàn bộ cây tệp của nhánh nguồn**.
- Mở Source tại `main` giúp xem **toàn bộ cây tệp của nhánh đích**.
- Mở **Pull requests → Files changed** giúp xem **diff giữa các trạng thái PR được tính theo ngữ cảnh PR**, thuận tiện review những dòng thay đổi.

Hai trang trả lời những câu hỏi khác nhau. Nếu cần đánh giá tác động thay đổi, dùng diff của PR; nếu cần đọc file liên quan nhưng không bị sửa trong PR, duyệt cây Source của đúng nhánh.

## 6. Chọn tag và xem mã nguồn tại phiên bản phát hành

### 6.1. Tag dùng để đánh dấu điểm nào?

Giả sử nhóm tạo tag `v1.2.0` khi phát hành. Sau đó nhánh `main` có thêm một số commit cho `v1.3.0`. Muốn tìm **code của bản đã phát hành**, cần xem commit được tag `v1.2.0` trỏ tới, thay vì mặc định đọc `main` mới nhất.

| Khi xem... | Nội dung nhận được |
| --- | --- |
| `main` hôm nay | Commit đầu nhánh `main` hiện tại; có thể có sửa đổi sau phát hành. |
| `feature/new-checkout` | Commit đầu nhánh đang phát triển; có thể chứa mã chưa qua review. |
| `v1.2.0` | Commit được tag phiên bản đó trỏ tới; phù hợp đối chiếu bản phát hành. |
| SHA commit cụ thể | Đúng snapshot của commit xác định bằng hash. |

Thực hành tốt: sử dụng **annotated tag** cho release khi quy trình nhóm yêu cầu thông tin tác giả, ngày và thông điệp. Dù thường được coi là mốc ổn định, **Git tag vẫn có thể bị xóa hoặc dời** bằng thao tác Git có quyền; với truy vết nghiêm ngặt, lưu thêm commit SHA và kiểm tra chính sách bảo vệ tag của nhóm.

### 6.2. Tìm tag trong Bitbucket Cloud

Theo hướng dẫn chính thức của Atlassian, có cách ổn định để tìm tag ngay từ lịch sử commit:

1. Mở repository trong Bitbucket Cloud.
2. Chọn **Commits** ở phần điều hướng repository.
3. Mở bộ lọc phía trên danh sách commit.
4. Chọn thẻ **Tags**; tìm tên `v1.2.0`.
5. Chọn tag cần kiểm tra. Danh sách commit cập nhật theo tag; mở commit đích để xác định **commit SHA** và xem chi tiết.
6. Để xem toàn bộ cây tại điểm phát hành, dùng khả năng mở Source theo commit/ref của giao diện hoặc đường dẫn Source tham chiếu commit SHA như phần 7.

Nếu giao diện Source hiện tại có **tab Tags** trong bộ chọn ref, có thể chọn trực tiếp `v1.2.0` ở đó và xác minh nhãn đã chọn. Trên các phiên bản giao diện không có tab đó, dùng **Commits → Tags** rồi mở commit/Source như trên. Cách trình bày menu có thể thay đổi; đừng nhầm tab Tags của trang Commits với trang Branches.

**Chọn tag chỉ để xem nội dung** khác với thao tác **Create tag** (tạo ref mới) hay **Create branch from tag** (tạo nhánh mới). Đối với bài này, chỉ cần đọc nên không tạo hoặc sửa tag.

### 6.3. So sánh hai phiên bản

Nếu muốn biết `v1.2.0` khác `v1.3.0` ở đâu:

1. Từ repository, mở menu **More actions (...)** hoặc tùy chọn tương đương.
2. Chọn **Compare branches or tags** nếu giao diện cung cấp.
3. Ở hai bộ chọn ref, chọn `v1.2.0` và `v1.3.0` (hoặc so sánh tag với `main`).
4. Chọn **Compare**, đọc diff và danh sách commit trong kết quả.
5. Ghi rõ **thứ tự hai phía so sánh** trước khi kết luận tệp nào được thêm hay xóa.

Việc so sánh có thể hỗ trợ đánh giá thay đổi giữa hai bản phát hành. Tuy nhiên, **tag không tự chứng minh mã đó đã triển khai lên production**: cần đối chiếu kết quả Pipelines, release record hoặc hệ thống triển khai của nhóm để xác nhận phiên bản đang chạy.

## 7. Chia sẻ liên kết tới đúng tệp và đúng phiên bản

Khi trao đổi qua PR, Jira, tài liệu thiết kế hoặc báo lỗi, liên kết chỉ tới `main` có thể thay đổi ý nghĩa sau các lần push mới. Bitbucket Cloud có đường dẫn Source với cấu trúc tham chiếu phiên bản (ref hoặc commit SHA):

```text
https://bitbucket.org/<workspace>/<repo>/src/<commitish>/<path/to/file>
```

Trong đó `commitish` có thể là **branch**, **tag** hoặc **commit SHA**; `path/to/file` là đường dẫn trong repository. Ví dụ giả định:

```text
# Theo nhánh: nội dung có thể đổi khi branch có commit mới
https://bitbucket.org/acme-eng/checkout-api/src/main/src/checkout/validate-cart.ts

# Theo tag: thường ổn định khi nhóm không di chuyển tag
https://bitbucket.org/acme-eng/checkout-api/src/v1.2.0/src/checkout/validate-cart.ts

# Theo commit: ví dụ mã hash minh họa, không phải một commit có thật
https://bitbucket.org/acme-eng/checkout-api/src/9c2e7d1a/src/checkout/validate-cart.ts
```

**Ưu tiên liên kết tới commit SHA đầy đủ** khi review một lỗi có tính truy vết cao hoặc làm tài liệu kiểm toán. Hash viết tắt chỉ nhằm minh họa ở ví dụ; trong thực tế, hãy sao chép link do giao diện tạo từ commit cụ thể. Với nhánh chứa dấu gạch chéo (như `feature/new-checkout`), **không tự ghép chuỗi URL**; nên mở nhánh trong giao diện rồi sao chép URL hiện ra để tránh lỗi mã hóa hoặc phân tích đường dẫn.

Bitbucket cũng cho phép liên kết tới **một hoặc nhiều dòng của tệp** bằng cách chọn số dòng trong chế độ xem mã rồi sao chép URL trình duyệt. Khi ghi nhận bug:

```text
Repository: checkout-api
Ref: v1.2.0
Commit SHA: <SHA thực tế của tag>
File: src/checkout/validate-cart.ts
Lines: 48-62 (nếu phù hợp)
Hiện tượng: logic kiểm tra số lượng cho phép giá trị âm
```

Liên kết vẫn tuân theo quyền repository; người nhận **phải được cấp quyền đọc** nếu đó là repository private. Không sao chép nội dung nhạy cảm của mã nguồn sang tài liệu công khai chỉ vì người nhận không mở được link.

## 8. Thực hành: tìm một tệp trên ba mốc mã nguồn

**Bối cảnh.** Nhóm `PAYMENTS` có repository `checkout-api`. Một bản release `v1.2.0` xuất hiện lỗi tính tổng giỏ hàng. Lập trình viên đang có nhánh `feature/new-checkout` để sửa lỗi; nhánh `main` đã thay đổi nhưng chưa chắc trùng với mã đang chạy production.

### 8.1. Chuẩn bị

Để làm trên repository thực tế, cần:

- Tài khoản có **quyền Read** hoặc cao hơn với repository;
- Repository có tối thiểu hai nhánh và một tag/commit phù hợp;
- Biết trước tên repository và một đường dẫn cần kiểm tra.

Nếu nhóm chưa có các ref trên, người học có thể thực hành **đọc** trên repository được cấp quyền khác. Không tạo branch/tag hoặc chỉnh sửa tệp chỉ để đáp ứng bài này khi chưa được giao quyền.

### 8.2. Thực hiện và ghi nhận

**Nhiệm vụ A — Xem mã hiện tại trên main.**

1. Mở repository và chọn **Source → main** (hoặc nhánh mặc định thực tế).
2. Duyệt `src/checkout/validate-cart.ts`.
3. Ghi lại đường dẫn, ref, commit hiển thị và nội dung logic cần kiểm tra.

**Nhiệm vụ B — Kiểm tra thay đổi chưa merge.**

1. Trên Source, đổi branch sang `feature/new-checkout`.
2. Mở lại đúng đường dẫn.
3. Ghi nhận tệp còn tồn tại không và có gì khác so với `main`.
4. Nếu đang review một PR cụ thể, mở thêm tab **Files changed** của PR để thấy diff của thay đổi.

**Nhiệm vụ C — Tra cứu bản đã phát hành.**

1. Vào **Commits → Tags**, tìm `v1.2.0`.
2. Chọn tag và xác định commit SHA tương ứng.
3. Mở cây Source của ref/commit đó; tìm cùng tệp.
4. Ghi lại kết quả và chia sẻ link gắn với commit SHA nếu cần báo lỗi.

Mẫu bảng ghi nhận:

| Ref đã xem | Commit SHA thực tế | Tệp có tồn tại? | Điểm khác biệt hoặc ghi chú |
| --- | --- | --- | --- |
| `main` | Ghi khi thực hành | Có/Không | Nội dung tại nhánh chính |
| `feature/new-checkout` | Ghi khi thực hành | Có/Không | Thay đổi chưa hợp nhất |
| `v1.2.0` | Ghi khi thực hành | Có/Không | Mã tại mốc phát hành |

**Kết quả đạt yêu cầu:** Người học xác định được một tệp trên từng ref, giải thích vì sao cùng một đường dẫn có thể chứa nội dung khác nhau, và tạo được liên kết chứa commit SHA để đồng đội mở đúng trạng thái mã nguồn.

## 9. Lỗi thường gặp khi duyệt mã

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tệp tìm thấy ở feature branch nhưng không thấy ở main. | Chưa merge, đường dẫn bị đổi, hoặc tệp đã bị xóa ở một nhánh. | Xác nhận ref đang chọn; xem commit/PR diff để tìm lần thay đổi. |
| Không thấy nhánh vừa tạo trên máy. | Nhánh chỉ tồn tại cục bộ, chưa push lên remote; hoặc đang xem sai repository. | Kiểm tra `git push` của người tạo và đúng workspace/repository; xem mục Branches. |
| Tag phát hành không hiện trong Source selector. | Giao diện lọc khác nhau hoặc tag chưa có trên remote. | Vào **Commits → Tags** để tìm; xác nhận tag đã được push. |
| Tệp biến mất khi chọn tag cũ. | Tệp chưa tồn tại ở commit của tag hoặc đã ở đường dẫn khác. | Xem snapshot của tag và lịch sử tệp thay vì kết luận mất dữ liệu. |
| Filter files không tìm được tên hàm trong nội dung. | Filter files chủ yếu lọc theo **tên tệp**. | Dùng Code search để tìm trong nội dung mã. |
| Click link nhưng không mở được file trong repo private. | Người nhận thiếu quyền hoặc link trỏ tới ref/path không tồn tại. | Kiểm tra Read permission, commit SHA, repository slug và path. |
| Trang không hiển thị bản xem trước tệp. | Tệp nhị phân/quá lớn, LFS hoặc lỗi trình duyệt. | Kiểm tra khả năng tải file, thông tin LFS; thử trình duyệt khác hoặc công cụ Git khi được phép. |
| Đã chọn branch trên web nhưng terminal vẫn ở main. | Chọn branch trên **Source** không làm thay đổi bản clone cục bộ. | Dùng Git fetch/switch riêng nếu cần làm việc trên máy. |
| Link trỏ đến main giờ hiển thị dòng khác lúc review. | Branch đã tiến thêm commit. | Chia sẻ permalink có commit SHA và số dòng. |

### 9.1. Những giới hạn cần nhớ

- Cây Source là **snapshot của các tệp được Git theo dõi** ở ref đang chọn; không phải trình duyệt tệp của máy chủ đang chạy ứng dụng.
- Trạng thái một nhánh trên Bitbucket phản ánh các commit đã có **trên remote**, không bao gồm thay đổi cục bộ chưa push.
- Một tag thường đại diện cho mốc phát hành nhưng **không phải bằng chứng deploy**.
- Quyền Read cho phép xem mã nhưng không cấp quyền push hoặc sửa cấu hình repository.
- Việc mở thư mục/tệp và đổi ref để xem là hoạt động đọc; **Edit**, **Commit**, **Create branch**, **Create tag** và thao tác PR có thể ghi thay đổi và cần quyền/quy trình riêng.
- Tệp `bitbucket-pipelines.yml` trong Source cho biết **cấu hình được lưu ở ref đó**; để biết một job đã chạy thành công hay chưa, cần xem Pipelines ở đúng commit/branch/tag.

## 10. Câu hỏi tự kiểm tra

**Câu 1.** Trên Bitbucket Source, bạn đang xem `main` và chuyển sang `feature/new-checkout`. Git trên máy đã chuyển nhánh theo chưa?  
**Đáp án:** Chưa. Đây là thao tác đổi snapshot được hiển thị trên web, không tác động đến working tree cục bộ.

**Câu 2.** Bạn thấy `src/new-handler.ts` trên feature branch nhưng không thấy trên main. Kết luận nào phù hợp nhất?  
**Đáp án:** Hai ref đang trỏ tới trạng thái Git khác nhau; tệp có thể chưa được merge hoặc đã bị đổi/xóa ở một nhánh. Kiểm tra commit và PR trước khi kết luận.

**Câu 3.** Muốn tìm tag `v1.2.0` mà Source selector không có tab Tags, bạn có đường đi nào theo tài liệu Cloud?  
**Đáp án:** **Commits → bộ lọc → Tags → tìm và chọn `v1.2.0`**, sau đó xác định commit SHA và mở Source tại ref/commit đó.

**Câu 4.** Muốn chia sẻ mã của một lỗi để sáu tháng sau vẫn chỉ về đúng phiên bản, nên dùng link theo `main` hay commit SHA?  
**Đáp án:** Link theo **commit SHA** giúp xác định đúng snapshot hơn link theo nhánh có thể tiến thêm commit.

**Câu 5.** Khi gõ tên hàm vào `Filter files` nhưng không thấy kết quả, bạn nên làm gì?  
**Đáp án:** `Filter files` là lọc theo tên file. Hãy sử dụng **Code search** nếu cần tìm nội dung bên trong mã.

**Câu 6.** Một thành viên chỉ có quyền Read có thể xem cây thư mục của repository private đã được cấp quyền và đổi ref trên web không?  
**Đáp án:** Có, nếu các ref và tệp đó tồn tại và quyền cho phép đọc repository. Read không cho phép push vào repository nguồn.

**Câu 7.** Tag `v1.2.0` cho thấy cấu hình `bitbucket-pipelines.yml`. Có thể kết luận chính commit đó đã deploy lên production không?  
**Đáp án:** Không. Cần kiểm tra log Pipelines, hệ thống phát hành và deployment record thực tế.

**Câu 8.** Khi review một PR, nên dùng Source hay Files changed?  
**Đáp án:** Dùng **Files changed** để xem phần diff của PR; dùng **Source** trên nhánh phù hợp để đọc toàn bộ tệp, kể cả tệp không thay đổi trong PR.

## 11. Ghi nhớ

**Mở đúng repository → chọn đúng branch/tag/commit → duyệt đúng đường dẫn → xác minh phiên bản → chia sẻ link có commit SHA.** Trang Source giúp đọc toàn bộ cấu trúc tệp, trong khi Branches và Commits/Tags giúp chọn điểm lịch sử cần quan sát. Khi cần review thay đổi, dùng thêm diff của pull request; khi cần xác nhận bản phát hành, đối chiếu commit/tag với thông tin Pipelines và triển khai. Mọi thao tác duyệt mã trên web vẫn chịu quyền truy cập do workspace, project và repository quản lý.

### Tài liệu tham khảo chính thức

- [Atlassian — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/): cách mở Source, chọn file, Filter files, History và Diff.
- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): cách xem các nhánh trong branch dropdown của Source.
- [Atlassian — List branches in a repository](https://support.atlassian.com/bitbucket-cloud/docs/list-branches-in-a-repository/): mục Branches và khả năng lọc nhánh.
- [Atlassian — Repository tags](https://support.atlassian.com/bitbucket-cloud/docs/repository-tags/): tag, cách tìm tag trong Commits và so sánh branch/tag.
- [Atlassian — Hyperlink to source code in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/hyperlink-to-source-code-in-bitbucket/): cấu trúc URL Source theo ref/commit SHA và link tới dòng mã.
- [Atlassian — Search in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/): phân biệt tìm file và tìm code theo phạm vi.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): cây file thay đổi và diff của pull request.
