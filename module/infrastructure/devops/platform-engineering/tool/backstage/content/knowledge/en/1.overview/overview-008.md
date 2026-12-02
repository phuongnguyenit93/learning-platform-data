# Kiến thức Git, TypeScript, React, Node.js và vận hành cần chuẩn bị

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Tổng quan  
> **Mục tiêu:** Chuẩn bị nền tảng kỹ thuật để xây dựng cổng thông tin lập trình viên bằng Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; từ đó có thể phát triển plugin, tích hợp hệ thống DevOps, quản lý danh tính và triển khai portal an toàn.

## 1. Vì sao cần những kiến thức này?

Backstage là nền tảng xây dựng **Internal Developer Portal (IDP)**. Lập trình viên dùng một giao diện thống nhất để tìm dịch vụ, biết đội nào sở hữu, xem tài liệu, tạo dự án từ khuôn mẫu và truy cập thông tin công cụ vận hành. Bên dưới trải nghiệm đó là các thành phần frontend, backend, kho mã nguồn, API và hạ tầng triển khai.

Backstage sử dụng **TypeScript** làm ngôn ngữ chính, **React** cho giao diện, **Node.js** cho dịch vụ backend, và thường tích hợp với hệ thống quản lý mã nguồn như GitHub/GitLab. Khi chạy thật, portal cần cấu hình danh tính, kết nối dữ liệu, quản lý bí mật, quan sát hoạt động và quy trình triển khai. Vì vậy, việc biết cú pháp từng công nghệ là chưa đủ: người học cần hiểu chúng phối hợp thế nào.

| Nền tảng | Dùng vào việc gì trong Backstage? | Năng lực thực hành cần có |
| --- | --- | --- |
| Git và quy trình cộng tác | Quản lý mã nguồn portal, `catalog-info.yaml`, tài liệu TechDocs và skeleton của Software Templates | Branch, commit, pull request, review, xử lý xung đột, bảo vệ nhánh |
| TypeScript | Khai báo hợp đồng dữ liệu Catalog, props, API, backend plugin và kiểm soát lỗi kiểu | Kiểu dữ liệu, union, interface/type, generic, `async/await`, xử lý `unknown` |
| React | Hiển thị trang, thẻ thông tin, bộ lọc, trạng thái tải dữ liệu và các frontend plugin | Component, props, hooks, trạng thái, vòng đời effect, khả năng truy cập |
| Node.js và hệ sinh thái package | Chạy backend plugin, gọi API của Git/CI/CD, phát triển và build monorepo | Runtime, biến môi trường, HTTP, bất đồng bộ, Yarn, workspace, logging |
| Vận hành và bảo mật | Chạy portal tin cậy, cấp quyền truy cập, quản trị PostgreSQL và tích hợp DevOps | Linux/CLI, Docker, Kubernetes cơ bản, DNS/TLS, secret, SSO, CI/CD, quan sát |

**Mức độ kỳ vọng:** Có thể đọc, sửa và kiểm thử một tính năng nhỏ của portal; đọc được một lỗi build/runtime; và giải thích các phụ thuộc cần thiết để đưa tính năng đó lên môi trường thử nghiệm.

## 2. Bản đồ kiến trúc cần hình dung

~~~mermaid
flowchart LR
  Dev["Lập trình viên"] --> UI["Backstage frontend<br/>React + TypeScript"]
  UI --> BE["Backstage backend<br/>Node.js + TypeScript"]
  BE --> DB[("PostgreSQL")]
  BE --> Git["Git provider<br/>Repository + metadata"]
  BE --> Tools["CI/CD, Kubernetes,<br/>monitoring, cloud API"]
  BE --> Identity["SSO / identity provider"]
  Git --> Docs["TechDocs: Markdown<br/>và cấu hình tài liệu"]
  Git --> Templates["Software Templates<br/>và skeleton dự án"]
~~~

Sơ đồ thể hiện các mối liên hệ điển hình, không áp đặt rằng mọi tính năng đều dùng chung một luồng mạng:

- **Frontend** trình bày trang Catalog, nút tạo dự án, nội dung tài liệu và giao diện plugin. Nó tương tác với các API và quản lý trạng thái người dùng.
- **Backend** xử lý nghiệp vụ, đăng ký plugin/module, kết nối nguồn dữ liệu và thực thi các thao tác cần giữ bí mật, ví dụ dùng token máy chủ để truy vấn Git provider.
- **Software Catalog** mô hình hóa các thực thể như `Component`, `API`, `Resource`, `System`, `Domain`, `Group` và `User`. Metadata thể hiện đối tượng và mối quan hệ sở hữu, nhưng **metadata sở hữu không tự động tạo quyền truy cập**.
- **Software Templates** cho phép thực hiện quy trình tạo tài nguyên/dự án từ mẫu thông qua các bước và action được cấu hình. Cần kiểm soát ai được thực thi action và credential của action.
- **TechDocs** theo mô hình *docs as code*: tài liệu có thể lưu cùng repository và được xây dựng/hiển thị qua hệ thống tài liệu.
- **Vận hành** đảm bảo backend, dữ liệu, định danh, ingress, secret và các tích hợp hoạt động an toàn, có thể quan sát và khôi phục.

Một frontend plugin thường là một package TypeScript/React; một backend plugin thường là package TypeScript chạy trên Node.js. Cách đăng ký extension, plugin và module phụ thuộc phiên bản Backstage và hệ frontend/backend được dự án sử dụng, nên phải đọc API và ví dụ tương ứng với phiên bản được khóa trong repository.

## 3. Git: nền tảng của thay đổi có thể truy vết

### 3.1. Hiểu luồng từ working tree đến pull request

Cần phân biệt:

1. **Working tree:** nội dung file đang sửa ở máy cá nhân.
2. **Staging area (index):** tập thay đổi đã chọn để tạo commit.
3. **Commit:** một mốc thay đổi có thông điệp, lịch sử và người tạo.
4. **Branch:** nhánh phát triển độc lập, thường ngắn hạn cho một yêu cầu.
5. **Remote:** repository trên GitHub, GitLab hoặc hệ thống Git tương đương.
6. **Pull/Merge request:** nơi kiểm tra code, CI và quy trình phê duyệt trước khi tích hợp.

Ví dụ quy trình đề xuất khi thêm owner cho một service Catalog (các lệnh chỉ để thực hành trong repository mẫu của người học):

~~~bash
git status
git switch -c docs/catalog-owner
git diff
git add catalog-info.yaml
git diff --cached
git commit -m "docs: declare catalog owner"
git push -u origin docs/catalog-owner
~~~

Sau khi đẩy nhánh, tạo pull request trên Git provider, mô tả vì sao owner thay đổi, cách kiểm tra và người cần review. Trong thực tế, chỉ push sau khi đã chắc chắn các file được stage đúng phạm vi.

Các lệnh chẩn đoán quan trọng:

~~~bash
git status
git log --oneline --graph --decorate -10
git diff --check
git diff --name-only
git branch -vv
git fetch origin
~~~

`git fetch` lấy trạng thái remote nhưng chưa tự hợp nhất vào nhánh hiện tại. Khi gặp merge conflict, đọc nội dung các đoạn đánh dấu xung đột, hiểu ý nghĩa của cả hai thay đổi, sửa kết quả cuối cùng rồi kiểm tra trước khi commit. Không dùng thao tác ghi đè lịch sử hoặc xóa thay đổi khi chưa biết dữ liệu nào cần giữ.

### 3.2. Git liên quan gì đến Catalog và TechDocs?

Ví dụ một mô tả thực thể lưu trong repository:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Ở đây:

- `kind: Component` mô tả một thành phần phần mềm.
- `metadata.name` là tên kỹ thuật để nhận diện thành phần trong Catalog.
- `spec.type` và `spec.lifecycle` mô tả loại, giai đoạn hoạt động; giá trị thực tế nên tuân theo quy ước tổ chức.
- `spec.owner` tham chiếu đến một thực thể nhóm; nhóm `group:default/payments` cần tồn tại hoặc được đồng bộ vào Catalog để mối quan hệ có ý nghĩa.
- `backstage.io/techdocs-ref` cho biết nguồn tài liệu TechDocs; chỉ cấu hình annotation này chưa có nghĩa tài liệu đã được xây dựng thành công.

File metadata được quản lý như code: thay đổi thông qua PR, được review, và được hệ thống ingest vào Catalog theo cấu hình. Tương tự, khi sửa Markdown hướng dẫn sử dụng hoặc skeleton của một template, Git lưu lịch sử và CI giúp kiểm tra trước khi phát hành.

**Cần thực hành:** Tạo một nhánh, thêm một metadata file hợp lệ trong repository mẫu, giải thích tác dụng của owner, so sánh trước/sau bằng `git diff` và hoàn thành một PR có mô tả kiểm thử.

## 4. TypeScript: mô hình dữ liệu và hợp đồng giữa các thành phần

### 4.1. Kiến thức ngôn ngữ cần nắm

TypeScript mở rộng JavaScript với hệ kiểu tĩnh. Người học nên quen với `const`/`let`, object, array, destructuring, module `import/export`, arrow function và Promise trước khi học các chủ đề sau:

| Chủ đề | Điều cần hiểu | Ứng dụng |
| --- | --- | --- |
| `type`, `interface` | Mô tả hình dạng dữ liệu và chữ ký hàm | Props của React, dữ liệu entity, cấu hình plugin |
| Union, literal type | Chỉ cho phép các trạng thái xác định | Trạng thái loading/error, loại môi trường |
| Optional property, `?.`, `??` | Xử lý trường có thể thiếu | Mô tả Catalog chưa đầy đủ |
| `Readonly` và immutable update | Giảm sửa đổi ngoài ý muốn | State UI, cấu hình đầu vào |
| Generics | Giữ mối liên hệ giữa kiểu đầu vào và đầu ra | Hàm tiện ích, API client, hook |
| `unknown`, type guard | Kiểm tra dữ liệu đến từ bên ngoài | Response của HTTP, dữ liệu tích hợp |
| `async/await`, `try/catch` | Xử lý Promise và lỗi bất đồng bộ | Gọi API, đọc config, xử lý action |

Ví dụ hợp đồng dữ liệu cho một thẻ dịch vụ:

~~~typescript
type Lifecycle = 'experimental' | 'production' | 'deprecated';

interface ServiceSummary {
  name: string;
  owner?: string;
  lifecycle: Lifecycle;
}

function formatSummary(service: Readonly<ServiceSummary>): string {
  const owner = service.owner?.trim() || 'Chưa khai báo owner';
  return service.name + ' - ' + owner + ' (' + service.lifecycle + ')';
}

const sample: ServiceSummary = {
  name: 'payments-api',
  owner: 'group:default/payments',
  lifecycle: 'production',
};

console.log(formatSummary(sample));
~~~

Union type giúp IDE và trình biên dịch phát hiện giá trị trạng thái không hợp lệ trong code. Dấu `?` thể hiện owner có thể vắng mặt; hàm phải chọn cách hiển thị hợp lý. Với dữ liệu lấy từ API thực tế, không thể chỉ dựa vào TypeScript: **kiểu tĩnh được xóa khi chạy JavaScript**, nên nội dung JSON cần được kiểm tra ở runtime tại ranh giới tin cậy.

### 4.2. Xử lý dữ liệu ngoài và lỗi

~~~typescript
interface ServiceDto {
  name: string;
  owner?: string;
}

function isServiceDto(value: unknown): value is ServiceDto {
  if (typeof value !== 'object' || value === null) return false;
  const record = value as Record<string, unknown>;

  return (
    typeof record.name === 'string' &&
    (record.owner === undefined || typeof record.owner === 'string')
  );
}

async function loadService(url: string): Promise<ServiceDto> {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const data: unknown = await response.json();
  if (!isServiceDto(data)) {
    throw new Error('Dữ liệu dịch vụ không đúng cấu trúc');
  }
  return data;
}
~~~

Ví dụ này minh họa cách đọc `unknown` và kiểm tra hình dạng dữ liệu; trong sản phẩm thật có thể dùng thư viện schema validation và ràng buộc chi tiết hơn. Cần phân biệt lỗi mạng, HTTP 401/403, HTTP 404, dữ liệu sai cấu trúc và lỗi logic. Log lỗi cần đủ thông tin để truy vết nhưng không ghi token, cookie hoặc dữ liệu nhạy cảm.

**Cần thực hành:** Định nghĩa kiểu cho một entity, viết một type guard cho JSON nhận từ API, xử lý cả kết quả hợp lệ và kết quả sai định dạng.

## 5. React: xây dựng giao diện plugin dễ mở rộng

### 5.1. Nền tảng bắt buộc

- **Component và JSX/TSX:** Tách trang thành đơn vị hiển thị có trách nhiệm rõ ràng.
- **Props:** Truyền dữ liệu và callback từ component cha xuống con; khai báo kiểu chặt chẽ.
- **State với `useState`:** Lưu dữ liệu thay đổi theo thao tác người dùng; không sửa trực tiếp object/array state.
- **Effect với `useEffect`:** Đồng bộ với hệ thống bên ngoài; xử lý hủy request và cleanup.
- **Derivation với `useMemo` khi cần:** Tính danh sách đã lọc từ props/state; tránh lưu state dư thừa.
- **List và key:** Dùng key ổn định khi render nhiều phần tử.
- **Routing, loading/empty/error:** Đảm bảo điều hướng và trạng thái tải dữ liệu rõ ràng.
- **Accessibility:** Nhãn form, tiêu đề, focus bàn phím và thông báo trạng thái dễ hiểu.

Ví dụ một component React đơn giản để tra cứu danh sách dịch vụ đã được backend cung cấp:

~~~tsx
import { useMemo, useState } from 'react';

type ServiceItem = {
  name: string;
  owner: string;
};

export function ServiceList({
  services,
}: {
  services: readonly ServiceItem[];
}) {
  const [query, setQuery] = useState('');

  const visible = useMemo(
    () =>
      services.filter(service =>
        service.name.toLowerCase().includes(query.trim().toLowerCase()),
      ),
    [services, query],
  );

  return (
    <section aria-label="Danh sách dịch vụ">
      <label htmlFor="service-search">Tìm dịch vụ</label>
      <input
        id="service-search"
        value={query}
        onChange={event => setQuery(event.target.value)}
      />
      {visible.length === 0 ? (
        <p>Không tìm thấy dịch vụ phù hợp.</p>
      ) : (
        <ul>
          {visible.map(service => (
            <li key={service.name}>
              {service.name} — {service.owner}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
~~~

Component có thể được dùng trong trang hoặc plugin khi danh sách dữ liệu đã sẵn sàng. Trong ứng dụng thật, phải xử lý thêm trạng thái tải, lỗi API và phân trang nếu dữ liệu lớn. Tên dịch vụ dùng làm key ở đây giả định duy nhất trong danh sách; nếu trùng tên giữa namespace/kind, hãy dùng entity reference đầy đủ.

### 5.2. Kết nối React với hệ sinh thái Backstage

Khi viết frontend plugin, ngoài React thuần cần biết các khái niệm **frontend plugin**, **extension**, **route**, **utility API** và cách app đăng ký tính năng. Trong cấu trúc Backstage hiện đại, frontend system cung cấp cơ chế extension và API để plugin tích hợp vào app. Các dự án cũ có thể sử dụng cơ chế đăng ký frontend khác; không trộn ví dụ thuộc hai thế hệ API nếu chưa xác minh phiên bản.

Ví dụ tình huống: trang entity cần hiển thị trạng thái pipeline CI. Giao diện có thể nhận định danh entity, hỏi backend/API phù hợp, rồi biểu diễn các trạng thái “đang tải”, “không có cấu hình”, “pipeline lỗi” và “thành công”. Backend hoặc proxy thích hợp sẽ giữ credential khi cần truy cập API bên thứ ba. Quyền được xem thông tin pipeline phải tương ứng với chính sách của tổ chức.

**Cần thực hành:** Viết một bộ lọc danh sách service, thêm trạng thái loading/error cho dữ liệu bất đồng bộ, kiểm tra tương tác bằng bàn phím và giải thích vị trí code này trong frontend plugin.

## 6. Node.js, HTTP và quản lý package

### 6.1. Phân biệt runtime và môi trường xây dựng

Node.js thực thi JavaScript phía server; TypeScript thường được biên dịch hoặc xử lý qua toolchain trước khi chạy. Backstage backend chạy trên Node.js và có thể cung cấp route/API, gọi hệ thống Git/CI/CD, truy cập database, ghi log và chạy tác vụ nền.

Các khái niệm quan trọng:

- **Event loop và I/O bất đồng bộ:** Call HTTP hoặc database nên được thực hiện theo cơ chế bất đồng bộ; tác vụ CPU lớn có thể ảnh hưởng khả năng đáp ứng.
- **HTTP:** URL, method, header, body, status code, authentication, timeout và retry.
- **Environment/config:** Tách cấu hình local/staging/production; đưa secret qua cơ chế được quản lý.
- **Error handling:** Bắt lỗi ở đúng ranh giới, phản hồi mã trạng thái phù hợp, không tiết lộ stack trace nhạy cảm cho client.
- **Dependencies:** Biết package phụ thuộc trực tiếp/gián tiếp, lockfile, phiên bản tương thích và rủi ro khi cập nhật.
- **Workspace/monorepo:** Một repository có thể chứa frontend app, backend, nhiều plugin và library dùng chung.

### 6.2. Công cụ phát triển cần kiểm tra

Backstage sử dụng Yarn; phiên bản Node.js và Yarn được hỗ trợ có thể thay đổi theo phiên bản Backstage. Hãy lấy yêu cầu từ **hướng dẫn chính thức và file cấu hình của chính repository** trước khi cài, thay vì tự chọn phiên bản theo thói quen. Các lệnh kiểm tra:

~~~bash
git --version
node --version
corepack --version
yarn --version
docker --version
~~~

Quy trình thường gặp trong một repository Backstage đã được khởi tạo:

~~~bash
yarn install --immutable
yarn start
~~~

`yarn install --immutable` yêu cầu cài đúng dependency đã khóa và báo lỗi nếu cần sửa lockfile. `yarn start` là cách khởi chạy thường gặp ở root của Backstage app; luôn xem `package.json` và hướng dẫn dự án vì các script có thể khác. Backstage local thường có giao diện tại cổng **3000** và backend ở **7007** theo cấu hình mẫu; các cổng có thể được thay đổi.

Với Windows, hướng dẫn cài Backstage chính thức khuyến nghị môi trường Unix, chẳng hạn WSL, cho quy trình development. Nên chuẩn bị quyền cài dependency, công cụ build native, Git, Docker khi cần, dung lượng đĩa và RAM đủ cho các package. Không ép chạy build trong môi trường có phiên bản Node không tương thích chỉ vì lệnh cài đặt vẫn khởi động được.

### 6.3. Hiểu ranh giới giữa frontend và backend

Ví dụ endpoint đọc thông tin CI của tổ chức:

~~~text
Browser / React UI
    |
    | Request đã được xác thực
    v
Backstage backend plugin
    |
    | Dùng quyền truy cập máy chủ, kiểm tra đầu vào và phạm vi
    v
CI/CD provider API
~~~

Không nhúng access token của CI provider vào mã React hoặc một file cấu hình được gửi xuống trình duyệt. Backend phải kiểm tra thông tin người gọi, giới hạn hành động, xác thực URL/đầu vào phù hợp, đặt timeout, xử lý rate limit và chuẩn hóa lỗi. Khi mở rộng bằng module hoặc plugin, sử dụng service và extension point của thế hệ backend mà dự án đang chạy.

**Cần thực hành:** Giải thích từ lúc người dùng bấm nút trên React đến lúc backend gọi API ngoài; xác định nơi giữ secret và nơi kiểm tra quyền truy cập.

## 7. Kiến thức hệ thống và vận hành cần chuẩn bị

### 7.1. Linux, mạng và container

Người học cần đủ thành thạo terminal để đọc biến môi trường, quyền file, process, port và log. Hiểu các thành phần mạng như DNS, HTTP/HTTPS, TLS certificate, reverse proxy, ingress và kết nối đến PostgreSQL/API bên ngoài.

Docker giúp đóng gói ứng dụng cùng runtime và dependency. Cần phân biệt **image** (bản đóng gói), **container** (tiến trình đang chạy), **volume** (dữ liệu tồn tại riêng), **network** và **environment variable**. Một image build được chưa có nghĩa ứng dụng đã sẵn sàng phục vụ: cần kiểm tra config, quyền truy cập database, secret và khả năng khởi động.

Với Kubernetes, cần đọc được các tài nguyên cơ bản:

| Tài nguyên/khái niệm | Vai trò khi chạy Backstage |
| --- | --- |
| `Deployment` | Quản lý số bản sao và rollout của backend |
| `Pod` | Đơn vị chạy container; xem log, restart và trạng thái lỗi |
| `Service` | Cung cấp endpoint ổn định để truy cập pod |
| `Ingress` / Gateway | Đưa portal ra HTTPS và định tuyến request |
| `ConfigMap` / `Secret` | Cung cấp cấu hình và bí mật theo cơ chế môi trường |
| `PersistentVolume` / database managed | Duy trì dữ liệu khi pod thay đổi; PostgreSQL cần chiến lược sao lưu riêng |
| Probe / resource requests, limits | Kiểm tra sức khỏe, cấp phát tài nguyên và hỗ trợ rollout an toàn |

Một số lệnh **quan sát** thường dùng khi có quyền truy cập namespace phù hợp:

~~~bash
kubectl get deployments,pods,services -n backstage
kubectl describe deployment backstage -n backstage
kubectl logs deployment/backstage -n backstage --tail=100
kubectl rollout status deployment/backstage -n backstage
~~~

Đây là ví dụ với tên namespace/deployment là `backstage`; môi trường thực tế có thể dùng tên khác. Cần biết phân biệt lỗi image pull, thiếu biến môi trường, lỗi kết nối database, readiness chưa đạt và lỗi plugin khởi tạo.

### 7.2. PostgreSQL và tính bền vững dữ liệu

Backstage có thể chạy demo với SQLite trong môi trường phát triển. Triển khai sản xuất thường ưu tiên **PostgreSQL**. Cần nắm:

- Connection string, host/port, xác thực và TLS cho kết nối database.
- Migration schema khi plugin hoặc phiên bản Backstage thay đổi.
- Backup, khôi phục, kiểm tra khả năng khôi phục và chính sách lưu giữ.
- Giới hạn connection pool, timeout và quyền của tài khoản ứng dụng.
- Phân biệt dữ liệu lưu trong database với metadata gốc ở Git provider; không mặc định database thay thế hoàn toàn nguồn sự thật của Catalog.

### 7.3. Danh tính, phân quyền và bảo mật

Cần phân biệt ba khái niệm:

1. **Authentication (xác thực):** Người dùng là ai? Thường tích hợp SSO qua nhà cung cấp danh tính phù hợp.
2. **Identity mapping:** Danh tính đã xác thực được liên kết với thực thể `User`/`Group` nào trong Backstage?
3. **Authorization (phân quyền):** Người dùng được đọc, tạo, thay đổi hay thực thi hành động nào?

Ví dụ: `spec.owner: group:default/payments` nói rằng nhóm Payments chịu trách nhiệm một service; điều này **không đủ để tự động cấp** cho nhóm quyền chạy Software Template tạo repository hoặc xem credential. Các hành động nhạy cảm cần chính sách phân quyền tường minh.

Các nguyên tắc nên áp dụng:

- Dùng quyền tối thiểu cho token tích hợp Git, CI/CD, cloud và Kubernetes; ưu tiên token ngắn hạn khi có thể.
- Lưu secret trong secret manager hoặc cơ chế bảo mật của nền tảng; tránh commit secret vào Git, in ra log hoặc đưa vào frontend bundle.
- Dùng HTTPS, kiểm tra origin/redirect URI của SSO và chuẩn hóa URL base của frontend/backend.
- Kiểm soát các action của Software Templates, đặc biệt action tạo repository, thay đổi hạ tầng hoặc gọi dịch vụ ngoài.
- Có quy trình xoay vòng credential, thu hồi quyền, cập nhật dependency và xử lý sự cố.

### 7.4. CI/CD và khả năng quan sát

Một pipeline có thể kiểm tra lint, typecheck, test, build, quét dependency/image rồi phát hành image tới môi trường được phê duyệt. Cần hiểu ý nghĩa của kết quả từng bước, artifact build, version/tag, rollback và deployment promotion.

Để điều tra sự cố, tối thiểu nên có:

- **Logs:** ghi tên plugin/module, mã lỗi, correlation/request ID khi phù hợp, tuyệt đối tránh ghi secret.
- **Metrics:** độ trễ API, tỷ lệ lỗi, tài nguyên CPU/RAM, kết nối database.
- **Traces:** liên kết request qua frontend, backend và tích hợp ngoài khi được hỗ trợ.
- **Alerts/runbook:** mô tả triệu chứng, cách kiểm tra, cách giảm ảnh hưởng và người chịu trách nhiệm.

Khi thêm plugin, không chỉ kiểm tra giao diện có hiển thị hay không; phải kiểm tra khi API ngoài chậm, mất quyền, trả 429/500 hoặc gửi dữ liệu thiếu trường.

## 8. Bài thực hành kết nối các kỹ năng

Tình huống: đội Platform muốn hiển thị dịch vụ `payments-api`, cho biết chủ sở hữu, liên kết tài liệu và xem một chỉ số từ pipeline CI. Có thể thực hành trên một repository/lab Backstage riêng theo các bước:

| Bước | Công việc | Tiêu chí hoàn thành |
| --- | --- | --- |
| 1. Git + Catalog | Tạo nhánh, bổ sung `catalog-info.yaml` với `name`, `type`, `lifecycle`, `owner` | YAML hợp lệ; owner được giải thích; PR có mô tả thay đổi |
| 2. TechDocs | Tạo Markdown và cấu hình tài liệu theo hướng dẫn TechDocs của dự án mẫu | Tài liệu được dựng và có liên kết từ entity |
| 3. TypeScript | Khai báo kiểu dữ liệu cho trạng thái pipeline và kiểm tra JSON ngoài | Dữ liệu hợp lệ được xử lý; dữ liệu sai báo lỗi rõ ràng |
| 4. React | Tạo component hiển thị dịch vụ, owner, trạng thái tải/lỗi | Không treo giao diện khi API lỗi; thông tin đọc được bằng bàn phím |
| 5. Backend | Viết hoặc cấu hình điểm tích hợp có xác thực, timeout và secret máy chủ | Credential không xuất hiện ở frontend; lỗi API có mã/nhật ký phù hợp |
| 6. Vận hành | Khởi chạy lab, kiểm tra log, health và yêu cầu tài nguyên; mô tả đường triển khai production | Xác định được frontend/backend/database và phương án rollback |

Điểm nối giữa các bước rất quan trọng: Git quản lý metadata và tài liệu; TypeScript làm rõ cấu trúc dữ liệu; React cung cấp trải nghiệm; Node.js kết nối hệ thống; vận hành và bảo mật giúp trải nghiệm hoạt động ổn định.

**Các lỗi cần tự mô phỏng trong lab:** thiếu `spec.owner`; nhóm owner chưa có trong Catalog; API pipeline trả 403; network timeout; backend thiếu secret; database chưa sẵn sàng; UI không có kết quả. Với mỗi lỗi, ghi lại **triệu chứng → nơi kiểm tra → nguyên nhân → cách xác nhận đã sửa**.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Biết Git là biết dùng `git add .` và `git commit`” | Cần biết diff, staged changes, review, conflict và tác động của thay đổi đến CI/nhánh chung |
| “TypeScript đảm bảo JSON từ API đúng kiểu” | TypeScript chỉ kiểm tra khi phát triển/biên dịch; dữ liệu ngoài phải kiểm tra lúc chạy |
| “React component gọi được API ngoài thì không cần backend” | Tùy luồng; khi cần secret, kiểm tra quyền hoặc chuẩn hóa truy cập, cần ranh giới server phù hợp |
| “Node.js là package manager” | Node.js là runtime; Yarn/npm là công cụ quản lý package và script |
| “Khai báo owner tức là cấp quyền” | Owner là quan hệ trách nhiệm trong Catalog; authorization cần chính sách riêng |
| “Backstage demo với SQLite đủ cho production” | Demo và production có yêu cầu khác nhau; production thường dùng PostgreSQL với backup/restore |
| “Có token trong environment là an toàn tuyệt đối” | Còn phải bảo vệ nơi lưu trữ, scope, log, rotation và quyền đọc secret |
| “Pod Running nghĩa là portal khỏe” | Cần xem readiness, API, database, tích hợp, lỗi và trải nghiệm người dùng |
| “Mọi phiên bản Backstage dùng cùng API plugin” | Frontend/backend plugin API có thể phát triển theo phiên bản; phải đối chiếu hướng dẫn tương ứng với dependency dự án |

## 10. Checklist tự đánh giá trước khi học plugin và triển khai

Người học có thể đánh dấu khi **tự làm được**, không chỉ khi đã đọc khái niệm:

- [ ] Tạo branch, commit có phạm vi rõ ràng, xem diff, tạo PR và xử lý một merge conflict.
- [ ] Đọc/viết metadata entity Catalog, giải thích `kind`, `metadata.name`, `spec.owner` và entity reference.
- [ ] Viết một `type` hoặc `interface` TypeScript có trường tùy chọn, union type và hàm `async` có bắt lỗi.
- [ ] Dùng `unknown` và kiểm tra dữ liệu JSON tại ranh giới API.
- [ ] Viết một React component có props, state, danh sách có key và trạng thái empty/error.
- [ ] Giải thích frontend, backend và plugin giao tiếp với nhau qua API như thế nào.
- [ ] Kiểm tra phiên bản Node/Yarn và chạy các script phù hợp với repository Backstage mẫu.
- [ ] Đọc log của backend, phân biệt HTTP 401/403/404/429/500 và nhận biết lỗi timeout.
- [ ] Giải thích vai trò của Docker, Kubernetes Deployment/Service/Ingress và PostgreSQL.
- [ ] Phân biệt authentication, identity mapping, authorization và metadata owner.
- [ ] Chỉ ra nơi lưu secret, cách giới hạn quyền token và phương án phục hồi khi deploy lỗi.
- [ ] Đề xuất đường đi từ PR được review qua CI/CD đến portal có log, metric và tài liệu vận hành.

Nếu chưa đạt một mục, hãy chọn một ví dụ nhỏ để luyện đúng kỹ năng đó trước khi mở rộng sang plugin phức tạp. Khi đạt checklist, người học đã có nền tảng để bước vào các bài sâu hơn về Catalog ingestion, Software Templates, TechDocs, tích hợp DevOps, phát triển plugin và vận hành portal.

## Tài liệu tham khảo chính thức

- [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/): frontend, backend, plugin và database.
- [Backstage — Standalone installation](https://backstage.io/docs/getting-started/): môi trường phát triển, Node.js, Yarn và khởi chạy ứng dụng mẫu.
- [Backstage — Frontend system architecture](https://backstage.io/docs/frontend-system/architecture/index/): frontend plugin, extension, route và utility API.
- [Backstage — Kubernetes deployment](https://backstage.io/docs/deployment/k8s/): ví dụ cấu hình database, secret, deployment và service.
- [TypeScript Handbook](https://www.typescriptlang.org/docs/handbook/intro.html), [React Learn](https://react.dev/learn), [Node.js Learn](https://nodejs.org/en/learn) và [Git documentation](https://git-scm.com/doc): củng cố từng nền tảng.

> **Lưu ý phiên bản:** Ví dụ lệnh và cấu trúc plugin cần được đối chiếu với tài liệu ứng với phiên bản Backstage mà dự án thực tế đang khóa. Bài này tập trung vào kiến thức chuẩn bị và nguyên tắc ứng dụng, chưa thay thế quy trình triển khai production của một tổ chức cụ thể.
