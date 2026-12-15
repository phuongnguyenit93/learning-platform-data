# Mối quan hệ giữa tài khoản, workspace, project và repository trong Bitbucket

Khi bắt đầu làm việc với Bitbucket, bạn có thể gặp bốn tên gọi **account (tài khoản)**, **workspace**, **project** và **repository**. Chúng liên quan chặt chẽ nhưng đảm nhiệm những việc khác nhau: tài khoản xác định *ai* đang thao tác; workspace xác định *nhóm hoặc phạm vi quản lý*; project nhóm các công việc liên quan; còn repository lưu mã nguồn Git và là nơi nhóm thực hiện các thay đổi.

Bài học sử dụng **Bitbucket Cloud** làm bối cảnh chính. Giao diện, tên quyền và đường dẫn của **Bitbucket Data Center** có thể khác; khi áp dụng trên Data Center, cần đối chiếu tài liệu của phiên bản đang dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bốn khái niệm và mô tả đúng quan hệ giữa chúng.
- Tìm được repository từ workspace và project, đọc đúng đường dẫn Git.
- Hiểu vì sao có tài khoản hoặc là thành viên workspace chưa chắc đã được quyền thao tác trên mọi repository.
- Chọn cách tổ chức project và repository phù hợp khi một nhóm cùng phát triển, review và phát hành phần mềm.

## 1. Bốn cấp độ, bốn trách nhiệm

| Khái niệm | Trả lời câu hỏi | Trách nhiệm chính | Ví dụ minh họa |
| --- | --- | --- | --- |
| **Tài khoản Atlassian** | *Ai đang đăng nhập?* | Danh tính cá nhân, xác thực, tham gia các workspace và thực hiện hành động theo quyền được cấp. | Tài khoản của An hoặc Bình |
| **Workspace** | *Mã nguồn thuộc phạm vi quản lý nào?* | Không gian cộng tác của một cá nhân/nhóm/tổ chức; quản lý thành viên, nhóm quyền, dự án và repository cùng các thiết lập cấp workspace. | `atlas-dev` |
| **Project** | *Các repository này phục vụ sản phẩm/lĩnh vực nào?* | Nhóm các repository có liên quan để dễ tìm kiếm, tổ chức và quản trị. | `WEB` – Nền tảng web |
| **Repository** | *Mã nguồn và lịch sử Git nằm ở đâu?* | Chứa commit, branch, tag, lịch sử thay đổi; gắn với pull request, review, kiểm tra và cấu hình liên quan đến repository. | `portal-api` |

Một cách ghi nhớ: **account là danh tính truy cập; workspace là phạm vi sở hữu; project là nhóm tổ chức; repository là kho Git thực tế**.

### Sơ đồ quan hệ

```mermaid
flowchart TB
    A["Tài khoản An"] -. "là thành viên" .-> W["Workspace: atlas-dev"]
    B["Tài khoản Bình"] -. "là thành viên" .-> W
    A -. "cũng có thể tham gia" .-> W2["Workspace: lab-team"]

    W --> P1["Project: WEB"]
    W --> P2["Project: MOBILE"]
    P1 --> R1["Repository: portal-api"]
    P1 --> R2["Repository: portal-ui"]
    P2 --> R3["Repository: mobile-app"]
```

Đọc sơ đồ từ hai phía:

- **Quan hệ thành viên:** An và Bình dùng tài khoản riêng để vào cùng workspace. Một tài khoản có thể tham gia nhiều workspace, mỗi nơi có quyền khác nhau.
- **Quan hệ tổ chức tài nguyên:** Một workspace có thể có nhiều project; mỗi project nhóm những repository liên quan. Một repository thuộc phạm vi của một workspace tại một thời điểm.

Sơ đồ biểu diễn cấu trúc dễ gặp trong Bitbucket Cloud. Project là lớp tổ chức repository, **không phải một repository Git cha**; repository `portal-api` và `portal-ui` vẫn có lịch sử Git, branch và pull request riêng.

## 2. Tài khoản: danh tính để cộng tác

Trong Bitbucket Cloud, người học thường đăng nhập bằng **tài khoản Atlassian**. Tài khoản giúp hệ thống nhận biết người tạo pull request, bình luận review hoặc quản trị tài nguyên. Commit có thông tin tác giả do Git ghi nhận và có thể được Bitbucket liên kết với người dùng khi danh tính phù hợp. Khi một nhóm làm việc chung, mỗi thành viên nên dùng tài khoản riêng để có lịch sử thao tác rõ ràng và có thể cấp/thu hồi quyền theo người.

Ví dụ, An có thể là quản trị viên ở workspace `atlas-dev` nhưng chỉ có quyền đọc một số repository trong workspace `lab-team`. **Quyền gắn với phạm vi tài nguyên và cách cấp quyền**, không tự suy ra từ việc An dùng cùng một tài khoản đăng nhập.

Cần phân biệt **danh tính của người dùng** với **quyền sở hữu tài nguyên**. Người tạo repository không nhất thiết là người duy nhất có thể quản lý repository đó. Repository thuộc workspace, còn quyền quản trị và cộng tác được xác định bởi thiết lập của workspace/project/repository.

## 3. Workspace: ranh giới quản lý và cộng tác

Workspace là không gian làm việc chứa các project và repository của nhóm. Đây cũng là nơi nhóm tổ chức thành viên, nhóm quyền và nhiều thiết lập ở cấp workspace.

Ví dụ, công ty Atlas có nhóm phát triển ứng dụng và tạo workspace `atlas-dev`. Khi nhân viên mới tham gia, nhóm quản trị thêm họ vào workspace hoặc cấp quyền cần thiết theo cơ chế đang áp dụng. Các repository của dự án công ty nên được đặt trong workspace do nhóm quản lý để có thể tiếp tục duy trì khi một cá nhân chuyển công việc.

Workspace có **định danh riêng (workspace ID/slug)**. Trong Bitbucket Cloud, định danh này xuất hiện trong địa chỉ repository:

```text
https://bitbucket.org/<workspace-id>/<repository-slug>
```

Với ví dụ ở trên:

```text
https://bitbucket.org/atlas-dev/portal-api
```

Không nên nhầm workspace với tài khoản đang đăng nhập: một người có thể tham gia nhiều workspace, và một workspace có thể có nhiều thành viên. Việc được thêm làm thành viên workspace cũng **không đồng nghĩa** với việc có mọi quyền đọc, ghi, merge hoặc quản trị trên tất cả repository riêng tư bên trong; quyền thực tế tùy cấu hình và chính sách của nhóm.

## 4. Project: nhóm repository theo mục đích

Project giúp tổ chức các repository cùng phục vụ một sản phẩm, hệ thống hoặc bộ phận. Ví dụ:

| Project trong `atlas-dev` | Repository | Mục đích |
| --- | --- | --- |
| `WEB` | `portal-ui`, `portal-api` | Giao diện và API của cổng thông tin |
| `MOBILE` | `mobile-app`, `mobile-sdk` | Ứng dụng và thư viện di động |
| `PLATFORM` | `infra-config`, `shared-ci` | Cấu hình hạ tầng và tài nguyên CI dùng chung |

Tùy cấu hình Bitbucket Cloud, project có thể có tên, khóa định danh và những thiết lập hoặc quyền liên quan. Khi cần phân quyền ở cấp project, hãy kiểm tra khả năng được hỗ trợ của gói và workspace đang sử dụng, đồng thời xác minh quyền hiệu lực ở từng repository.

**Project không chứa commit và branch của riêng nó.** Chẳng hạn, bạn không thể checkout branch của `WEB`; bạn phải chọn một repository cụ thể như `portal-api`.

Project cũng không nhất thiết tạo ra một cấp thư mục trong đường dẫn clone của Bitbucket Cloud. Dù `portal-api` được xếp vào project `WEB`, đường dẫn Git vẫn có dạng `workspace/repository`, không phải `workspace/project/repository`.

## 5. Repository: nơi làm việc với Git và pull request

Repository là đơn vị chứa mã nguồn và lịch sử Git. Đây là nơi các thành viên thực hiện vòng đời thay đổi thường gặp:

1. Clone repository về máy và tạo branch cho tính năng hoặc sửa lỗi.
2. Commit rồi push branch lên Bitbucket.
3. Tạo **pull request** trong repository để đề nghị nhập thay đổi vào branch đích.
4. Nhờ đồng đội review, áp dụng các quy tắc kiểm tra/merge được cấu hình.
5. Merge khi điều kiện được đáp ứng; quy trình CI/CD có thể chạy bằng **Bitbucket Pipelines** hoặc cơ chế tích hợp khác.

Ví dụ với repository `portal-api`:

```bash
git clone https://bitbucket.org/atlas-dev/portal-api.git
cd portal-api
git switch -c feature/add-search
# Chỉnh sửa mã nguồn và commit thay đổi
git push -u origin feature/add-search
```

Lệnh minh họa giả định người thực hiện có quyền truy cập và đã cấu hình xác thực Git phù hợp. Repository ví dụ là tên giả định, không phải một URL được xác nhận tồn tại. Khi đã push, thành viên mở Bitbucket để tạo pull request từ `feature/add-search` tới branch đích mà nhóm quy định.

Các quy tắc về branch, reviewer, merge checks, webhook và cấu hình Pipelines thường gắn với repository hoặc chịu ảnh hưởng từ chính sách ở cấp quản lý cao hơn. Vì vậy, khi nhận việc, bạn phải biết chính xác **repository nào** đang cần thay đổi, bên cạnh tên project và workspace.

## 6. Quan hệ giữa vị trí tài nguyên và quyền truy cập

**Cấu trúc chứa tài nguyên** và **quyền truy cập** là hai khái niệm khác nhau. Biết đường dẫn đến một repository không có nghĩa là có quyền đọc hay sửa repository đó.

| Tình huống | Điều cần kiểm tra | Cách hiểu đúng |
| --- | --- | --- |
| An có tài khoản Atlassian | An đã được mời/cấp quyền trong workspace nào? | Có tài khoản là điều kiện để đăng nhập, chưa đủ để làm việc với repository riêng tư. |
| Bình được thêm vào workspace | Nhóm quyền và quyền áp dụng cho project/repository nào? | Tư cách thành viên không tự bảo đảm mọi quyền ghi hoặc quản trị. |
| An có thể đọc `portal-api` | An có quyền push branch và tạo PR không? | Quyền xem mã nguồn, quyền ghi và quyền merge có thể bị kiểm soát khác nhau. |
| Bình được phép push | Branch đích có hạn chế và merge checks nào? | Có quyền ghi không có nghĩa là được push trực tiếp hoặc merge vào mọi branch. |
| Repo công khai | Ai được quyền thay đổi repository? | Công khai chủ yếu liên quan đến khả năng xem/clone; thao tác ghi vẫn cần quyền thích hợp. |

Các mức quyền và cơ chế kế thừa phụ thuộc sản phẩm, gói dịch vụ và cấu hình hiện tại. Khi gặp lỗi quyền, kiểm tra theo thứ tự: **đúng tài khoản → đúng workspace → đúng repository → quyền thực tế → quy tắc branch/merge**. Không nên tự suy ra quyền chỉ từ việc nhìn thấy tên project.

### Minh họa phân quyền cho nhóm

Giả sử workspace `atlas-dev` có ba nhóm người:

- **Quản trị viên workspace:** quản lý thành viên và thiết lập cấp workspace theo quyền được phân công.
- **Nhóm backend:** được cấp quyền phát triển ở `portal-api` và có thể chỉ có quyền đọc ở `portal-ui`.
- **Nhóm reviewer:** được phân công review pull request, nhưng điều kiện merge vẫn do quyền và quy tắc đã cấu hình quyết định.

Đây là **thiết kế phân quyền minh họa**, không phải tên các vai trò mặc định áp dụng cho mọi workspace. Khi tổ chức thật, nên cấp quyền tối thiểu cần thiết và kiểm tra lại quyền của từng nhóm tại tài nguyên đích.

## 7. Ví dụ xuyên suốt: tổ chức mã nguồn cho một sản phẩm

Giả sử một nhóm phát triển cổng thông tin khách hàng gồm frontend, backend, mobile và DevOps. Nhóm tạo workspace `atlas-dev` để quản lý tài sản mã nguồn chung.

```text
Tài khoản Atlassian: an@..., binh@..., chi@...
    │  (được cấp quyền cộng tác)
    ▼
Workspace: atlas-dev
    ├── Project: WEB
    │   ├── Repository: portal-ui
    │   └── Repository: portal-api
    ├── Project: MOBILE
    │   └── Repository: mobile-app
    └── Project: PLATFORM
        └── Repository: infra-config
```

Quy trình cho một thay đổi API có thể diễn ra như sau:

1. Trưởng nhóm giao việc “thêm tìm kiếm vào API của portal”. Thông tin đủ rõ cần có là **workspace `atlas-dev`**, **project `WEB`** và **repository `portal-api`**.
2. An dùng tài khoản của mình để truy cập repository; nếu thiếu quyền, người quản trị kiểm tra quyền tại đúng phạm vi.
3. An tạo branch từ nhánh nền của `portal-api`, push commit và mở pull request.
4. Bình review thay đổi trong pull request thuộc `portal-api`; việc nhóm có thêm repository `portal-ui` không làm hai lịch sử Git trở thành một.
5. Các quy tắc merge và Pipelines của repository được áp dụng theo cấu hình thực tế. Lịch sử thay đổi được lưu trong repository để nhóm kiểm tra lại khi cần.

Trong ví dụ này, **workspace** giúp nhóm giữ mã nguồn chung và quản lý thành viên; **project** giúp tìm đúng phạm vi sản phẩm; **repository** là nơi thực sự diễn ra hoạt động Git; **tài khoản** gắn trách nhiệm của từng người vào các hành động.

## 8. Khi nào tạo project mới, khi nào tạo repository mới?

Khi mở rộng hệ thống, hãy phân biệt hai nhu cầu:

| Nhu cầu thực tế | Cách tổ chức thường phù hợp | Lý do |
| --- | --- | --- |
| Có một nhóm repository mới cùng phục vụ sản phẩm khác | Tạo **project** mới trong workspace hiện có | Gom và điều hướng các repository theo mục đích. |
| Cần một lịch sử Git, branch và vòng đời thay đổi độc lập | Tạo **repository** mới | Mỗi repo có mã nguồn và quản lý thay đổi riêng. |
| Có nhiều thành phần chung một lịch sử và được quản lý như một mã nguồn | Cân nhắc một repository kiểu **monorepo** | Chọn theo quy trình build, quyền truy cập và tổ chức đội ngũ; project không quyết định kiến trúc Git. |
| Nhóm/tổ chức khác cần phạm vi quản trị riêng biệt | Cân nhắc **workspace** riêng | Tách phạm vi thành viên và quản lý, có thêm chi phí cộng tác, quyền và vận hành. |

Ví dụ, `portal-ui` và `portal-api` có thể là hai repository thuộc cùng project `WEB`. Nếu nhóm quyết định gom chúng thành monorepo, đó là một **quyết định về cấu trúc Git**, không phải thao tác “gộp project”.

Không nên tạo workspace riêng chỉ vì có thêm một repository; cũng không nên đặt mọi thành phần vào một repository chỉ vì chúng thuộc cùng một project. Cân nhắc ranh giới quyền truy cập, nhịp phát hành, trách nhiệm bảo trì và mức độ dùng chung mã nguồn.

## 9. Các nhầm lẫn thường gặp

**Nhầm 1: “Tôi đã có tài khoản Bitbucket, vậy tôi xem được mọi repo của công ty.”**  
Sai. Người dùng cần được cấp quyền phù hợp với repository riêng tư; tài khoản và quyền là hai chuyện khác nhau.

**Nhầm 2: “Một workspace chỉ dành cho một người.”**  
Sai. Workspace có thể dùng cho cả nhóm; người dùng cũng có thể là thành viên ở nhiều workspace.

**Nhầm 3: “Project là một kho Git lớn chứa các repo con.”**  
Sai. Project là cách tổ chức các repository. Commit, branch, tag và pull request thuộc về repository cụ thể.

**Nhầm 4: “Muốn clone repo phải chèn project key vào URL.”**  
Với Bitbucket Cloud, URL thường có dạng `bitbucket.org/workspace-id/repository-slug`. Hãy sao chép URL clone tại chính repository để tránh nhầm với đường dẫn của Bitbucket Data Center.

**Nhầm 5: “Đã push được thì chắc chắn merge được vào branch chính.”**  
Sai. Quyền ghi, giới hạn branch, yêu cầu review và merge checks có thể ngăn merge dù người dùng đã push lên branch của mình.

**Nhầm 6: “Repo nằm trong tài khoản người tạo nên người đó nghỉ việc là mất toàn bộ repo.”**  
Trong mô hình nhóm, repository được quản lý trong workspace. Nên dùng workspace do tổ chức quản trị, phân quyền nhiều người có trách nhiệm và tránh phụ thuộc vào một tài khoản cá nhân.

## 10. Bài thực hành tự kiểm tra

Không cần tạo tài nguyên thật, hãy quan sát một repository Bitbucket Cloud mà bạn được phép truy cập và trả lời:

1. Tài khoản nào đang đăng nhập? Tài khoản đó thuộc workspace nào có liên quan?
2. Trong URL `https://bitbucket.org/atlas-dev/portal-api`, đâu là workspace ID, đâu là repository slug? Có project key trong URL không?
3. Repository thuộc project nào? Hãy tìm một repository khác cùng project và giải thích vì sao chúng vẫn có lịch sử Git riêng.
4. Nếu không thể push vào branch chính, bạn cần kiểm tra những quyền và quy tắc nào?
5. Nếu muốn thêm một ứng dụng mobile với vòng đời phát hành riêng, bạn sẽ đề xuất project/repository thế nào? Giải thích dựa trên phạm vi tổ chức và lịch sử Git.

**Gợi ý cho câu 2:** `atlas-dev` là workspace ID; `portal-api` là repository slug; project key không xuất hiện trong URL minh họa.

## Kết luận

Bốn khái niệm kết hợp thành một mô hình cộng tác rõ ràng: **người dùng đăng nhập bằng tài khoản Atlassian, tham gia workspace theo quyền được cấp; workspace tổ chức các project; project nhóm những repository liên quan; mỗi repository lưu mã nguồn Git và các hoạt động phát triển như branch, pull request, review và tích hợp CI/CD**. Khi nhận một công việc, hãy xác định đúng tài khoản, workspace, project, repository và quyền hiệu lực trước khi thao tác.
